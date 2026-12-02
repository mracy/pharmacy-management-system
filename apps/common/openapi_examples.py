_TIMESTAMP = "2026-12-02T09:00:00Z"


def _success(data, message="Request successful."):
    return {"success": True, "message": message, "data": data}


def _operation(data, *, request=None, status="200", message="Request successful.", parameters=None, headers=None):
    operation = {"response_status": status, "response": _success(data, message)}
    if request is not None:
        operation["request"] = request
    if parameters:
        operation["parameters"] = parameters
    if headers:
        operation["parameters"] = operation.get("parameters", []) + headers
    return operation


def _no_content():
    return {"response_status": "204"}


def _page(result):
    return {"count": 1, "next": None, "previous": None, "results": [result]}


_BRANCH = {
    "id": 1,
    "name": "Demo Central Pharmacy",
    "code": "CENTRAL",
    "address": "100 Example Avenue",
    "phone": "+1-555-0101",
    "email": "central@pharmacy.test",
    "is_active": True,
    "created_at": _TIMESTAMP,
    "updated_at": _TIMESTAMP,
}
_CATEGORY = {
    "id": 1,
    "name": "Demo OTC",
    "description": "Development-only sample catalog.",
    "created_at": _TIMESTAMP,
}
_MEDICINE = {
    "id": 1,
    "name": "Demo Paracetamol 500 mg",
    "generic_name": "Paracetamol",
    "category": 1,
    "category_name": "Demo OTC",
    "manufacturer": "Demo Manufacturer",
    "description": "Development seed item; not medical advice.",
    "selling_price": "2.50",
    "is_active": True,
    "created_at": _TIMESTAMP,
    "updated_at": _TIMESTAMP,
}
_BATCH = {
    "id": 1,
    "medicine": 1,
    "medicine_name": "Demo Paracetamol 500 mg",
    "batch_number": "DEMO-PARA-001",
    "expiry_date": "2027-12-02",
    "purchase_price": "1.00",
    "selling_price": "2.50",
    "created_at": _TIMESTAMP,
}
_USER = {
    "id": 2,
    "email": "staff@pharmacy.test",
    "first_name": "Demo",
    "last_name": "Staff",
    "role": "STAFF",
    "is_active": True,
    "branch_ids": [1],
}
_INVENTORY = {
    "id": 1,
    "branch": 1,
    "medicine_batch": 1,
    "medicine_id": 1,
    "medicine_name": "Demo Paracetamol 500 mg",
    "batch_number": "DEMO-PARA-001",
    "expiry_date": "2027-12-02",
    "quantity": 50,
    "reserved_quantity": 0,
    "available_quantity": 50,
    "created_at": _TIMESTAMP,
    "updated_at": _TIMESTAMP,
}
_SALE = {
    "id": 1,
    "invoice_number": "INV-2026-ABC123DEF456",
    "branch": 1,
    "customer_name": "Example Customer",
    "customer_phone": "+1-555-0199",
    "subtotal": "5.00",
    "discount_amount": "0.00",
    "tax_amount": "0.00",
    "total_amount": "5.00",
    "payment_method": "CASH",
    "payment_status": "PAID",
    "status": "COMPLETED",
    "created_by": 1,
    "created_by_email": "admin@pharmacy.test",
    "created_at": _TIMESTAMP,
    "items": [
        {
            "id": 1,
            "medicine_batch": 1,
            "medicine_name": "Demo Paracetamol 500 mg",
            "batch_number": "DEMO-PARA-001",
            "quantity": 2,
            "unit_price": "2.50",
            "discount_amount": "0.00",
            "subtotal": "5.00",
        }
    ],
}


def _crud_examples(collection_path, request, response):
    detail_path = collection_path[:-1] + "/{id}/"
    return {
        collection_path: {
            "get": _operation(_page(response)),
            "post": _operation(response, request=request, status="201"),
        },
        detail_path: {
            "get": _operation(response),
            "put": _operation(response, request=request),
            "patch": _operation(response, request=request),
            "delete": _no_content(),
        },
    }


