from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.branches.models import Branch
from apps.inventory.models import Inventory, StockMovement


class InsufficientStock(APIException):
    status_code = 409
    default_code = "INSUFFICIENT_STOCK"
    default_detail = "Insufficient stock to complete this operation."

    def __init__(self, detail=None, code=None):
        self.details = detail.get("details", {}) if isinstance(detail, dict) else {}
        message = detail.get("message", self.default_detail) if isinstance(detail, dict) else detail
        super().__init__(detail=message, code=code)


def invalidate_branch_inventory(branch_id):
    cache.delete(f"pharmacy:branch:{branch_id}:inventory:all")
    medicine_ids = Inventory.objects.filter(branch_id=branch_id).values_list(
        "medicine_batch__medicine_id", flat=True
    ).distinct()
    for medicine_id in medicine_ids:
        cache.delete(f"pharmacy:branch:{branch_id}:inventory:{medicine_id}")
    cache.delete(f"pharmacy:branch:{branch_id}:summary")


def schedule_inventory_invalidation(*branch_ids):
    for branch_id in set(branch_ids):
        transaction.on_commit(lambda branch_id=branch_id: invalidate_branch_inventory(branch_id))


@transaction.atomic
def receive_stock(*, branch, medicine_batch, quantity, performed_by, reason=""):
    if quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})
    if medicine_batch.expiry_date < timezone.localdate():
        raise ValidationError({"medicine_batch": "Cannot receive an expired batch."})
    inventory, _ = Inventory.objects.get_or_create(branch=branch, medicine_batch=medicine_batch)
    inventory = Inventory.objects.select_for_update().get(pk=inventory.pk)
    previous = inventory.quantity
    inventory.quantity += quantity
    inventory.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.create(
        branch=branch,
        medicine_batch=medicine_batch,
        movement_type=StockMovement.MovementType.STOCK_RECEIVED,
        quantity=quantity,
        previous_quantity=previous,
        new_quantity=inventory.quantity,
        performed_by=performed_by,
        reason=reason,
    )
    schedule_inventory_invalidation(branch.pk)
    return inventory


@transaction.atomic
def adjust_stock(*, branch, medicine_batch, quantity, performed_by, reason):
    if quantity == 0:
        raise ValidationError({"quantity": "Adjustment quantity cannot be zero."})
    inventory, _ = Inventory.objects.get_or_create(branch=branch, medicine_batch=medicine_batch)
    inventory = Inventory.objects.select_for_update().get(pk=inventory.pk)
    previous = inventory.quantity
    updated = previous + quantity
    if updated < inventory.reserved_quantity:
        raise InsufficientStock(
            detail={
                "message": "Stock adjustment would reduce inventory below reserved stock.",
                "details": {
                    "available_quantity": inventory.available_quantity,
                    "requested_quantity": abs(quantity),
                },
            }
        )
    inventory.quantity = updated
    inventory.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.create(
        branch=branch,
        medicine_batch=medicine_batch,
        movement_type=StockMovement.MovementType.ADJUSTMENT,
        quantity=abs(quantity),
        previous_quantity=previous,
        new_quantity=updated,
        performed_by=performed_by,
        reason=reason,
    )
    schedule_inventory_invalidation(branch.pk)
    return inventory


@transaction.atomic
def transfer_stock(*, source_branch, destination_branch, medicine_batch, quantity, performed_by, reason=""):
    if source_branch.pk == destination_branch.pk:
        raise ValidationError({"destination_branch": "Source and destination branches must differ."})
    if quantity <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})
    branch_ids = sorted([source_branch.pk, destination_branch.pk])
    locked_branches = list(Branch.objects.select_for_update().filter(pk__in=branch_ids).order_by("pk"))
    if len(locked_branches) != 2:
        raise ValidationError({"branch": "Both branches must exist."})
    source, _ = Inventory.objects.get_or_create(branch=source_branch, medicine_batch=medicine_batch)
    destination, _ = Inventory.objects.get_or_create(branch=destination_branch, medicine_batch=medicine_batch)
    locked = {
        row.branch_id: row
        for row in Inventory.objects.select_for_update()
        .filter(branch_id__in=branch_ids, medicine_batch=medicine_batch)
        .order_by("branch_id", "pk")
    }
    source = locked[source_branch.pk]
    destination = locked[destination_branch.pk]
    if source.available_quantity < quantity:
        raise InsufficientStock(
            detail={
                "message": "Insufficient stock to complete this transfer.",
                "details": {
                    "medicine": medicine_batch.medicine.name,
                    "available_quantity": source.available_quantity,
                    "requested_quantity": quantity,
                },
            }
        )
    source_before = source.quantity
    destination_before = destination.quantity
    source.quantity -= quantity
    destination.quantity += quantity
    source.save(update_fields=["quantity", "updated_at"])
    destination.save(update_fields=["quantity", "updated_at"])
    StockMovement.objects.bulk_create(
        [
            StockMovement(
                branch=source_branch,
                medicine_batch=medicine_batch,
                movement_type=StockMovement.MovementType.TRANSFER_OUT,
                quantity=quantity,
                previous_quantity=source_before,
                new_quantity=source.quantity,
                reference_type="TRANSFER",
                reference_id=f"{source_branch.pk}:{destination_branch.pk}",
                performed_by=performed_by,
                reason=reason,
            ),
            StockMovement(
                branch=destination_branch,
                medicine_batch=medicine_batch,
                movement_type=StockMovement.MovementType.TRANSFER_IN,
                quantity=quantity,
                previous_quantity=destination_before,
                new_quantity=destination.quantity,
                reference_type="TRANSFER",
                reference_id=f"{source_branch.pk}:{destination_branch.pk}",
                performed_by=performed_by,
                reason=reason,
            ),
        ]
    )
    schedule_inventory_invalidation(source_branch.pk, destination_branch.pk)
    return source, destination
