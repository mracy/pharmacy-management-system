from datetime import timedelta

from django.core.cache import cache
from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.branches.models import Branch
from apps.common.permissions import IsBranchManagerOrSuperAdmin, accessible_branch_ids, branch_is_accessible
from apps.common.responses import success
from apps.inventory.models import Inventory, StockMovement
from apps.inventory.serializers import (
    InventorySerializer,
    StockAdjustSerializer,
    StockMovementSerializer,
    StockReceiveSerializer,
    StockTransferSerializer,
)
from apps.inventory.services import adjust_stock, receive_stock, transfer_stock
from apps.medicines.models import MedicineBatch


def get_branch(request, branch_id):
    if not branch_is_accessible(request.user, branch_id):
        raise PermissionDenied("You do not have access to this branch.")
    try:
        return Branch.objects.get(pk=branch_id, is_active=True)
    except Branch.DoesNotExist as exc:
        raise ValidationError({"branch_id": "Branch does not exist or is inactive."}) from exc


def get_batch(batch_id):
    try:
        return MedicineBatch.objects.select_related("medicine").get(pk=batch_id)
    except MedicineBatch.DoesNotExist as exc:
        raise ValidationError({"medicine_batch_id": "Medicine batch does not exist."}) from exc


class InventoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = InventorySerializer
    queryset = Inventory.objects.select_related("branch", "medicine_batch__medicine")
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["medicine_batch__medicine"]
    ordering_fields = ["quantity", "updated_at", "medicine_batch__expiry_date"]

    def get_queryset(self):
        if self.action == "retrieve":
            queryset = super().get_queryset()
            branch_ids = accessible_branch_ids(self.request.user)
            if branch_ids is not None:
                queryset = queryset.filter(branch_id__in=branch_ids)
            return queryset

        branch_id = self.request.query_params.get("branch_id")
        if not branch_id:
            raise ValidationError({"branch_id": "This query parameter is required."})
        branch = get_branch(self.request, branch_id)
        queryset = super().get_queryset().filter(branch=branch)
        medicine_id = self.request.query_params.get("medicine_id")
        if medicine_id:
            queryset = queryset.filter(medicine_batch__medicine_id=medicine_id)
        return queryset

    def list(self, request, *args, **kwargs):
        branch_id = request.query_params.get("branch_id")
        medicine_id = request.query_params.get("medicine_id")
        cache_key = f"pharmacy:branch:{branch_id}:inventory:{medicine_id or 'all'}"
        if all(key in ("branch_id", "medicine_id") for key in request.query_params):
            cached = cache.get(cache_key)
            if cached is not None:
                return Response(cached)
        response = super().list(request, *args, **kwargs)
        if all(key in ("branch_id", "medicine_id") for key in request.query_params):
            cache.set(cache_key, response.data, timeout=60)
        return response

    @action(detail=False, methods=["get"], url_path="low-stock")
    def low_stock(self, request):
        branch = get_branch(request, request.query_params.get("branch_id"))
        try:
            threshold = int(request.query_params.get("threshold", "10"))
        except ValueError as exc:
            raise ValidationError({"threshold": "Threshold must be an integer."}) from exc
        if threshold < 0:
            raise ValidationError({"threshold": "Threshold cannot be negative."})
        rows = self.get_queryset().filter(branch=branch, quantity__lte=threshold)
        return Response(self.get_serializer(rows, many=True).data)

    @action(detail=False, methods=["get"])
    def expiring(self, request):
        branch = get_branch(request, request.query_params.get("branch_id"))
        try:
            days = int(request.query_params.get("days", "30"))
        except ValueError as exc:
            raise ValidationError({"days": "Days must be an integer."}) from exc
        if days < 0:
            raise ValidationError({"days": "Days cannot be negative."})
        cutoff = timezone.localdate() + timedelta(days=days)
        rows = self.get_queryset().filter(
            branch=branch, quantity__gt=0, medicine_batch__expiry_date__lte=cutoff
        )
        return Response(self.get_serializer(rows, many=True).data)

    @action(detail=False, methods=["get"])
    def movements(self, request):
        branch = get_branch(request, request.query_params.get("branch_id"))
        rows = StockMovement.objects.filter(branch=branch).select_related("medicine_batch__medicine")
        return Response(StockMovementSerializer(rows, many=True).data)


