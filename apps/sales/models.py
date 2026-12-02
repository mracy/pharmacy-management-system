from django.conf import settings
from django.db import models


class Sale(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "CASH", "Cash"
        CARD = "CARD", "Card"
        MOBILE = "MOBILE", "Mobile"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    invoice_number = models.CharField(max_length=40, unique=True, editable=False)
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="sales")
    idempotency_key = models.CharField(max_length=120, null=True, blank=True)
    customer_name = models.CharField(max_length=160, blank=True)
    customer_phone = models.CharField(max_length=30, blank=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=20, default="PAID")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sales")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["branch", "idempotency_key"],
                condition=models.Q(idempotency_key__isnull=False),
                name="uniq_sale_branch_idempotency_key",
            ),
        ]
        indexes = [models.Index(fields=["branch", "created_at"])]


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="items")
    medicine_batch = models.ForeignKey("medicines.MedicineBatch", on_delete=models.PROTECT, related_name="sale_items")
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="sale_item_quantity_positive"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="sale_item_price_nonnegative"),
        ]
