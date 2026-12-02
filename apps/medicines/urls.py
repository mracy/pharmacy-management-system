from rest_framework.routers import DefaultRouter

from apps.medicines.views import MedicineBatchViewSet, MedicineCategoryViewSet, MedicineViewSet

router = DefaultRouter()
router.register("medicines", MedicineViewSet, basename="medicine")
router.register("medicine-categories", MedicineCategoryViewSet, basename="medicine-category")
router.register("medicine-batches", MedicineBatchViewSet, basename="medicine-batch")
urlpatterns = router.urls
