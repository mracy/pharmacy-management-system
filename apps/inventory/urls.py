from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.inventory.views import (
    AdjustStockView,
    ExpiryReportView,
    InventoryReportView,
    InventoryViewSet,
    ReceiveStockView,
    TransferStockView,
)

router = DefaultRouter()
router.register("inventory", InventoryViewSet, basename="inventory")

urlpatterns = [
    path("inventory/receive/", ReceiveStockView.as_view(), name="inventory-receive"),
    path("inventory/adjust/", AdjustStockView.as_view(), name="inventory-adjust"),
    path("inventory/transfer/", TransferStockView.as_view(), name="inventory-transfer"),
    path("reports/inventory/", InventoryReportView.as_view(), name="inventory-report"),
    path("reports/expiry/", ExpiryReportView.as_view(), name="expiry-report"),
] + router.urls
