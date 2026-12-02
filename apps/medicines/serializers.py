from django.utils import timezone
from rest_framework import serializers

from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory


class MedicineCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicineCategory
        fields = ["id", "name", "description", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value):
        queryset = MedicineCategory.objects.filter(name__iexact=value)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("A category with this name already exists.")
        return value


class MedicineSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Medicine
        fields = [
            "id", "name", "generic_name", "category", "category_name", "manufacturer", "description",
            "selling_price", "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class MedicineBatchSerializer(serializers.ModelSerializer):
    medicine_name = serializers.CharField(source="medicine.name", read_only=True)

    class Meta:
        model = MedicineBatch
        fields = [
            "id", "medicine", "medicine_name", "batch_number", "expiry_date", "purchase_price",
            "selling_price", "created_at",
        ]
        read_only_fields = ["id", "created_at"]
        validators = []

    def validate_expiry_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("Expiry date cannot be in the past.")
        return value

    def validate(self, attrs):
        medicine = attrs.get("medicine", getattr(self.instance, "medicine", None))
        batch_number = attrs.get("batch_number", getattr(self.instance, "batch_number", None))
        queryset = MedicineBatch.objects.filter(medicine=medicine, batch_number=batch_number)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if medicine and batch_number and queryset.exists():
            raise serializers.ValidationError({"batch_number": "This batch number is already used for this medicine."})
        return attrs
