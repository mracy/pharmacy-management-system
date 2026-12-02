import json

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.inventory.models import Inventory
from apps.inventory.services import receive_stock


@pytest.mark.django_db
def test_inventory_endpoint_is_branch_scoped(pharmacy_data):
    data = pharmacy_data
    response = data["client"].get("/api/v1/inventory/", {"branch_id": data["branch"].pk})
    payload = json.loads(response.content)

    assert response.status_code == 200
    assert payload["success"] is True
    assert len(payload["data"]["results"]) == 1


@pytest.mark.django_db
def test_staff_cannot_read_another_branches_inventory(pharmacy_data):
    data = pharmacy_data
    other_branch = Branch.objects.create(name="West", code="WEST", address="2 West Road")
    response = data["client"].get("/api/v1/inventory/", {"branch_id": other_branch.pk})
    payload = json.loads(response.content)

    assert response.status_code == 403
    assert payload["success"] is False
    assert payload["error_code"] == "PERMISSION_DENIED"


@pytest.mark.django_db
def test_inventory_detail_does_not_require_branch_query_parameter(pharmacy_data):
    data = pharmacy_data

    response = data["client"].get(f"/api/v1/inventory/{data['inventory'].pk}/")
    payload = json.loads(response.content)

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["id"] == data["inventory"].pk


@pytest.mark.django_db
def test_inventory_detail_is_scoped_to_assigned_branches(pharmacy_data):
    data = pharmacy_data
    other_branch = Branch.objects.create(name="West", code="WEST", address="2 West Road")
    other_inventory = Inventory.objects.create(
        branch=other_branch,
        medicine_batch=data["batch"],
        quantity=4,
    )

    response = data["client"].get(f"/api/v1/inventory/{other_inventory.pk}/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_duplicate_medicine_batch_returns_field_specific_error(pharmacy_data):
    data = pharmacy_data
    data["user"].role = User.Role.BRANCH_ADMIN
    data["user"].save(update_fields=["role"])

    response = data["client"].post(
        "/api/v1/medicine-batches/",
        {
            "medicine": data["medicine"].pk,
            "batch_number": data["batch"].batch_number,
            "expiry_date": data["batch"].expiry_date.isoformat(),
            "purchase_price": "1.00",
            "selling_price": "2.50",
        },
        format="json",
    )
    payload = json.loads(response.content)

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["details"] == {
        "batch_number": ["This batch number is already used for this medicine."]
    }


@pytest.mark.django_db
def test_login_returns_jwt_tokens(pharmacy_data):
    response = APIClient().post(
        "/api/v1/auth/login/",
        {"email": pharmacy_data["user"].email, "password": "Strong-test-pass-123"},
        format="json",
    )
    payload = json.loads(response.content)

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["access"]
    assert payload["data"]["refresh"]


@pytest.mark.django_db
def test_invalid_login_uses_standard_error_envelope(pharmacy_data):
    response = APIClient().post(
        "/api/v1/auth/login/",
        {"email": pharmacy_data["user"].email, "password": "wrong-password"},
        format="json",
    )
    payload = json.loads(response.content)

    assert response.status_code == 401
    assert payload["success"] is False
    assert payload["error_code"] == "AUTHENTICATION_FAILED"


@pytest.mark.django_db
def test_insufficient_sale_returns_human_readable_error(pharmacy_data):
    data = pharmacy_data
    response = data["client"].post(
        "/api/v1/sales/",
        {
            "branch_id": data["branch"].pk,
            "payment_method": "CASH",
            "items": [{"medicine_id": data["medicine"].pk, "quantity": 11}],
        },
        format="json",
    )
    payload = json.loads(response.content)

    assert response.status_code == 409
    assert payload["success"] is False
    assert payload["error_code"] == "INSUFFICIENT_STOCK"
    assert payload["details"]["available_quantity"] == 10
    assert payload["details"]["requested_quantity"] == 11


@pytest.mark.django_db
def test_inventory_cache_is_branch_isolated(pharmacy_data):
    data = pharmacy_data
    other_branch = Branch.objects.create(name="West", code="WEST", address="2 West Road")
    data["user"].branches.add(other_branch)
    Inventory.objects.create(branch=other_branch, medicine_batch=data["batch"], quantity=4)
    cache.clear()

    first = data["client"].get("/api/v1/inventory/", {"branch_id": data["branch"].pk})
    second = data["client"].get("/api/v1/inventory/", {"branch_id": other_branch.pk})
    first_payload = json.loads(first.content)
    second_payload = json.loads(second.content)

    assert first_payload["data"]["results"][0]["quantity"] == 10
    assert second_payload["data"]["results"][0]["quantity"] == 4
    assert cache.get(f"pharmacy:branch:{data['branch'].pk}:inventory:all") is not None
    assert cache.get(f"pharmacy:branch:{other_branch.pk}:inventory:all") is not None


@pytest.mark.django_db(transaction=True)
def test_stock_receive_invalidates_inventory_cache(pharmacy_data):
    data = pharmacy_data
    cache.clear()
    cache_key = f"pharmacy:branch:{data['branch'].pk}:inventory:all"
    data["client"].get("/api/v1/inventory/", {"branch_id": data["branch"].pk})
    assert cache.get(cache_key) is not None

    receive_stock(
        branch=data["branch"],
        medicine_batch=data["batch"],
        quantity=1,
        performed_by=data["user"],
    )

    assert cache.get(cache_key) is None
    response = data["client"].get("/api/v1/inventory/", {"branch_id": data["branch"].pk})
    payload = json.loads(response.content)
    assert payload["data"]["results"][0]["quantity"] == 11
