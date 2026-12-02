# Mini Pharmacy Management Backend

A Dockerized Django REST API for multi-branch pharmacy operations. PostgreSQL is authoritative for stock and billing; Redis is used only for short-lived catalog and inventory read caches.

## Features

- Email-based custom users, JWT authentication, refresh-token blacklist logout, and `SUPER_ADMIN`, `BRANCH_ADMIN`, and `STAFF` roles.
- Branch-filtered API access and branch-aware inventory cache keys.
- Medicine categories, medicines, batches, inventory, and append-only stock movement records.
- Stock receive, adjustment, and transfer services with database transactions and nonnegative-stock constraints.
- Atomic FEFO sales with `select_for_update()`, calculated prices, invoice records, and idempotency keys.
- Consistent JSON response envelopes and human-readable API errors.
- OpenAPI schema, Swagger UI, and ReDoc.
- PostgreSQL, Redis, and web services in Docker Compose; Redis LRU/LFU configurations.

## Architecture

Each Django app owns its models, serializers, and HTTP endpoints. Inventory and sale mutations are implemented in service modules so stock changes and movement records commit or roll back together. The database, not the cache, is the source of truth.

```mermaid
erDiagram
  USER }o--o{ BRANCH : assigned_to
  MEDICINE_CATEGORY ||--o{ MEDICINE : groups
  MEDICINE ||--o{ MEDICINE_BATCH : has
  BRANCH ||--o{ INVENTORY : stores
  MEDICINE_BATCH ||--o{ INVENTORY : counted_as
  BRANCH ||--o{ STOCK_MOVEMENT : records
  MEDICINE_BATCH ||--o{ STOCK_MOVEMENT : moved
  BRANCH ||--o{ SALE : serves
  SALE ||--|{ SALE_ITEM : contains
  MEDICINE_BATCH ||--o{ SALE_ITEM : sold_from
```

## Run with Docker Compose

1. Copy `.env.example` to `.env` and set strong, unique values for `SECRET_KEY` and `POSTGRES_PASSWORD`.
2. Start the stack:

   ```sh
   docker compose up --build
   ```

   The web container waits for healthy PostgreSQL and Redis services, applies migrations, and starts Gunicorn.
   Compose reads `.env` for service configuration and keeps `DEBUG=false` in the web container.
3. Create the initial administrator:

   ```sh
   docker compose exec web python manage.py createsuperuser
   ```

4. Open Swagger UI at <http://localhost:8000/api/docs/> or ReDoc at <http://localhost:8000/api/redoc/>. Swagger includes example JSON requests and responses for each API operation; GET examples show query parameters, and DELETE operations correctly return `204 No Content`.

### Seed development data

The repeatable `seed_demo` management command creates two demo branches, demo users, medicines, and batches. It gives the regular batches 50 units per branch, adds a near-expiry batch with 5 units per branch for low-stock and expiry examples, and creates one completed sale for sales and report examples. Stock is received through the inventory service and tracked with movement records. The command does not replenish existing inventory or duplicate the seeded sale on subsequent runs.

After seeding, query inventory with `branch_id`, low stock with `branch_id` (and optionally `threshold`), and expiring inventory with `branch_id` plus `days=30`. The sales and sales-report endpoints will have a completed demo sale.

Run the command with development settings:

```powershell
docker compose exec -e DEBUG=true -e DJANGO_SETTINGS_MODULE=config.settings.development web python manage.py seed_demo
```

The command refuses to run unless `DEBUG=True`. The three development accounts have distinct 8-digit passwords:

| Email | Role | Password |
|---|---|---|
| `admin@pharmacy.test` | `SUPER_ADMIN` | `48291037` |
| `branch.admin@pharmacy.test` | `BRANCH_ADMIN` | `73910482` |
| `staff@pharmacy.test` | `STAFF` | `91528364` |

These are development-only accounts; do not enable demo data or use these credentials in production.

Migrations run at container startup. To run them explicitly:

```sh
docker compose exec web python manage.py migrate
```

## Redis eviction profile

Redis is configured by the `REDIS_CONFIG` environment variable. The default `.env.example` selects `docker/redis/redis-lru.conf` (`allkeys-lru`). To use LFU, set:

```env
REDIS_CONFIG=./docker/redis/redis-lfu.conf
```

Then recreate Redis and the web service:

```sh
docker compose up -d --force-recreate redis web
```

Both configurations limit Redis to 128 MB. Redis eviction is approximate; PostgreSQL remains the inventory authority.

## API overview

All API routes are under `/api/v1/`. Authenticated requests use `Authorization: Bearer <access-token>`.

| Area | Routes |
|---|---|
| Authentication | `POST auth/login/`, `POST auth/refresh/`, `POST auth/logout/`, `GET auth/me/` |
| Users and branches | `users/`, `branches/` |
| Catalog | `medicines/`, `medicine-categories/`, `medicine-batches/` |
| Inventory | `inventory/?branch_id=...`, `inventory/low-stock/`, `inventory/expiring/`, `inventory/movements/`, `inventory/receive/`, `inventory/adjust/`, `inventory/transfer/` |
| Sales | `sales/`, `sales/{id}/`, `sales/{id}/invoice/`, `sales/{id}/cancel/` |
| Reports | `reports/sales/?branch_id=...`, `reports/inventory/`, `reports/expiry/?days=...` |

Inventory collection and inventory report reads require (or can accept) a `branch_id` as documented in Swagger; the inventory detail endpoint (`GET /api/v1/inventory/{id}/`) does not require that query parameter. Inventory results are limited to branches assigned to the caller, except for Super Admins. Sales accept medicine IDs and quantities; the server selects unexpired batches by FEFO and uses batch prices. Send an `Idempotency-Key` header when creating a sale so retries return the original invoice.

Each medicine's `batch_number` must be unique. If the batch already exists, update it with `PATCH /api/v1/medicine-batches/{id}/` instead of posting a duplicate.

`tax_amount` is optional and defaults to `0.00`; any supplied amount is included in the server-calculated total. Payment methods are recorded for local development without calling an external payment gateway. Cancelling a sale restores stock and marks the sale cancelled; it does not initiate a payment refund.

Example sale request:

```http
POST /api/v1/sales/
Authorization: Bearer <access-token>
Idempotency-Key: checkout-unique-identifier
Content-Type: application/json

{
  "branch_id": 1,
  "payment_method": "CASH",
  "items": [{"medicine_id": 1, "quantity": 2}]
}
```

Successful responses contain `success`, `message`, and `data`. Errors contain `success: false`, a readable `message`, stable `error_code`, and `details`. Credentials and stack traces are not returned.

## Local development and tests

Use Python 3.12 and PostgreSQL. The development settings load the workspace `.env` with `python-dotenv`; variables already set in the process environment take precedence. The example sets `DEBUG=true` for local development; Compose overrides it to `false` for its web container. Install dependencies and run:

```sh
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Run tests against PostgreSQL (not SQLite):

```sh
docker compose up -d db
docker compose run --rm web pytest
```

Lint and check migrations:

```sh
ruff check .
python manage.py makemigrations --check --dry-run
```

## Security notes

- Never commit `.env`; `.env.example` contains placeholders only.
- Production settings disable debug mode and enforce secure cookies and HSTS. Terminate HTTPS correctly before enabling `SECURE_SSL_REDIRECT`.
- JWT access tokens are short-lived; refresh tokens can be blacklisted on logout.
- Role checks and assigned-branch querysets are enforced server-side.
- Stock changes are performed through service functions and backed by PostgreSQL constraints.
