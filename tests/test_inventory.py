import pytest

from apps.branches.models import Branch
from apps.inventory.models import Inventory, StockMovement
from apps.inventory.services import InsufficientStock, adjust_stock, receive_stock, transfer_stock


@pytest.mark.django_db
def test_receive_stock_records_movement(pharmacy_data):
    data = pharmacy_data
    inventory = receive_stock(
        branch=data["branch"],
        medicine_batch=data["batch"],
        quantity=5,
        performed_by=data["user"],
    )

    inventory.refresh_from_db()
    movement = StockMovement.objects.get(branch=data["branch"])
    assert inventory.quantity == 15
    assert movement.movement_type == StockMovement.MovementType.STOCK_RECEIVED
    assert movement.previous_quantity == 10
    assert movement.new_quantity == 15


@pytest.mark.django_db
def test_adjustment_cannot_create_negative_stock(pharmacy_data):
    data = pharmacy_data

    with pytest.raises(InsufficientStock):
        adjust_stock(
            branch=data["branch"],
            medicine_batch=data["batch"],
            quantity=-11,
            performed_by=data["user"],
            reason="Count correction",
        )

    data["inventory"].refresh_from_db()
    assert data["inventory"].quantity == 10
    assert StockMovement.objects.count() == 0


@pytest.mark.django_db
def test_transfer_updates_both_branches_and_records_movements(pharmacy_data):
    data = pharmacy_data
    destination = Branch.objects.create(name="West", code="WEST", address="2 West Road")

    source_inventory, destination_inventory = transfer_stock(
        source_branch=data["branch"],
        destination_branch=destination,
        medicine_batch=data["batch"],
        quantity=3,
        performed_by=data["user"],
    )

    assert source_inventory.quantity == 7
    assert destination_inventory.quantity == 3
    assert StockMovement.objects.filter(movement_type__in=["TRANSFER_IN", "TRANSFER_OUT"]).count() == 2


@pytest.mark.django_db
def test_transfer_rejects_insufficient_stock_without_partial_change(pharmacy_data):
    data = pharmacy_data
    destination = Branch.objects.create(name="West", code="WEST", address="2 West Road")

    with pytest.raises(InsufficientStock):
        transfer_stock(
            source_branch=data["branch"],
            destination_branch=destination,
            medicine_batch=data["batch"],
            quantity=11,
            performed_by=data["user"],
        )

    data["inventory"].refresh_from_db()
    assert data["inventory"].quantity == 10
    assert not Inventory.objects.filter(branch=destination).exists()
    assert StockMovement.objects.count() == 0
