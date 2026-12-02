from rest_framework.routers import DefaultRouter

from apps.sales.views import SaleViewSet, SalesReportView

router = DefaultRouter()
router.register("sales", SaleViewSet, basename="sale")
router.register("reports/sales", SalesReportView, basename="sales-report")
urlpatterns = router.urls
