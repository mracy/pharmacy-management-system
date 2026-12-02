from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.branches.models import Branch
from apps.inventory.models import Inventory
from apps.inventory.services import receive_stock
from apps.medicines.models import Medicine, MedicineBatch, MedicineCategory
from apps.sales.models import Sale
from apps.sales.services import create_sale


class Command(BaseCommand):
    help = "Create repeatable development accounts, catalog, stock, and sample sales."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data can only be seeded when DEBUG=True.")

        with transaction.atomic():
            branches = self._seed_branches()
            admin = self._seed_user(
                email="admin@pharmacy.test",
                password="48291037",
                role=User.Role.SUPER_ADMIN,
                branches=list(branches.values()),
                is_superuser=True,
            )
            branch_admin = self._seed_user(
                email="branch.admin@pharmacy.test",
                password="73910482",
                role=User.Role.BRANCH_ADMIN,
                branches=[branches["CENTRAL"]],
            )
            staff = self._seed_user(
                email="staff@pharmacy.test",
                password="91528364",
                role=User.Role.STAFF,
                branches=[branches["CENTRAL"]],
            )
            batches = self._seed_catalog()
            self._seed_stock(branches, batches, admin)
            self._seed_sale(branches["CENTRAL"], batches[0][0].medicine_id, admin)

        self.stdout.write(self.style.SUCCESS("Development demo data is ready."))
        self.stdout.write("Demo accounts: admin@pharmacy.test, branch.admin@pharmacy.test, staff@pharmacy.test")
        self.stdout.write(f"Assigned branch admin: {branch_admin.email}; staff: {staff.email}")
        self.stdout.write("Demo sale: one completed sale is available for sales and report endpoints.")

    @staticmethod
    def _seed_branches():
        definitions = {
            "CENTRAL": {
                "name": "Demo Central Pharmacy",
                "address": "100 Example Avenue",
                "phone": "+1-555-0101",
                "email": "central@pharmacy.test",
            },
            "WEST": {
                "name": "Demo West Pharmacy",
                "address": "200 Sample Road",
                "phone": "+1-555-0102",
                "email": "west@pharmacy.test",
            },
        }
        branches = {}
        for code, defaults in definitions.items():
            branch, _ = Branch.objects.update_or_create(code=code, defaults=defaults)
            branches[code] = branch
        return branches

    @staticmethod
    def _seed_user(*, email, password, role, branches, is_superuser=False):
        user = User.objects.filter(email=email).first()
        if user is None:
            user = User.objects.create_user(
                email=email,
                password=password,
                role=role,
                is_staff=is_superuser,
                is_superuser=is_superuser,
                first_name="Demo",
                last_name=role.replace("_", " ").title(),
            )
        else:
            user.role = role
            user.is_active = True
            user.is_staff = is_superuser
            user.is_superuser = is_superuser
            user.set_password(password)
            user.save(update_fields=["role", "is_active", "is_staff", "is_superuser", "password"])
        user.branches.set(branches)
        return user

    @staticmethod
    def _seed_catalog():
        category, _ = MedicineCategory.objects.get_or_create(
            name="Demo OTC",
            defaults={"description": "Development-only sample catalog."},
        )
        definitions = [
            {
                "name": "Demo Paracetamol 500 mg",
                "generic_name": "Paracetamol",
                "batch_number": "DEMO-PARA-001",
                "purchase_price": Decimal("1.00"),
                "selling_price": Decimal("2.50"),
                "expiry_offset_days": 365,
                "initial_quantity": 50,
            },
            {
                "name": "Demo Vitamin C 500 mg",
                "generic_name": "Ascorbic acid",
                "batch_number": "DEMO-VITC-001",
                "purchase_price": Decimal("1.20"),
                "selling_price": Decimal("3.00"),
                "expiry_offset_days": 540,
                "initial_quantity": 50,
            },
            {
                "name": "Demo Vitamin C 500 mg",
                "generic_name": "Ascorbic acid",
                "batch_number": "DEMO-VITC-EXP-001",
                "purchase_price": Decimal("1.20"),
                "selling_price": Decimal("3.00"),
                "expiry_offset_days": 14,
                "initial_quantity": 5,
            },
        ]
        batches = []
        for item in definitions:
            medicine = Medicine.objects.filter(name=item["name"]).order_by("pk").first()
            if medicine is None:
                medicine = Medicine.objects.create(
                    name=item["name"],
                    generic_name=item["generic_name"],
                    category=category,
                    manufacturer="Demo Manufacturer",
                    description="Development seed item; not medical advice.",
                    selling_price=item["selling_price"],
                )
            batch, _ = MedicineBatch.objects.get_or_create(
                medicine=medicine,
                batch_number=item["batch_number"],
                defaults={
                    "expiry_date": timezone.localdate() + timedelta(days=item["expiry_offset_days"]),
                    "purchase_price": item["purchase_price"],
                    "selling_price": item["selling_price"],
                },
            )
            batches.append((batch, item["initial_quantity"]))
        return batches

    @staticmethod
    def _seed_stock(branches, batches, performed_by):
        for branch in branches.values():
            for batch, quantity in batches:
                exists = Inventory.objects.filter(branch=branch, medicine_batch=batch).exists()
                if not exists:
                    receive_stock(
                        branch=branch,
                        medicine_batch=batch,
                        quantity=quantity,
                        performed_by=performed_by,
                        reason="Initial development demo stock",
                    )

    @staticmethod
    def _seed_sale(branch, medicine_id, performed_by):
        create_sale(
            branch=branch,
            created_by=performed_by,
            items=[{"medicine_id": medicine_id, "quantity": 2}],
            payment_method=Sale.PaymentMethod.CASH,
            idempotency_key="seed-demo-sale-central-001",
            customer_name="Demo Customer",
            customer_phone="+1-555-0199",
        )
