from collections import defaultdict
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.inventory.models import Inventory, StockMovement
from apps.inventory.services import InsufficientStock, schedule_inventory_invalidation
from apps.medicines.models import MedicineBatch
from apps.sales.models import Sale, SaleItem

CENT = Decimal("0.01")


def create_sale(
    *,
    branch,
    created_by,
    items,
    payment_method,
    idempotency_key=None,
    customer_name="",
    customer_phone="",
    discount_amount=Decimal("0.00"),
    tax_amount=Decimal("0.00"),
):
    if idempotency_key:
        existing = Sale.objects.filter(branch=branch, idempotency_key=idempotency_key).first()
        if existing:
            return existing
    try:
        with transaction.atomic():
            return _create_sale(
                branch=branch,
                created_by=created_by,
                items=items,
                payment_method=payment_method,
                idempotency_key=idempotency_key,
                customer_name=customer_name,
                customer_phone=customer_phone,
                discount_amount=Decimal(discount_amount),
                tax_amount=Decimal(tax_amount),
            )
    except IntegrityError:
        if idempotency_key:
            existing = Sale.objects.filter(branch=branch, idempotency_key=idempotency_key).first()
            if existing:
                return existing
        raise


def _create_sale(
    *,
    branch,
    created_by,
    items,
    payment_method,
    idempotency_key,
    customer_name,
    customer_phone,
    discount_amount,
    tax_amount,
):
    quantities = defaultdict(int)
    for item in items:
        medicine_id = int(item["medicine_id"])
        quantity = int(item["quantity"])
        if quantity <= 0:
            raise ValidationError({"items": "Each requested quantity must be greater than zero."})
        quantities[medicine_id] += quantity
    if not quantities:
        raise ValidationError({"items": "At least one item is required."})

    locked_inventory = list(
        Inventory.objects.select_for_update()
        .select_related("medicine_batch__medicine")
        .filter(
            branch=branch,
            medicine_batch__medicine_id__in=sorted(quantities),
            medicine_batch__expiry_date__gte=timezone.localdate(),
            medicine_batch__medicine__is_active=True,
        )
        .order_by("medicine_batch__medicine_id", "medicine_batch__expiry_date", "pk")
    )
    by_medicine = defaultdict(list)
    for row in locked_inventory:
        by_medicine[row.medicine_batch.medicine_id].append(row)

    allocations = []
    for medicine_id in sorted(quantities):
        requested = quantities[medicine_id]
        available = sum(row.available_quantity for row in by_medicine[medicine_id])
        medicine_name = MedicineBatch.objects.filter(medicine_id=medicine_id).values_list(
            "medicine__name", flat=True
        ).first()
        if available < requested:
            raise InsufficientStock(
                detail={
                    "message": "Insufficient stock to complete this sale.",
                    "details": {
                        "medicine": medicine_name or str(medicine_id),
                        "available_quantity": available,
                        "requested_quantity": requested,
                    },
                }
            )
        remaining = requested
        for inventory in by_medicine[medicine_id]:
            take = min(inventory.available_quantity, remaining)
            if take:
                allocations.append((inventory, take))
                remaining -= take
            if not remaining:
                break

    sale_lines = []
    subtotal = Decimal("0.00")
    for inventory, quantity in allocations:
        unit_price = inventory.medicine_batch.selling_price
        line_subtotal = (unit_price * quantity).quantize(CENT)
        subtotal += line_subtotal
        sale_lines.append((inventory, quantity, unit_price, line_subtotal))
    subtotal = subtotal.quantize(CENT)
    if discount_amount < 0 or tax_amount < 0 or discount_amount > subtotal:
        raise ValidationError({"discount_amount": "Discount and tax must be nonnegative and discount cannot exceed subtotal."})
    total = (subtotal - discount_amount + tax_amount).quantize(CENT)
    if total < 0:
        raise ValidationError({"tax_amount": "The calculated sale total cannot be negative."})

    import uuid

    year = timezone.localdate().year
    invoice = f"INV-{year}-{uuid.uuid4().hex[:12].upper()}"
    sale = Sale.objects.create(
        invoice_number=invoice,
        branch=branch,
        idempotency_key=idempotency_key,
        customer_name=customer_name,
        customer_phone=customer_phone,
        subtotal=subtotal,
        discount_amount=discount_amount,
        tax_amount=tax_amount,
        total_amount=total,
        payment_method=payment_method,
        created_by=created_by,
    )
    sale_items = []
    movements = []
    for inventory, quantity, unit_price, line_subtotal in sale_lines:
        previous = inventory.quantity
        inventory.quantity -= quantity
        inventory.save(update_fields=["quantity", "updated_at"])
        sale_items.append(
            SaleItem(
                sale=sale,
                medicine_batch=inventory.medicine_batch,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=line_subtotal,
            )
        )
        movements.append(
            StockMovement(
                branch=branch,
                medicine_batch=inventory.medicine_batch,
                movement_type=StockMovement.MovementType.SALE,
                quantity=quantity,
                previous_quantity=previous,
                new_quantity=inventory.quantity,
                reference_type="SALE",
                reference_id=str(sale.pk),
                performed_by=created_by,
            )
        )
    SaleItem.objects.bulk_create(sale_items)
    StockMovement.objects.bulk_create(movements)
    schedule_inventory_invalidation(branch.pk)
    return sale


@transaction.atomic
def cancel_sale(*, sale, performed_by):
    sale = Sale.objects.select_for_update().get(pk=sale.pk)
    if sale.status == Sale.Status.CANCELLED:
        return sale
    items = list(sale.items.select_related("medicine_batch").order_by("medicine_batch_id"))
    batch_ids = sorted({item.medicine_batch_id for item in items})
    inventory = {
        row.medicine_batch_id: row
        for row in Inventory.objects.select_for_update()
        .filter(branch=sale.branch, medicine_batch_id__in=batch_ids)
        .order_by("medicine_batch_id", "pk")
    }
    movements = []
    for item in items:
        row = inventory[item.medicine_batch_id]
        previous = row.quantity
        row.quantity += item.quantity
        row.save(update_fields=["quantity", "updated_at"])
        movements.append(
            StockMovement(
                branch=sale.branch,
                medicine_batch=item.medicine_batch,
                movement_type=StockMovement.MovementType.RETURN,
                quantity=item.quantity,
                previous_quantity=previous,
                new_quantity=row.quantity,
                reference_type="SALE",
                reference_id=str(sale.pk),
                performed_by=performed_by,
                reason="Sale cancelled",
            )
        )
    StockMovement.objects.bulk_create(movements)
    sale.status = Sale.Status.CANCELLED
    sale.save(update_fields=["status"])
    schedule_inventory_invalidation(sale.branch_id)
    return sale
