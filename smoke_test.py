"""End-to-end smoke test that exercises every code path. Run after `seed`.

Uses only the standard library so we don't add a test dependency.
"""
import json
import sys
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:8765"


def req(method, path, token=None, body=None):
    url = BASE + path
    data = None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode("utf-8")
    r = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(r) as resp:
            raw = resp.read().decode("utf-8") or "{}"
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8") or "{}"
        try:
            return e.code, json.loads(raw)
        except json.JSONDecodeError:
            return e.code, {"raw": raw}


def expect(label, got_code, want_code, body=None):
    ok = got_code == want_code
    flag = "OK " if ok else "FAIL"
    print(f"  [{flag}] {label}: {got_code} (want {want_code})")
    if not ok and body is not None:
        print(f"          body={body}")
    if not ok:
        global FAILED
        FAILED += 1


def login(email, password):
    code, body = req("POST", "/api/auth/login", body={"email": email, "password": password})
    assert code == 200, f"login failed for {email}: {code} {body}"
    return body["access_token"]


FAILED = 0

# Wait for server
for _ in range(30):
    try:
        urllib.request.urlopen(BASE + "/api/products", timeout=1)
        break
    except urllib.error.HTTPError:
        # 401 means server is up
        break
    except Exception:
        time.sleep(0.5)
else:
    print("Server didn't start in time")
    sys.exit(2)

print("\n=== 1. Auth ===")
code, body = req("GET", "/api/products")
expect("GET /products without token -> 401", code, 401, body)

code, body = req("POST", "/api/auth/login", body={"email": "alice@example.com", "password": "wrong"})
expect("login wrong password -> 401", code, 401, body)

alice = login("alice@example.com", "alice12345")
admin = login("admin@example.com", "admin12345")
manager = login("manager@example.com", "manager12345")
guest = login("guest@example.com", "guest12345")
print("  [OK ] login admin/manager/alice/guest -> tokens issued")

code, body = req("GET", "/api/auth/me", token=alice)
expect("GET /me alice -> 200", code, 200, body)
assert body["email"] == "alice@example.com"

print("\n=== 2. RBAC: own vs all ===")
code, body = req("GET", "/api/products", token=alice)
expect("GET /products alice (own) -> 200", code, 200, body)
own_ids = {p["id"] for p in body}
print(f"          alice sees ids={sorted(own_ids)} (should be only her own)")

code, body = req("GET", "/api/products", token=guest)
expect("GET /products guest (read_all) -> 200", code, 200, body)
print(f"          guest sees ids={sorted(p['id'] for p in body)} (should be ALL)")

code, body = req("GET", "/api/products/4", token=alice)
expect("GET /products/4 alice (not owner) -> 403", code, 403, body)

code, body = req("GET", "/api/products/4", token=guest)
expect("GET /products/4 guest (read_all) -> 200", code, 200, body)

code, body = req("GET", "/api/orders", token=guest)
expect("GET /orders guest (no perm) -> 403", code, 403, body)

print("\n=== 3. CRUD by user ===")
code, body = req("POST", "/api/products", token=alice,
                 body={"name": "Alice Brand New", "price": 9.99})
expect("POST /products alice -> 201", code, 201, body)
new_id = body["id"]

code, body = req("PATCH", f"/api/products/{new_id}", token=alice, body={"price": 11.11})
expect(f"PATCH /products/{new_id} alice (own) -> 200", code, 200, body)

code, body = req("PATCH", f"/api/products/{new_id}", token=guest, body={"price": 0})
expect(f"PATCH /products/{new_id} guest (no update) -> 403", code, 403, body)

code, body = req("DELETE", f"/api/products/{new_id}", token=alice)
expect(f"DELETE /products/{new_id} alice (own) -> 204", code, 204, body)

print("\n=== 4. Admin API ===")
code, body = req("GET", "/api/admin/rules", token=admin)
expect("GET /admin/rules admin -> 200", code, 200, body)
n_rules = len(body)
print(f"          {n_rules} rules in DB")

code, body = req("GET", "/api/admin/rules", token=alice)
expect("GET /admin/rules alice -> 403", code, 403, body)

code, body = req("GET", "/api/admin/roles", token=admin)
expect("GET /admin/roles admin -> 200", code, 200, body)

# Create a new role as admin
code, body = req("POST", "/api/admin/roles", token=admin,
                 body={"name": "auditor", "description": "Read-only auditor"})
expect("POST /admin/roles admin -> 201", code, 201, body)
new_role_id = body["id"]

code, body = req("DELETE", f"/api/admin/roles/{new_role_id}", token=admin)
expect(f"DELETE /admin/roles/{new_role_id} -> 204", code, 204, body)

print("\n=== 5. Logout & token revocation ===")
code, body = req("POST", "/api/auth/logout", token=alice)
expect("POST /logout alice -> 200", code, 200, body)

code, body = req("GET", "/api/auth/me", token=alice)
expect("GET /me with revoked token -> 401", code, 401, body)

print("\n=== 6. Soft delete ===")
bob = login("bob@example.com", "bob12345")
code, body = req("DELETE", "/api/auth/me/delete", token=bob)
expect("DELETE /me/delete bob -> 200", code, 200, body)

code, body = req("POST", "/api/auth/login", body={"email": "bob@example.com", "password": "bob12345"})
expect("login soft-deleted bob -> 401", code, 401, body)

print("\n=== 7. Profile update ===")
alice2 = login("alice@example.com", "alice12345")
code, body = req("PATCH", "/api/auth/me", token=alice2,
                 body={"first_name": "Алиса-Patched"})
expect("PATCH /me first_name -> 200", code, 200, body)
assert body["first_name"] == "Алиса-Patched", body

print("\n=== 8. Registration ===")
code, body = req("POST", "/api/auth/register", body={
    "first_name": "New", "last_name": "User",
    "email": "newuser@example.com",
    "password": "verysecret", "password_repeat": "verysecret",
})
expect("POST /register -> 201", code, 201, body)

code, body = req("POST", "/api/auth/register", body={
    "first_name": "X", "last_name": "Y",
    "email": "newuser@example.com",
    "password": "abc123", "password_repeat": "abc123",
})
expect("POST /register duplicate -> 400", code, 400, body)

code, body = req("POST", "/api/auth/register", body={
    "first_name": "X", "last_name": "Y",
    "email": "another@example.com",
    "password": "abc123", "password_repeat": "DIFFERENT",
})
expect("POST /register mismatched passwords -> 400", code, 400, body)

print()
if FAILED:
    print(f"FAILED: {FAILED} check(s) failed")
    sys.exit(1)
print("ALL CHECKS PASSED")
