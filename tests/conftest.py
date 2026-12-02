from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.inventory.models import Inventory
from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory


@pytest.fixture
def pharmacy_data(db):
    branch = Branch.objects.create(name="Central", code="CENTRAL", address="1 Main Street")
    category = MedicineCategory.objects.create(name="Analgesic")
    medicine = Medicine.objects.create(
        name="Paracetamol 500mg",
        generic_name="Paracetamol",
        category=category,
        selling_price=Decimal("3.00"),
    )
    batch = MedicineBatch.objects.create(
        medicine=medicine,
        batch_number="P-001",
        expiry_date=timezone.localdate() + timedelta(days=90),
        purchase_price=Decimal("1.00"),
        selling_price=Decimal("2.50"),
    )
    inventory = Inventory.objects.create(branch=branch, medicine_batch=batch, quantity=10)
    user = User.objects.create_user(email="staff@example.com", password="Strong-test-pass-123", role=User.Role.STAFF)
    user.branches.add(branch)
    client = APIClient()
    client.force_authenticate(user)
    return {
        "branch": branch,
        "category": category,
        "medicine": medicine,
        "batch": batch,
        "inventory": inventory,
        "user": user,
        "client": client,
    }
