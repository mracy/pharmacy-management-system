from rest_framework import serializers

from apps.sales.models import Sale, SaleItem


class SaleItemSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine_batch.medicine.name", read_only=True)
    batch_number = serializers.CharField(source="medicine_batch.batch_number", read_only=True)

    class Meta:
        model = SaleItem
        fields = ["id", "medicine_batch", "medicine_name", "batch_number", "quantity", "unit_price", "discount_amount", "subtotal"]


class SaleSerializer(serializers.ModelSerializer):
    items = SaleItemSerializer(many=True, read_only=True)
    created_by_email = serializers.EmailField(source="created_by.email", read_only=True)

    class Meta:
        model = Sale
        fields = [
            "id", "invoice_number", "branch", "customer_name", "customer_phone", "subtotal",
            "discount_amount", "tax_amount", "total_amount", "payment_method", "payment_status",
            "status", "created_by", "created_by_email", "created_at", "items",
        ]
        read_only_fields = fields


class SaleLineInputSerializer(serializers.Serializer):
    medicine_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)


class CreateSaleSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField(min_value=1)
    items = SaleLineInputSerializer(many=True, allow_empty=False)
    payment_method = serializers.ChoiceField(choices=Sale.PaymentMethod.choices)
    customer_name = serializers.CharField(required=False, allow_blank=True, max_length=160)
    customer_phone = serializers.CharField(required=False, allow_blank=True, max_length=30)
    discount_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, default=0)
    tax_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0, required=False, default=0)
