from rest_framework import serializers

from apps.inventory.models import Inventory, StockMovement


class InventorySerializer(serializers.ModelSerializer):
    medicine_id = serializers.IntegerField(source="medicine_batch.medicine_id", read_only=True)
    medicine_name = serializers.CharField(source="medicine_batch.medicine.name", read_only=True)
    batch_number = serializers.CharField(source="medicine_batch.batch_number", read_only=True)
    expiry_date = serializers.DateField(source="medicine_batch.expiry_date", read_only=True)
    available_quantity = serializers.IntegerField(read_only=True)

    class Meta:
        model = Inventory
        fields = [
            "id", "branch", "medicine_batch", "medicine_id", "medicine_name", "batch_number",
            "expiry_date", "quantity", "reserved_quantity", "available_quantity", "created_at", "updated_at",
        ]
        read_only_fields = fields


class StockMovementSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine_batch.medicine.name", read_only=True)

    class Meta:
        model = StockMovement
        fields = [
            "id", "branch", "medicine_batch", "medicine_name", "movement_type", "quantity",
            "previous_quantity", "new_quantity", "reference_type", "reference_id", "performed_by",
            "reason", "created_at",
        ]
        read_only_fields = fields


class StockReceiveSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    medicine_batch_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255)


class StockAdjustSerializer(serializers.Serializer):
    branch_id = serializers.IntegerField()
    medicine_batch_id = serializers.IntegerField()
    quantity = serializers.IntegerField()
    reason = serializers.CharField(max_length=255)


class StockTransferSerializer(serializers.Serializer):
    source_branch_id = serializers.IntegerField()
    destination_branch_id = serializers.IntegerField()
    medicine_batch_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255)