OPENAPI_EXAMPLES = {
    "/api/v1/auth/login/": {
        "post": _operation(
            {
                "access": "<access-token>",
                "refresh": "<refresh-token>",
                "user": {"id": 1, "email": "admin@pharmacy.test", "role": "SUPER_ADMIN"},
            },
            request={"email": "admin@pharmacy.test", "password": "<DEMO_PASSWORD>"},
            message="Login successful.",
        )
    },
    "/api/v1/auth/logout/": {
        "post": _operation(
            None,
            request={"refresh": "<refresh-token>"},
            message="Logout successful.",
        )
    },
    "/api/v1/auth/me/": {
        "get": _operation(
            {
                "id": 1,
                "email": "admin@pharmacy.test",
                "first_name": "Demo",
                "last_name": "Super Admin",
                "role": "SUPER_ADMIN",
                "branches": [
                    {"id": 1, "name": "Demo Central Pharmacy", "code": "CENTRAL"},
                    {"id": 2, "name": "Demo West Pharmacy", "code": "WEST"},
                ],
            }
        )
    },
    "/api/v1/auth/refresh/": {
        "post": _operation(
            {"access": "<new-access-token>", "refresh": "<new-refresh-token>"},
            request={"refresh": "<refresh-token>"},
        )
    },
    **_crud_examples(
        "/api/v1/branches/",
        {
            "name": "Demo Central Pharmacy",
            "code": "CENTRAL",
            "address": "100 Example Avenue",
            "phone": "+1-555-0101",
            "email": "central@pharmacy.test",
            "is_active": True,
        },
        _BRANCH,
    ),
    **_crud_examples(
        "/api/v1/users/",
        {
            "email": "staff@pharmacy.test",
            "first_name": "Demo",
            "last_name": "Staff",
            "role": "STAFF",
            "is_active": True,
            "branch_ids": [1],
            "password": "<strong-password>",
        },
        _USER,
    ),
    **_crud_examples(
        "/api/v1/medicine-categories/",
        {"name": "Demo OTC", "description": "Development-only sample catalog."},
        _CATEGORY,
    ),
    **_crud_examples(
        "/api/v1/medicines/",
        {
            "name": "Demo Paracetamol 500 mg",
            "generic_name": "Paracetamol",
            "category": 1,
            "manufacturer": "Demo Manufacturer",
            "description": "Development seed item; not medical advice.",
            "selling_price": "2.50",
            "is_active": True,
        },
        _MEDICINE,
    ),
    **_crud_examples(
        "/api/v1/medicine-batches/",
        {
            "medicine": 1,
            "batch_number": "DEMO-PARA-001",
            "expiry_date": "2027-12-02",
            "purchase_price": "1.00",
            "selling_price": "2.50",
        },
        _BATCH,
    ),
    "/api/v1/inventory/": {
        "get": _operation(
            _page(_INVENTORY),
            parameters=[
                {"name": "branch_id", "in": "query", "required": True, "schema": {"type": "integer"}, "example": 1},
                {"name": "medicine_id", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 1},
            ],
        )
    },
    "/api/v1/inventory/{id}/": {
        "get": _operation(_INVENTORY),
    },
    "/api/v1/inventory/receive/": {
        "post": _operation(
            _INVENTORY,
            request={"branch_id": 1, "medicine_batch_id": 1, "quantity": 50, "reason": "Initial stock receipt"},
            status="201",
            message="Stock received.",
        )
    },
    "/api/v1/inventory/adjust/": {
        "post": _operation(
            {**_INVENTORY, "quantity": 48, "available_quantity": 48},
            request={"branch_id": 1, "medicine_batch_id": 1, "quantity": -2, "reason": "Damaged stock"},
            message="Stock adjusted.",
        )
    },
    "/api/v1/inventory/transfer/": {
        "post": _operation(
            {
                "source": {**_INVENTORY, "quantity": 45, "available_quantity": 45},
                "destination": {
                    **_INVENTORY,
                    "id": 2,
                    "branch": 2,
                    "quantity": 5,
                    "available_quantity": 5,
                },
            },
            request={
                "source_branch_id": 1,
                "destination_branch_id": 2,
                "medicine_batch_id": 1,
                "quantity": 5,
                "reason": "Branch stock transfer",
            },
            message="Stock transferred.",
        )
    },
    "/api/v1/inventory/low-stock/": {
        "get": _operation(
            [{**_INVENTORY, "quantity": 4, "available_quantity": 4}],
            parameters=[
                {"name": "branch_id", "in": "query", "required": True, "schema": {"type": "integer"}, "example": 1},
                {"name": "threshold", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 10},
            ],
        )
    },
    "/api/v1/inventory/expiring/": {
        "get": _operation(
            [
                {
                    **_INVENTORY,
                    "id": 2,
                    "medicine_batch": 2,
                    "medicine_id": 2,
                    "medicine_name": "Demo Vitamin C 500 mg",
                    "batch_number": "DEMO-VITC-EXP-001",
                    "expiry_date": "2026-12-20",
                    "quantity": 5,
                    "available_quantity": 5,
                }
            ],
            parameters=[
                {"name": "branch_id", "in": "query", "required": True, "schema": {"type": "integer"}, "example": 1},
                {"name": "days", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 30},
            ],
        )
    },
    "/api/v1/inventory/movements/": {
        "get": _operation(
            [
                {
                    "id": 1,
                    "branch": 1,
                    "medicine_batch": 1,
                    "medicine_name": "Demo Paracetamol 500 mg",
                    "movement_type": "STOCK_RECEIVED",
                    "quantity": 50,
                    "previous_quantity": 0,
                    "new_quantity": 50,
                    "reference_type": "",
                    "reference_id": "",
                    "performed_by": 1,
                    "reason": "Initial development demo stock",
                    "created_at": _TIMESTAMP,
                }
            ],
            parameters=[
                {"name": "branch_id", "in": "query", "required": True, "schema": {"type": "integer"}, "example": 1},
            ],
        )
    },
    "/api/v1/reports/inventory/": {
        "get": _operation(
            [{"branch_id": 1, "branch__name": "Demo Central Pharmacy", "sku_count": 2, "total_units": 100}],
            message="Inventory report generated.",
            parameters=[
                {"name": "branch_id", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 1},
            ],
        )
    },
    "/api/v1/reports/expiry/": {
        "get": _operation(
            [_INVENTORY],
            message="Expiry report generated.",
            parameters=[
                {"name": "branch_id", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 1},
                {"name": "days", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 90},
            ],
        )
    },
    "/api/v1/reports/sales/": {
        "get": _operation(
            {"sales_count": 1, "revenue": "5.00"},
            message="Sales report generated.",
            parameters=[
                {"name": "branch_id", "in": "query", "required": False, "schema": {"type": "integer"}, "example": 1},
                {"name": "date_from", "in": "query", "required": False, "schema": {"type": "string", "format": "date"}, "example": "2026-12-01"},
                {"name": "date_to", "in": "query", "required": False, "schema": {"type": "string", "format": "date"}, "example": "2026-12-31"},
            ],
        )
    },
    "/api/v1/sales/": {
        "get": _operation(_page(_SALE)),
        "post": _operation(
            _SALE,
            request={
                "branch_id": 1,
                "payment_method": "CASH",
                "customer_name": "Example Customer",
                "customer_phone": "+1-555-0199",
                "items": [{"medicine_id": 1, "quantity": 2}],
                "discount_amount": "0.00",
                "tax_amount": "0.00",
            },
            status="201",
            message="Sale created successfully.",
            headers=[
                {
                    "name": "Idempotency-Key",
                    "in": "header",
                    "required": False,
                    "schema": {"type": "string"},
                    "example": "sale-example-001",
                }
            ],
        ),
    },
    "/api/v1/sales/{id}/": {"get": _operation(_SALE)},
    "/api/v1/sales/{id}/invoice/": {"get": _operation(_SALE)},
    "/api/v1/sales/{id}/cancel/": {
        "post": _operation({**_SALE, "status": "CANCELLED"}, message="Sale cancelled and stock returned.")
    },
}


