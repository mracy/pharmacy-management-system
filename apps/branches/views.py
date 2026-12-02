from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated

from apps.branches.models import Branch
from apps.branches.serializers import BranchSerializer
from apps.inventory.services import schedule_inventory_invalidation


class BranchViewSet(viewsets.ModelViewSet):
    serializer_class = BranchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_superuser or user.role == "SUPER_ADMIN":
            return Branch.objects.all()
        return user.branches.all()

    def perform_create(self, serializer):
        if self.request.user.role != "SUPER_ADMIN" and not self.request.user.is_superuser:
            raise PermissionDenied("Only Super Admins can create branches.")
        serializer.save()

    def perform_update(self, serializer):
        if self.request.user.role != "SUPER_ADMIN" and not self.request.user.is_superuser:
            raise PermissionDenied("Only Super Admins can update branches.")
        branch = serializer.save()
        schedule_inventory_invalidation(branch.pk)

    def perform_destroy(self, instance):
        if self.request.user.role != "SUPER_ADMIN" and not self.request.user.is_superuser:
            raise PermissionDenied("Only Super Admins can deactivate branches.")
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        schedule_inventory_invalidation(instance.pk)
