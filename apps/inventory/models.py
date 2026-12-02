from django.conf import settings
from django.db import models


class Inventory(models.Model):
    branch = models.ForeignKey("branches.Branch", on_delete=models.CASCADE, related_name="inventory")
    medicine_batch = models.ForeignKey("medicines.MedicineBatch", on_delete=models.PROTECT, related_name="inventory")
    quantity = models.PositiveIntegerField(default=0)
    reserved_quantity = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["branch", "medicine_batch"], name="uniq_branch_batch_inventory"),
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="inventory_quantity_nonnegative"),
            models.CheckConstraint(
                condition=models.Q(reserved_quantity__lte=models.F("quantity")),
                name="inventory_reserved_not_above_quantity",
            ),
        ]
        indexes = [models.Index(fields=["branch", "quantity"])]

    @property
    def available_quantity(self):
        return self.quantity - self.reserved_quantity


class StockMovement(models.Model):
    class MovementType(models.TextChoices):
        STOCK_RECEIVED = "STOCK_RECEIVED", "Stock Received"
        SALE = "SALE", "Sale"
        RETURN = "RETURN", "Return"
        ADJUSTMENT = "ADJUSTMENT", "Adjustment"
        TRANSFER_IN = "TRANSFER_IN", "Transfer In"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer Out"

    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="stock_movements")
    medicine_batch = models.ForeignKey("medicines.MedicineBatch", on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity = models.PositiveIntegerField()
    previous_quantity = models.PositiveIntegerField()
    new_quantity = models.PositiveIntegerField()
    reference_type = models.CharField(max_length=30, blank=True)
    reference_id = models.CharField(max_length=80, blank=True)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="stock_movements")
    reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["branch", "created_at"])]
