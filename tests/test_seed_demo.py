from io import StringIO

import pytest
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.inventory.models import Inventory, StockMovement
from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory
from apps.sales.models import Sale


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_seed_demo_is_repeatable_and_tracks_initial_stock():
    call_command("seed_demo", stdout=StringIO())
    first_total = sum(Inventory.objects.values_list("quantity", flat=True))
    first_movement_count = StockMovement.objects.count()

    call_command("seed_demo", stdout=StringIO())

    assert first_total == 208
    assert sum(Inventory.objects.values_list("quantity", flat=True)) == first_total
    assert Inventory.objects.count() == 6
    assert StockMovement.objects.count() == first_movement_count == 7
    assert Sale.objects.count() == 1
    assert Sale.objects.get(idempotency_key="seed-demo-sale-central-001").status == Sale.Status.COMPLETED
    assert User.objects.get(email="admin@pharmacy.test").check_password("48291037")
    assert User.objects.get(email="branch.admin@pharmacy.test").check_password("73910482")
    assert User.objects.get(email="staff@pharmacy.test").check_password("91528364")


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_seed_demo_populates_read_endpoints():
    call_command("seed_demo", stdout=StringIO())

    admin = User.objects.get(email="admin@pharmacy.test")
    branch = Branch.objects.get(code="CENTRAL")
    inventory = Inventory.objects.get(
        branch=branch,
        medicine_batch__batch_number="DEMO-PARA-001",
    )
    batch = inventory.medicine_batch
    sale = Sale.objects.get(idempotency_key="seed-demo-sale-central-001")
    client = APIClient()
    client.force_authenticate(user=admin)
    paths = [
        "/api/v1/auth/me/",
        "/api/v1/branches/",
        f"/api/v1/branches/{branch.pk}/",
        f"/api/v1/inventory/?branch_id={branch.pk}",
        f"/api/v1/inventory/{inventory.pk}/",
        f"/api/v1/inventory/low-stock/?branch_id={branch.pk}",
        f"/api/v1/inventory/expiring/?branch_id={branch.pk}&days=30",
        f"/api/v1/inventory/movements/?branch_id={branch.pk}",
        "/api/v1/medicine-batches/",
        f"/api/v1/medicine-batches/{batch.pk}/",
        "/api/v1/medicine-categories/",
        f"/api/v1/medicine-categories/{batch.medicine.category_id}/",
        "/api/v1/medicines/",
        f"/api/v1/medicines/{batch.medicine_id}/",
        f"/api/v1/reports/expiry/?branch_id={branch.pk}&days=90",
        "/api/v1/reports/inventory/",
        f"/api/v1/reports/sales/?branch_id={branch.pk}",
        "/api/v1/sales/",
        f"/api/v1/sales/{sale.pk}/",
        f"/api/v1/sales/{sale.pk}/invoice/",
        "/api/v1/users/",
        f"/api/v1/users/{admin.pk}/",
    ]

    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path
        payload = response.json()
        assert payload["success"] is True, path
        data = payload["data"]
        if isinstance(data, dict) and "results" in data:
            data = data["results"]
        assert data, path


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_seed_demo_handles_existing_duplicate_medicine_names():
    category = MedicineCategory.objects.create(name="Demo OTC")
    medicines = [
        Medicine.objects.create(
            name="Demo Vitamin C 500 mg",
            generic_name="Ascorbic acid",
            category=category,
            selling_price="3.00",
        )
        for _ in range(2)
    ]

    call_command("seed_demo", stdout=StringIO())

    assert Medicine.objects.filter(name="Demo Vitamin C 500 mg").count() == 2
    assert MedicineBatch.objects.filter(
        medicine=medicines[0],
        batch_number="DEMO-VITC-EXP-001",
    ).exists()