def _schema_for_example(value):
    if isinstance(value, dict):
        return {
            "type": "object",
            "properties": {key: _schema_for_example(item) for key, item in value.items()},
            "required": list(value),
        }
    if isinstance(value, list):
        return {"type": "array", "items": _schema_for_example(value[0]) if value else {}}
    if isinstance(value, bool):
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        return {"type": "string"}
    return {}


def _wrap_response_schema(data_schema):
    if data_schema.get("properties", {}).get("success"):
        return data_schema
    return {
        "type": "object",
        "required": ["success", "message", "data"],
        "properties": {
            "success": {"type": "boolean"},
            "message": {"type": "string"},
            "data": data_schema,
        },
    }


def _add_request_example(operation, value):
    request_body = operation.setdefault("requestBody", {"required": True, "content": {}})
    content = request_body.setdefault("content", {}).setdefault("application/json", {})
    content.setdefault("schema", _schema_for_example(value))
    content["examples"] = {
        "Example": {"summary": "Example request", "value": value},
    }


def _add_response_example(operation, status, value):
    response = operation.setdefault("responses", {}).setdefault(status, {"description": "Successful response."})
    content = response.setdefault("content", {}).setdefault("application/json", {})
    data_schema = content.get("schema") or _schema_for_example(value["data"])
    content["schema"] = _wrap_response_schema(data_schema)
    content["examples"] = {
        "Example": {"summary": "Example response", "value": value},
    }


def _add_parameters(operation, parameters):
    existing = operation.setdefault("parameters", [])
    for example in parameters:
        parameter = next(
            (
                item
                for item in existing
                if item.get("name") == example["name"] and item.get("in") == example["in"]
            ),
            None,
        )
        if parameter is None:
            parameter = {
                "name": example["name"],
                "in": example["in"],
                "required": example.get("required", False),
                "schema": example["schema"],
            }
            existing.append(parameter)
        parameter["required"] = example.get("required", parameter.get("required", False))
        parameter["schema"] = example.get("schema", parameter.get("schema", {}))
        parameter["example"] = example["example"]


def add_openapi_examples(result, generator, request, public):
    paths = result.get("paths", {})
    for path, methods in OPENAPI_EXAMPLES.items():
        path_item = paths.get(path, {})
        for method, example in methods.items():
            operation = path_item.get(method)
            if operation is None:
                continue
            if "request" in example:
                _add_request_example(operation, example["request"])
            if "response" in example:
                _add_response_example(operation, example["response_status"], example["response"])
            if "parameters" in example:
                _add_parameters(operation, example["parameters"])
            for parameter in operation.get("parameters", []):
                if parameter.get("in") == "path" and parameter.get("name") == "id":
                    parameter["example"] = 1
    return result
