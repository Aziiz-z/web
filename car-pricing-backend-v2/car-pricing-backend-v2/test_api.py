"""
Comprehensive API Test Script
Tests all endpoints against the requirements from Project Documentation PDF.
Run: python test_api.py
"""
import os
import sys
import json

# Set up path
sys.path.insert(0, os.path.dirname(__file__))

# Suppress unnecessary warnings
import warnings
warnings.filterwarnings("ignore")

from app import create_app, db


def test_all():
    """Run all API tests and print results."""
    app = create_app()
    client = app.test_client()

    results = []
    passed = 0
    failed = 0

    def check(test_name, condition, detail=""):
        nonlocal passed, failed
        if condition:
            passed += 1
            results.append(f"  ✅ PASS: {test_name}")
        else:
            failed += 1
            results.append(f"  ❌ FAIL: {test_name} – {detail}")

    print("=" * 60)
    print("  Automated Used Car Pricing Platform – API Tests")
    print("=" * 60)

    # ═══════════════════════════════════════
    # 1. Health Check
    # ═══════════════════════════════════════
    print("\n📋 1. Health Check")
    r = client.get("/")
    data = r.get_json()
    check("GET / returns 200", r.status_code == 200)
    check("Health response has endpoints", "endpoints" in data.get("data", {}))
    check("Version is 2.0.0", data.get("data", {}).get("version") == "2.0.0")

    # ═══════════════════════════════════════
    # 2. Authentication (PDF 3.3.1-7, 3.3.2-1)
    # ═══════════════════════════════════════
    print("\n📋 2. Authentication")

    # Register
    r = client.post("/auth/register", json={
        "username": "testuser",
        "email": "test@example.com",
        "password": "password123"
    })
    data = r.get_json()
    check("POST /auth/register returns 201", r.status_code == 201)
    check("Register returns token", "token" in data.get("data", {}))
    check("Register returns user info", "user" in data.get("data", {}))

    user_token = data.get("data", {}).get("token", "")

    # Duplicate register
    r = client.post("/auth/register", json={
        "username": "testuser",
        "email": "test2@example.com",
        "password": "password123"
    })
    check("Duplicate username returns 409", r.status_code == 409)

    # Invalid register (short password)
    r = client.post("/auth/register", json={
        "username": "user2",
        "email": "user2@example.com",
        "password": "12"
    })
    check("Short password returns 400", r.status_code == 400)

    # Login
    r = client.post("/auth/login", json={
        "username": "testuser",
        "password": "password123"
    })
    data = r.get_json()
    check("POST /auth/login returns 200", r.status_code == 200)
    check("Login returns token", "token" in data.get("data", {}))
    login_token = data.get("data", {}).get("token", "")

    # Wrong password
    r = client.post("/auth/login", json={
        "username": "testuser",
        "password": "wrongpassword"
    })
    check("Wrong password returns 401", r.status_code == 401)

    # Profile (requires auth)
    r = client.get("/auth/profile", headers={"Authorization": f"Bearer {login_token}"})
    data = r.get_json()
    check("GET /auth/profile returns 200", r.status_code == 200)
    check("Profile has username", data.get("data", {}).get("user", {}).get("username") == "testuser")
    check("Profile has total_valuations", "total_valuations" in data.get("data", {}))

    # Profile without auth
    r = client.get("/auth/profile")
    check("Profile without token returns 401", r.status_code == 401)

    # Update profile
    r = client.put("/auth/profile",
                   headers={"Authorization": f"Bearer {login_token}"},
                   json={"username": "testuser_updated"})
    data = r.get_json()
    check("PUT /auth/profile returns 200", r.status_code == 200)

    # Login with admin
    r = client.post("/auth/login", json={
        "username": "admin",
        "password": "admin123"
    })
    data = r.get_json()
    check("Admin login returns 200", r.status_code == 200)
    admin_token = data.get("data", {}).get("token", "")
    check("Admin token obtained", len(admin_token) > 0)

    # ═══════════════════════════════════════
    # 3. Prediction – Guest (PDF 3.3.1-2 to 3.3.1-6)
    # ═══════════════════════════════════════
    print("\n📋 3. Prediction (Guest)")

    car_data = {
        "Make": "Toyota",
        "Type": "Camry",
        "Year": 2019,
        "Origin": "Saudi",
        "Color": "White",
        "Options": "Full",
        "Engine_Size": 2.5,
        "Fuel_Type": "Gas",
        "Gear_Type": "Automatic",
        "Mileage": 50000,
        "Region": "Riyadh"
    }

    r = client.post("/predict", json=car_data)
    data = r.get_json()
    check("POST /predict (guest) returns 200", r.status_code == 200)
    check("Prediction has predicted_price", "predicted_price" in data.get("data", {}))
    check("Prediction has ci90_lower", "ci90_lower" in data.get("data", {}))
    check("Prediction has ci90_upper", "ci90_upper" in data.get("data", {}))
    check("Prediction has segment", "segment" in data.get("data", {}))
    check("Prediction has shap_explanation", "shap_explanation" in data.get("data", {}))
    check("SHAP has entries", len(data.get("data", {}).get("shap_explanation", [])) > 0)
    check("Prediction has history_id", "history_id" in data.get("data", {}))

    guest_history_id = data.get("data", {}).get("history_id")

    # Validation errors
    bad_car = car_data.copy()
    bad_car["Year"] = 1900
    r = client.post("/predict", json=bad_car)
    check("Invalid year returns 400", r.status_code == 400)

    bad_car2 = car_data.copy()
    bad_car2["Mileage"] = -100
    r = client.post("/predict", json=bad_car2)
    check("Negative mileage returns 400", r.status_code == 400)

    # Empty body
    r = client.post("/predict", data="not json", content_type="text/plain")
    check("Invalid JSON body returns 400", r.status_code == 400)

    # ═══════════════════════════════════════
    # 4. Prediction – Authenticated User (PDF 3.3.2-2 to 3.3.2-4)
    # ═══════════════════════════════════════
    print("\n📋 4. Prediction (Authenticated)")

    r = client.post("/predict",
                    headers={"Authorization": f"Bearer {login_token}"},
                    json=car_data)
    data = r.get_json()
    check("POST /predict (auth) returns 200", r.status_code == 200)
    check("Auth prediction saved with history_id", "history_id" in data.get("data", {}))
    auth_history_id = data.get("data", {}).get("history_id")

    # ═══════════════════════════════════════
    # 5. History (PDF 3.3.2-5)
    # ═══════════════════════════════════════
    print("\n📋 5. History")

    # Auth user sees only their records
    r = client.get("/history", headers={"Authorization": f"Bearer {login_token}"})
    data = r.get_json()
    check("GET /history (auth) returns 200", r.status_code == 200)
    check("History has records", len(data.get("data", {}).get("records", [])) > 0)
    check("History includes SHAP", "shap_explanation" in data.get("data", {}).get("records", [{}])[0])

    # Guest sees all records
    r = client.get("/history")
    data = r.get_json()
    check("GET /history (guest) returns 200", r.status_code == 200)
    guest_total = data.get("data", {}).get("total", 0)
    check("Guest history has records", guest_total > 0)

    # Filter by make
    r = client.get("/history?make=Toyota")
    data = r.get_json()
    check("GET /history?make=Toyota works", r.status_code == 200)

    # Pagination
    r = client.get("/history?limit=1&offset=0")
    data = r.get_json()
    check("Pagination works", len(data.get("data", {}).get("records", [])) <= 1)

    # Single record
    if auth_history_id:
        r = client.get(f"/history/{auth_history_id}",
                       headers={"Authorization": f"Bearer {login_token}"})
        data = r.get_json()
        check("GET /history/<id> returns 200", r.status_code == 200)
        check("Single record has SHAP", "shap_explanation" in data.get("data", {}))

    # ═══════════════════════════════════════
    # 6. Report (PDF 3.3.2-6)
    # ═══════════════════════════════════════
    print("\n📋 6. Report")

    if auth_history_id:
        r = client.get(f"/report/{auth_history_id}",
                       headers={"Authorization": f"Bearer {login_token}"})
        data = r.get_json()
        check("GET /report/<id> returns 200", r.status_code == 200)
        check("Report has summary", "summary" in data.get("data", {}))

        r = client.get(f"/report/{auth_history_id}/download",
                       headers={"Authorization": f"Bearer {login_token}"})
        check("GET /report/<id>/download returns CSV", r.status_code == 200)
        check("CSV content-type", "text/csv" in r.content_type)

    # ═══════════════════════════════════════
    # 7. Admin (PDF 3.3.3)
    # ═══════════════════════════════════════
    print("\n📋 7. Admin")

    # Non-admin cannot access
    r = client.get("/admin/users", headers={"Authorization": f"Bearer {login_token}"})
    check("Non-admin /admin/users returns 403", r.status_code == 403)

    # Admin list users
    r = client.get("/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    data = r.get_json()
    check("Admin GET /admin/users returns 200", r.status_code == 200)
    check("Admin sees users list", len(data.get("data", {}).get("users", [])) > 0)

    # Admin stats
    r = client.get("/admin/stats", headers={"Authorization": f"Bearer {admin_token}"})
    data = r.get_json()
    check("Admin GET /admin/stats returns 200", r.status_code == 200)
    check("Stats has users section", "users" in data.get("data", {}))
    check("Stats has predictions section", "predictions" in data.get("data", {}))
    check("Stats has model_metrics", "model_metrics" in data.get("data", {}))
    check("Stats has top_makes", "top_makes" in data.get("data", {}))

    # Admin models
    r = client.get("/admin/models", headers={"Authorization": f"Bearer {admin_token}"})
    data = r.get_json()
    check("Admin GET /admin/models returns 200", r.status_code == 200)
    check("Models list has entries", len(data.get("data", {}).get("models", [])) > 0)

    # Register new model
    r = client.post("/admin/models",
                    headers={"Authorization": f"Bearer {admin_token}"},
                    json={
                        "model_name": "LightGBM v2",
                        "version": "2.0.0",
                        "mae": 11000,
                        "rmse": 22000,
                        "r2": 0.88,
                        "notes": "Improved model"
                    })
    data = r.get_json()
    check("Admin POST /admin/models returns 201", r.status_code == 201)
    new_model_id = data.get("data", {}).get("model", {}).get("id")

    # Activate model
    if new_model_id:
        r = client.put(f"/admin/models/{new_model_id}/activate",
                       headers={"Authorization": f"Bearer {admin_token}"})
        data = r.get_json()
        check("Admin activate model returns 200", r.status_code == 200)

    # Admin all predictions
    r = client.get("/admin/predictions", headers={"Authorization": f"Bearer {admin_token}"})
    data = r.get_json()
    check("Admin GET /admin/predictions returns 200", r.status_code == 200)
    check("Admin sees all predictions", data.get("data", {}).get("total", 0) >= 2)

    # Toggle user
    # First find testuser's ID
    r = client.get("/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    users = r.get_json().get("data", {}).get("users", [])
    testuser = next((u for u in users if u.get("username") == "testuser_updated"), None)
    if testuser:
        r = client.put(f"/admin/users/{testuser['id']}/toggle",
                       headers={"Authorization": f"Bearer {admin_token}"})
        data = r.get_json()
        check("Admin toggle user returns 200", r.status_code == 200)
        check("User is now disabled", data.get("data", {}).get("user", {}).get("is_active") == False)

        # Re-enable
        r = client.put(f"/admin/users/{testuser['id']}/toggle",
                       headers={"Authorization": f"Bearer {admin_token}"})
        check("Admin re-enable user returns 200", r.status_code == 200)

    # ═══════════════════════════════════════
    # 8. Delete (with auth)
    # ═══════════════════════════════════════
    print("\n📋 8. Delete Record")

    if auth_history_id:
        r = client.delete(f"/history/{auth_history_id}",
                          headers={"Authorization": f"Bearer {login_token}"})
        check("DELETE /history/<id> returns 200", r.status_code == 200)

    # Delete without auth
    r = client.delete("/history/999")
    check("DELETE without auth returns 401", r.status_code == 401)

    # ═══════════════════════════════════════
    # 9. JSON Consistency
    # ═══════════════════════════════════════
    print("\n📋 9. JSON Consistency")

    r = client.get("/")
    data = r.get_json()
    check("Success response has 'success' field", "success" in data)
    check("Success response has 'data' field", "data" in data)
    check("Success response has 'error' field", "error" in data)

    r = client.get("/nonexistent")
    data = r.get_json()
    check("Error response has 'success' field", "success" in data)
    check("Error response success=False", data.get("success") == False)
    check("Error response has error code", "code" in data.get("error", {}))

    # ═══════════════════════════════════════
    # SUMMARY
    # ═══════════════════════════════════════
    print("\n" + "=" * 60)
    print("  TEST RESULTS")
    print("=" * 60)
    for r in results:
        print(r)

    print(f"\n  Total: {passed + failed} | Passed: {passed} | Failed: {failed}")
    print(f"  Pass Rate: {passed / (passed + failed) * 100:.1f}%")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = test_all()
    sys.exit(0 if success else 1)
