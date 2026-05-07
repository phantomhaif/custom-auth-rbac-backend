"""Mock business endpoints to demonstrate the access-control flow.

Per the spec there are no real DB tables for these objects — each list is an
in-memory dict keyed by id. Every record carries an `owner_id` so the
"own / all" permission split can be exercised:

  * If the caller's role grants `*_all_permission`, they see/modify everything.
  * If only `read_permission`/`update_permission`/`delete_permission` are
    granted, results are filtered to records where owner_id == request.user.id.
  * Otherwise → HTTP 403.
"""
from __future__ import annotations

import itertools
from copy import deepcopy

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from permissions_app.permissions import require_permission


def _make_store(seed):
    return {item["id"]: dict(item) for item in seed}


# Pre-seeded mock data. owner_id refers to seeded users (alice=2, bob=3, etc.)
PRODUCTS = _make_store([
    {"id": 1, "name": "Widget A",  "price": 100.0, "owner_id": 2},
    {"id": 2, "name": "Widget B",  "price": 250.5, "owner_id": 3},
    {"id": 3, "name": "Gizmo X",   "price":  42.0, "owner_id": 2},
    {"id": 4, "name": "Gadget Z",  "price":  17.0, "owner_id": 4},
])

ORDERS = _make_store([
    {"id": 1, "product_id": 1, "qty": 2, "owner_id": 2},
    {"id": 2, "product_id": 4, "qty": 1, "owner_id": 3},
    {"id": 3, "product_id": 2, "qty": 5, "owner_id": 4},
])

SHOPS = _make_store([
    {"id": 1, "name": "North Branch", "city": "Moscow",        "owner_id": 2},
    {"id": 2, "name": "South Branch", "city": "Saint Petersburg", "owner_id": 3},
])

_id_counters: dict[str, itertools.count] = {
    "products": itertools.count(max(PRODUCTS) + 1),
    "orders":   itertools.count(max(ORDERS)   + 1),
    "shops":    itertools.count(max(SHOPS)    + 1),
}

_STORES: dict[str, dict] = {
    "products": PRODUCTS,
    "orders":   ORDERS,
    "shops":    SHOPS,
}


def _filtered(scope: str, store: dict, user_id: int) -> list:
    items = list(store.values())
    if scope == "all":
        return items
    return [it for it in items if it.get("owner_id") == user_id]


def _record_or_403(scope: str, store: dict, pk: int, user_id: int):
    """Return (record, error_response). One of them is None."""
    if pk not in store:
        return None, Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
    record = store[pk]
    if scope != "all" and record.get("owner_id") != user_id:
        # Per spec: visible-but-forbidden is 403, not 404
        return None, Response(
            {"detail": "Forbidden: this resource does not belong to you."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return record, None


def _make_list_create(element: str):
    """Factory for list/create endpoints — keeps the DRY contract per resource."""

    @api_view(["GET", "POST"])
    @require_permission(element, "read")
    def list_view(request):
        store = _STORES[element]
        if request.method == "GET":
            return Response(_filtered(request.permission_scope, store, request.user.id))

        # For POST, re-check create permission (read alone isn't enough)
        from permissions_app.permissions import check_permission
        if check_permission(request.user, element, "create") == "denied":
            return Response(
                {"detail": "Forbidden: you cannot create this resource."},
                status=status.HTTP_403_FORBIDDEN,
            )
        payload = deepcopy(request.data) if isinstance(request.data, dict) else {}
        new_id = next(_id_counters[element])
        payload["id"] = new_id
        payload["owner_id"] = request.user.id
        store[new_id] = payload
        return Response(payload, status=status.HTTP_201_CREATED)

    list_view.__name__ = f"{element}_list"
    return list_view


def _make_detail(element: str):
    @api_view(["GET", "PATCH", "DELETE"])
    @require_permission(element, "read")
    def detail_view(request, pk: int):
        from permissions_app.permissions import check_permission

        store = _STORES[element]

        if request.method == "GET":
            record, err = _record_or_403(request.permission_scope, store, pk, request.user.id)
            return err or Response(record)

        if request.method == "PATCH":
            scope = check_permission(request.user, element, "update")
            if scope == "denied":
                return Response(
                    {"detail": "Forbidden: you cannot update this resource."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            record, err = _record_or_403(scope, store, pk, request.user.id)
            if err:
                return err
            data = request.data if isinstance(request.data, dict) else {}
            for k, v in data.items():
                if k in ("id", "owner_id"):
                    continue
                record[k] = v
            return Response(record)

        # DELETE
        scope = check_permission(request.user, element, "delete")
        if scope == "denied":
            return Response(
                {"detail": "Forbidden: you cannot delete this resource."},
                status=status.HTTP_403_FORBIDDEN,
            )
        record, err = _record_or_403(scope, store, pk, request.user.id)
        if err:
            return err
        del store[pk]
        return Response(status=status.HTTP_204_NO_CONTENT)

    detail_view.__name__ = f"{element}_detail"
    return detail_view


products_list  = _make_list_create("products")
products_detail = _make_detail("products")
orders_list    = _make_list_create("orders")
orders_detail   = _make_detail("orders")
shops_list     = _make_list_create("shops")
shops_detail    = _make_detail("shops")
