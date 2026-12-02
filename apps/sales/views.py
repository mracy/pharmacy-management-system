from django.db.models import Count, Sum
from django.utils.dateparse import parse_date
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.branches.models import Branch
from apps.common.permissions import IsBranchManagerOrSuperAdmin, branch_is_accessible
from apps.common.responses import success
from apps.sales.models import Sale
from apps.sales.serializers import CreateSaleSerializer, SaleSerializer
from apps.sales.services import cancel_sale, create_sale


class SaleViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SaleSerializer
    queryset = Sale.objects.select_related("branch", "created_by").prefetch_related(
        "items__medicine_batch__medicine"
    )
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["branch", "status", "payment_status"]
    ordering_fields = ["created_at", "total_amount"]

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()
        if user.is_superuser or user.role == "SUPER_ADMIN":
            return queryset
        return queryset.filter(branch__in=user.branches.filter(is_active=True))

    def create(self, request, *args, **kwargs):
        serializer = CreateSaleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if not branch_is_accessible(request.user, values["branch_id"]):
            raise PermissionDenied("You do not have access to this branch.")
        try:
            branch = Branch.objects.get(pk=values["branch_id"], is_active=True)
        except Branch.DoesNotExist as exc:
            raise ValidationError({"branch_id": "Branch does not exist or is inactive."}) from exc
        if request.user.role not in ("SUPER_ADMIN", "BRANCH_ADMIN", "STAFF") and not request.user.is_superuser:
            raise PermissionDenied("You do not have permission to create sales.")
        key = request.headers.get("Idempotency-Key") or request.data.get("idempotency_key")
        if key and len(key) > 120:
            raise ValidationError({"Idempotency-Key": "The idempotency key cannot exceed 120 characters."})
        existing = Sale.objects.filter(branch=branch, idempotency_key=key).first() if key else None
        sale = create_sale(
            branch=branch,
            created_by=request.user,
            items=values["items"],
            payment_method=values["payment_method"],
            idempotency_key=key,
            customer_name=values.get("customer_name", ""),
            customer_phone=values.get("customer_phone", ""),
            discount_amount=values["discount_amount"],
            tax_amount=values["tax_amount"],
        )
        return success(
            SaleSerializer(sale).data,
            "Original sale returned for idempotent request." if existing else "Sale created successfully.",
            status.HTTP_200_OK if existing else status.HTTP_201_CREATED,
        )

    def get_object(self):
        sale = super().get_object()
        if not (self.request.user.is_superuser or self.request.user.role == "SUPER_ADMIN"):
            if not self.request.user.branches.filter(pk=sale.branch_id, is_active=True).exists():
                raise PermissionDenied("You do not have access to this sale.")
        return sale

    @action(detail=True, methods=["get"])
    def invoice(self, request, pk=None):
        return Response(self.get_serializer(self.get_object()).data)

    @action(detail=True, methods=["post"], permission_classes=[IsBranchManagerOrSuperAdmin])
    def cancel(self, request, pk=None):
        sale = cancel_sale(sale=self.get_object(), performed_by=request.user)
        return success(self.get_serializer(sale).data, "Sale cancelled and stock returned.")


class SalesReportView(viewsets.ViewSet):
    permission_classes = [IsBranchManagerOrSuperAdmin]

    def list(self, request):
        branch_id = request.query_params.get("branch_id")
        if branch_id and not branch_is_accessible(request.user, branch_id):
            raise PermissionDenied("You do not have access to this branch.")
        sales = Sale.objects.filter(status=Sale.Status.COMPLETED)
        if branch_id:
            sales = sales.filter(branch_id=branch_id)
        elif request.user.role != "SUPER_ADMIN" and not request.user.is_superuser:
            sales = sales.filter(branch__in=request.user.branches.filter(is_active=True))
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        if date_from:
            parsed = parse_date(date_from)
            if not parsed:
                raise ValidationError({"date_from": "Use YYYY-MM-DD format."})
            sales = sales.filter(created_at__date__gte=parsed)
        if date_to:
            parsed = parse_date(date_to)
            if not parsed:
                raise ValidationError({"date_to": "Use YYYY-MM-DD format."})
            sales = sales.filter(created_at__date__lte=parsed)
        result = sales.aggregate(sales_count=Count("id"), revenue=Sum("total_amount"))
        return success(
            {
                "sales_count": result["sales_count"] or 0,
                "revenue": str(result["revenue"] or 0),
            },
            "Sales report generated.",
        )
