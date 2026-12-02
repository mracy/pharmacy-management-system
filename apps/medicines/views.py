from django.core.cache import cache
from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.common.permissions import IsBranchManagerOrSuperAdmin
from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory
from apps.medicines.serializers import MedicineBatchSerializer, MedicineCategorySerializer, MedicineSerializer


class MedicineCategoryViewSet(viewsets.ModelViewSet):
    queryset = MedicineCategory.objects.all()
    serializer_class = MedicineCategorySerializer

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [IsBranchManagerOrSuperAdmin()]

    def list(self, request, *args, **kwargs):
        key = "pharmacy:medicine:categories"
        cached = cache.get(key)
        if cached is not None:
            return Response(cached)
        response = super().list(request, *args, **kwargs)
        cache.set(key, response.data, timeout=300)
        return response

    def perform_create(self, serializer):
        serializer.save()
        cache.delete("pharmacy:medicine:categories")

    def perform_update(self, serializer):
        serializer.save()
        cache.delete("pharmacy:medicine:categories")

    def perform_destroy(self, instance):
        if instance.medicines.exists():
            raise ValidationError("Cannot delete a category that is assigned to medicines.")
        instance.delete()
        cache.delete("pharmacy:medicine:categories")


class MedicineViewSet(viewsets.ModelViewSet):
    queryset = Medicine.objects.select_related("category").all()
    serializer_class = MedicineSerializer
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "generic_name", "manufacturer"]
    ordering_fields = ["name", "selling_price", "created_at"]

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [IsBranchManagerOrSuperAdmin()]

    def list(self, request, *args, **kwargs):
        key = "pharmacy:medicine:catalog"
        if not request.query_params:
            cached = cache.get(key)
            if cached is not None:
                return Response(cached)
        response = super().list(request, *args, **kwargs)
        if not request.query_params:
            cache.set(key, response.data, timeout=300)
        return response

    def perform_create(self, serializer):
        serializer.save()
        cache.delete("pharmacy:medicine:catalog")

    def perform_update(self, serializer):
        serializer.save()
        cache.delete("pharmacy:medicine:catalog")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        cache.delete("pharmacy:medicine:catalog")


class MedicineBatchViewSet(viewsets.ModelViewSet):
    queryset = MedicineBatch.objects.select_related("medicine").all()
    serializer_class = MedicineBatchSerializer
    filterset_fields = ["medicine", "expiry_date"]
    ordering_fields = ["expiry_date", "created_at"]

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.IsAuthenticated()]
        return [IsBranchManagerOrSuperAdmin()]

    def perform_destroy(self, instance):
        raise PermissionDenied("Medicine batches are retained for inventory and sales history.")