class StockOperationView(APIView):
    permission_classes = [IsBranchManagerOrSuperAdmin]


class ReceiveStockView(StockOperationView):
    def post(self, request):
        serializer = StockReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        branch = get_branch(request, values["branch_id"])
        batch = get_batch(values["medicine_batch_id"])
        inventory = receive_stock(
            branch=branch,
            medicine_batch=batch,
            quantity=values["quantity"],
            performed_by=request.user,
            reason=values.get("reason", ""),
        )
        return success(InventorySerializer(inventory).data, "Stock received.", status.HTTP_201_CREATED)


class AdjustStockView(StockOperationView):
    def post(self, request):
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        branch = get_branch(request, values["branch_id"])
        batch = get_batch(values["medicine_batch_id"])
        inventory = adjust_stock(
            branch=branch,
            medicine_batch=batch,
            quantity=values["quantity"],
            performed_by=request.user,
            reason=values["reason"],
        )
        return success(InventorySerializer(inventory).data, "Stock adjusted.")


class TransferStockView(StockOperationView):
    def post(self, request):
        serializer = StockTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        source = get_branch(request, values["source_branch_id"])
        destination = get_branch(request, values["destination_branch_id"])
        batch = get_batch(values["medicine_batch_id"])
        source_row, destination_row = transfer_stock(
            source_branch=source,
            destination_branch=destination,
            medicine_batch=batch,
            quantity=values["quantity"],
            performed_by=request.user,
            reason=values.get("reason", ""),
        )
        return success(
            {
                "source": InventorySerializer(source_row).data,
                "destination": InventorySerializer(destination_row).data,
            },
            "Stock transferred.",
        )


class InventoryReportView(APIView):
    permission_classes = [IsBranchManagerOrSuperAdmin]

    def get(self, request):
        branch_id = request.query_params.get("branch_id")
        rows = Inventory.objects.select_related("branch")
        if branch_id:
            branch = get_branch(request, branch_id)
            rows = rows.filter(branch=branch)
        elif request.user.role != "SUPER_ADMIN" and not request.user.is_superuser:
            rows = rows.filter(branch_id__in=accessible_branch_ids(request.user))
        report = list(
            rows.values("branch_id", "branch__name")
            .annotate(sku_count=Count("id"), total_units=Sum("quantity"))
            .order_by("branch__name")
        )
        return success(report, "Inventory report generated.")


class ExpiryReportView(APIView):
    permission_classes = [IsBranchManagerOrSuperAdmin]

    def get(self, request):
        branch_id = request.query_params.get("branch_id")
        if branch_id:
            branch = get_branch(request, branch_id)
            rows = Inventory.objects.filter(branch=branch)
        elif request.user.role == "SUPER_ADMIN" or request.user.is_superuser:
            rows = Inventory.objects.all()
        else:
            rows = Inventory.objects.filter(branch_id__in=accessible_branch_ids(request.user))
        try:
            days = int(request.query_params.get("days", "90"))
        except ValueError as exc:
            raise ValidationError({"days": "Days must be an integer."}) from exc
        if days < 0:
            raise ValidationError({"days": "Days cannot be negative."})
        cutoff = timezone.localdate() + timedelta(days=days)
        rows = rows.filter(
            quantity__gt=0,
            medicine_batch__expiry_date__lte=cutoff,
        ).select_related("branch", "medicine_batch__medicine")
        return success(InventorySerializer(rows, many=True).data, "Expiry report generated.")
