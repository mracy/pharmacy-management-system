from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

import pytest
from django.db import close_old_connections
from django.utils import timezone

from apps.inventory.models import Inventory, StockMovement
from apps.medicines.models import MedicineBatch
from apps.sales.models import Sale
from apps.sales.services import create_sale


@pytest.mark.django_db
def test_sale_calculates_total_and_deducts_fefo_inventory(pharmacy_data):
    data = pharmacy_data
    earlier_batch = MedicineBatch.objects.create(
        medicine=data["medicine"],
        batch_number="P-000",
        expiry_date=timezone.localdate() + timedelta(days=30),
        purchase_price=Decimal("0.80"),
        selling_price=Decimal("2.00"),
    )
    earlier_inventory = Inventory.objects.create(branch=data["branch"], medicine_batch=earlier_batch, quantity=3)

    sale = create_sale(
        branch=data["branch"],
        created_by=data["user"],
        items=[{"medicine_id": data["medicine"].pk, "quantity": 4}],
        payment_method=Sale.PaymentMethod.CASH,
    )

    earlier_inventory.refresh_from_db()
    data["inventory"].refresh_from_db()
    assert sale.total_amount == Decimal("8.50")
    assert earlier_inventory.quantity == 0
    assert data["inventory"].quantity == 9
    assert sale.items.count() == 2
    assert StockMovement.objects.filter(reference_id=str(sale.pk)).count() == 2


@pytest.mark.django_db
def test_idempotency_key_returns_existing_sale_without_second_deduction(pharmacy_data):
    data = pharmacy_data
    arguments = {
        "branch": data["branch"],
        "created_by": data["user"],
        "items": [{"medicine_id": data["medicine"].pk, "quantity": 2}],
        "payment_method": Sale.PaymentMethod.CASH,
        "idempotency_key": "checkout-001",
    }

    first = create_sale(**arguments)
    repeated = create_sale(**arguments)

    data["inventory"].refresh_from_db()
    assert repeated.pk == first.pk
    assert data["inventory"].quantity == 8
    assert Sale.objects.count() == 1


@pytest.mark.django_db
def test_insufficient_stock_does_not_create_partial_sale(pharmacy_data):
    from apps.inventory.services import InsufficientStock

    data = pharmacy_data
    with pytest.raises(InsufficientStock):
        create_sale(
            branch=data["branch"],
            created_by=data["user"],
            items=[{"medicine_id": data["medicine"].pk, "quantity": 11}],
            payment_method=Sale.PaymentMethod.CASH,
        )

    data["inventory"].refresh_from_db()
    assert data["inventory"].quantity == 10
    assert Sale.objects.count() == 0
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_expired_batches_are_not_counted_as_saleable_stock(pharmacy_data):
    from apps.inventory.services import InsufficientStock

    data = pharmacy_data
    expired_batch = MedicineBatch.objects.create(
        medicine=data["medicine"],
        batch_number="P-EXPIRED",
        expiry_date=timezone.localdate() - timedelta(days=1),
        purchase_price=Decimal("0.50"),
        selling_price=Decimal("1.00"),
    )
    Inventory.objects.create(branch=data["branch"], medicine_batch=expired_batch, quantity=20)

    with pytest.raises(InsufficientStock):
        create_sale(
            branch=data["branch"],
            created_by=data["user"],
            items=[{"medicine_id": data["medicine"].pk, "quantity": 11}],
            payment_method=Sale.PaymentMethod.CASH,
        )

    data["inventory"].refresh_from_db()
    assert data["inventory"].quantity == 10
    assert Sale.objects.count() == 0


@pytest.mark.django_db(transaction=True)
def test_concurrent_sales_cannot_sell_same_last_unit(pharmacy_data):
    from apps.inventory.services import InsufficientStock

    data = pharmacy_data
    data["inventory"].quantity = 1
    data["inventory"].save(update_fields=["quantity"])
    barrier = Barrier(2)

    def attempt(key):
        close_old_connections()
        barrier.wait()
        try:
            create_sale(
                branch=data["branch"],
                created_by=data["user"],
                items=[{"medicine_id": data["medicine"].pk, "quantity": 1}],
                payment_method=Sale.PaymentMethod.CASH,
                idempotency_key=key,
            )
            return "sold"
        except InsufficientStock:
            return "insufficient"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["parallel-a", "parallel-b"]))

    data["inventory"].refresh_from_db()
    assert sorted(results) == ["insufficient", "sold"]
    assert data["inventory"].quantity == 0
    assert Sale.objects.count() == 1
