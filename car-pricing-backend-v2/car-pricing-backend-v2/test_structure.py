"""
Static Code Analysis & Structure Verification
Validates that all required components exist and are properly structured.
Does NOT require running the Flask app or installing dependencies.
"""
import os
import re
import ast
import sys
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

results = []
passed = 0
failed = 0


def check(test_name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        results.append(f"  ✅ PASS: {test_name}")
    else:
        failed += 1
        results.append(f"  ❌ FAIL: {test_name} – {detail}")


def file_exists(rel_path):
    return os.path.exists(os.path.join(BASE_DIR, rel_path))


def file_contains(rel_path, pattern):
    path = os.path.join(BASE_DIR, rel_path)
    if not os.path.exists(path):
        return False
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    return bool(re.search(pattern, content))


def parse_python(rel_path):
    """Parse a Python file and return the AST."""
    path = os.path.join(BASE_DIR, rel_path)
    with open(path, "r", encoding="utf-8") as f:
        return ast.parse(f.read())


def get_classes(tree):
    return [node.name for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]


def get_functions(tree):
    return [node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)]


print("=" * 60)
print("  Backend Structure & Requirements Verification")
print("=" * 60)

# ═══════════════════════════════════════
# 1. Project Structure (Image Task 1: Modularize Flask)
# ═══════════════════════════════════════
print("\n📋 1. Project Structure (Modular Flask)")

check("app/__init__.py exists", file_exists("app/__init__.py"))
check("app/config.py exists", file_exists("app/config.py"))
check("app/database/models.py exists", file_exists("app/database/models.py"))
check("app/routes/predict.py exists", file_exists("app/routes/predict.py"))
check("app/routes/history.py exists", file_exists("app/routes/history.py"))
check("app/routes/auth.py exists", file_exists("app/routes/auth.py"))
check("app/routes/admin.py exists", file_exists("app/routes/admin.py"))
check("app/routes/report.py exists", file_exists("app/routes/report.py"))
check("app/services/predict_service.py exists", file_exists("app/services/predict_service.py"))
check("app/utils/errors.py exists", file_exists("app/utils/errors.py"))
check("app/utils/logger.py exists", file_exists("app/utils/logger.py"))
check("app/utils/response.py exists", file_exists("app/utils/response.py"))
check("app/utils/auth.py exists", file_exists("app/utils/auth.py"))
check("run.py exists", file_exists("run.py"))
check("requirements.txt exists", file_exists("requirements.txt"))
check("model/car_model.pkl exists", file_exists("model/car_model.pkl"))
check("model/bundle.json exists", file_exists("model/bundle.json"))
check("test_api.py exists", file_exists("test_api.py"))

# ═══════════════════════════════════════
# 2. API Endpoints (Image Tasks 2: /predict, /history, /delete)
# ═══════════════════════════════════════
print("\n📋 2. API Endpoints")

check("/predict endpoint defined",
      file_contains("app/routes/predict.py", r'@predict_bp\.route\("/predict"'))
check("/history GET endpoint defined",
      file_contains("app/routes/history.py", r'@history_bp\.route\("/history".*GET'))
check("/history/<id> GET endpoint defined",
      file_contains("app/routes/history.py", r'@history_bp\.route\("/history/<int:record_id>".*GET'))
check("/history/<id> DELETE endpoint defined",
      file_contains("app/routes/history.py", r'@history_bp\.route\("/history/<int:record_id>".*DELETE'))

# Auth endpoints
check("/auth/register endpoint defined",
      file_contains("app/routes/auth.py", r'@auth_bp\.route\("/register"'))
check("/auth/login endpoint defined",
      file_contains("app/routes/auth.py", r'@auth_bp\.route\("/login"'))
check("/auth/profile GET endpoint defined",
      file_contains("app/routes/auth.py", r'@auth_bp\.route\("/profile".*GET'))
check("/auth/profile PUT endpoint defined",
      file_contains("app/routes/auth.py", r'@auth_bp\.route\("/profile".*PUT'))

# Admin endpoints
check("/admin/users endpoint defined",
      file_contains("app/routes/admin.py", r'@admin_bp\.route\("/users"'))
check("/admin/users/<id>/toggle endpoint defined",
      file_contains("app/routes/admin.py", r'/toggle'))
check("/admin/stats endpoint defined",
      file_contains("app/routes/admin.py", r'@admin_bp\.route\("/stats"'))
check("/admin/models GET endpoint defined",
      file_contains("app/routes/admin.py", r'@admin_bp\.route\("/models".*GET'))
check("/admin/models POST endpoint defined",
      file_contains("app/routes/admin.py", r'@admin_bp\.route\("/models".*POST'))
check("/admin/models/<id>/activate endpoint defined",
      file_contains("app/routes/admin.py", r'/activate'))
check("/admin/upload-dataset endpoint defined",
      file_contains("app/routes/admin.py", r'upload-dataset'))
check("/admin/predictions endpoint defined",
      file_contains("app/routes/admin.py", r'@admin_bp\.route\("/predictions"'))

# Report endpoints
check("/report/<id> endpoint defined",
      file_contains("app/routes/report.py", r'@report_bp\.route\("/<int:record_id>"'))
check("/report/<id>/download endpoint defined",
      file_contains("app/routes/report.py", r'/download'))

# ═══════════════════════════════════════
# 3. Database Models (ERD Figure 3.11)
# ═══════════════════════════════════════
print("\n📋 3. Database Models (ERD Compliance)")

tree = parse_python("app/database/models.py")
classes = get_classes(tree)

check("User model exists", "User" in classes)
check("PredictionHistory model exists", "PredictionHistory" in classes)
check("FeatureImportance model exists", "FeatureImportance" in classes)
check("ModelInfo model exists", "ModelInfo" in classes)

# User fields
check("User has username field", file_contains("app/database/models.py", r'username\s*=\s*db\.Column'))
check("User has email field", file_contains("app/database/models.py", r'email\s*=\s*db\.Column'))
check("User has password_hash field", file_contains("app/database/models.py", r'password_hash\s*=\s*db\.Column'))
check("User has role field", file_contains("app/database/models.py", r'role\s*=\s*db\.Column'))
check("User has created_at field", file_contains("app/database/models.py", r'created_at\s*=\s*db\.Column'))
check("User has set_password method", file_contains("app/database/models.py", r'def set_password'))
check("User has check_password method", file_contains("app/database/models.py", r'def check_password'))

# PredictionHistory fields
check("PredictionHistory has user_id FK",
      file_contains("app/database/models.py", r'user_id\s*=\s*db\.Column.*ForeignKey'))
check("PredictionHistory has make field",
      file_contains("app/database/models.py", r'make\s*=\s*db\.Column'))
check("PredictionHistory has predicted_price",
      file_contains("app/database/models.py", r'predicted_price\s*=\s*db\.Column'))
check("PredictionHistory has ci90 fields",
      file_contains("app/database/models.py", r'ci90_lower'))

# FeatureImportance fields
check("FeatureImportance has valuation_id FK",
      file_contains("app/database/models.py", r'valuation_id\s*=\s*db\.Column'))
check("FeatureImportance has feature_name",
      file_contains("app/database/models.py", r'feature_name\s*=\s*db\.Column'))
check("FeatureImportance has shap_value",
      file_contains("app/database/models.py", r'shap_value\s*=\s*db\.Column'))
check("FeatureImportance has contribution_direction",
      file_contains("app/database/models.py", r'contribution_direction\s*=\s*db\.Column'))

# ModelInfo fields
check("ModelInfo has model_name", file_contains("app/database/models.py", r'model_name\s*=\s*db\.Column'))
check("ModelInfo has version", file_contains("app/database/models.py", r'version\s*=\s*db\.Column'))
check("ModelInfo has mae", file_contains("app/database/models.py", r'mae\s*=\s*db\.Column'))
check("ModelInfo has rmse", file_contains("app/database/models.py", r'rmse\s*=\s*db\.Column'))
check("ModelInfo has is_active", file_contains("app/database/models.py", r'is_active\s*=\s*db\.Column'))

# ═══════════════════════════════════════
# 4. Authentication (PDF 3.3.1-7, 3.3.2-1, 3.6.1)
# ═══════════════════════════════════════
print("\n📋 4. Authentication System")

check("JWT token generation exists", file_contains("app/utils/auth.py", r'def generate_token'))
check("JWT token decode exists", file_contains("app/utils/auth.py", r'def decode_token'))
check("login_required decorator exists", file_contains("app/utils/auth.py", r'def login_required'))
check("admin_required decorator exists", file_contains("app/utils/auth.py", r'def admin_required'))
check("optional_auth decorator exists", file_contains("app/utils/auth.py", r'def optional_auth'))
check("Password hashing used", file_contains("app/database/models.py", r'generate_password_hash'))
check("PyJWT in requirements", file_contains("requirements.txt", r'PyJWT'))
check("werkzeug in requirements", file_contains("requirements.txt", r'werkzeug'))

# ═══════════════════════════════════════
# 5. Logging (Image Task 3)
# ═══════════════════════════════════════
print("\n📋 5. Logging System")

check("Rotating file handler", file_contains("app/utils/logger.py", r'RotatingFileHandler'))
check("Console handler", file_contains("app/utils/logger.py", r'StreamHandler'))
check("Log format with timestamp", file_contains("app/utils/logger.py", r'asctime'))
check("Predict logs info", file_contains("app/routes/predict.py", r'current_app\.logger\.info'))
check("Predict logs warnings", file_contains("app/routes/predict.py", r'current_app\.logger\.warning'))
check("Auth logs", file_contains("app/routes/auth.py", r'current_app\.logger\.info'))

# ═══════════════════════════════════════
# 6. Error Handling (Image Task 4)
# ═══════════════════════════════════════
print("\n📋 6. Error Handling")

check("400 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(400\)'))
check("401 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(401\)'))
check("403 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(403\)'))
check("404 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(404\)'))
check("405 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(405\)'))
check("500 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(500\)'))
check("413 handler exists", file_contains("app/utils/errors.py", r'errorhandler\(413\)'))
check("Pydantic validation in predict", file_contains("app/routes/predict.py", r'ValidationError'))
check("Pydantic validation in auth", file_contains("app/routes/auth.py", r'ValidationError'))

# ═══════════════════════════════════════
# 7. JSON Consistency (Image Task 5)
# ═══════════════════════════════════════
print("\n📋 7. JSON Consistency")

check("success_response function", file_contains("app/utils/response.py", r'def success_response'))
check("error_response function", file_contains("app/utils/response.py", r'def error_response'))
check("Response has success field", file_contains("app/utils/response.py", r'"success"'))
check("Response has data field", file_contains("app/utils/response.py", r'"data"'))
check("Response has error field", file_contains("app/utils/response.py", r'"error"'))
check("All routes use success_response",
      all(file_contains(f"app/routes/{f}", r'success_response')
          for f in ["predict.py", "history.py", "auth.py", "admin.py", "report.py"]))

# ═══════════════════════════════════════
# 8. SHAP Integration (PDF 3.1.3)
# ═══════════════════════════════════════
print("\n📋 8. SHAP Integration")

check("SHAP imported in service", file_contains("app/services/predict_service.py", r'import shap'))
check("TreeExplainer used", file_contains("app/services/predict_service.py", r'TreeExplainer'))
check("SHAP values computed", file_contains("app/services/predict_service.py", r'shap_values'))
check("SHAP top features returned", file_contains("app/services/predict_service.py", r'shap_top'))
check("SHAP saved to FeatureImportance DB",
      file_contains("app/routes/predict.py", r'FeatureImportance'))

# ═══════════════════════════════════════
# 9. App Factory (PDF 3.9)
# ═══════════════════════════════════════
print("\n📋 9. Application Factory")

check("create_app function", file_contains("app/__init__.py", r'def create_app'))
check("CORS enabled", file_contains("app/__init__.py", r'CORS\(app\)'))
check("All blueprints registered",
      all(file_contains("app/__init__.py", bp)
          for bp in ["predict_bp", "history_bp", "auth_bp", "admin_bp", "report_bp"]))
check("DB tables created", file_contains("app/__init__.py", r'db\.create_all'))
check("Admin seed on startup", file_contains("app/__init__.py", r'_seed_admin'))
check("Model info seed on startup", file_contains("app/__init__.py", r'_seed_model_info'))
check("Health endpoint with version", file_contains("app/__init__.py", r'version'))

# ═══════════════════════════════════════
# 10. PDF Functional Requirements Coverage
# ═══════════════════════════════════════
print("\n📋 10. PDF Requirements Coverage")

# Guest User (3.3.1)
check("3.3.1-1: Guest access (no auth required for predict)",
      file_contains("app/routes/predict.py", r'optional_auth'))
check("3.3.1-2: Vehicle input (Make, Type, Year, etc.)",
      file_contains("app/routes/predict.py", r'class CarInput'))
check("3.3.1-3: Data validation",
      file_contains("app/routes/predict.py", r'validate_year'))
check("3.3.1-4: Price prediction",
      file_contains("app/routes/predict.py", r'predict\(car\.model_dump'))
check("3.3.1-5: Real-time display",
      file_contains("app/routes/predict.py", r'predicted_price'))
check("3.3.1-6: SHAP explanation",
      file_contains("app/routes/predict.py", r'shap_explanation'))
check("3.3.1-7: Registration endpoint",
      file_contains("app/routes/auth.py", r'/register'))

# Registered User (3.3.2)
check("3.3.2-1: Login endpoint",
      file_contains("app/routes/auth.py", r'/login'))
check("3.3.2-2: Auth user can predict",
      file_contains("app/routes/predict.py", r'optional_auth'))
check("3.3.2-3: SHAP with prediction",
      file_contains("app/services/predict_service.py", r'shap_explanation'))
check("3.3.2-4: Auto-save to history with user_id",
      file_contains("app/routes/predict.py", r'user_id=user\.id'))
check("3.3.2-5: View history",
      file_contains("app/routes/history.py", r'filter_by\(user_id=user\.id'))
check("3.3.2-6: Download report",
      file_contains("app/routes/report.py", r'/download'))
check("3.3.2-7: Update profile",
      file_contains("app/routes/auth.py", r'update_profile'))

# Admin (3.3.3)
check("3.3.3-1: Admin login (role-based)",
      file_contains("app/utils/auth.py", r'admin_required'))
check("3.3.3-2: Manage users",
      file_contains("app/routes/admin.py", r'list_users'))
check("3.3.3-2: Toggle user",
      file_contains("app/routes/admin.py", r'toggle_user'))
check("3.3.3-2: Delete user",
      file_contains("app/routes/admin.py", r'delete_user'))
check("3.3.3-3: Upload dataset",
      file_contains("app/routes/admin.py", r'upload_dataset'))
check("3.3.3-4: Model management",
      file_contains("app/routes/admin.py", r'register_model'))
check("3.3.3-5: Activate model version",
      file_contains("app/routes/admin.py", r'activate_model'))
check("3.3.3-6: System stats/monitoring",
      file_contains("app/routes/admin.py", r'system_stats'))
check("3.3.3-7: Admin view all predictions",
      file_contains("app/routes/admin.py", r'list_all_predictions'))

# ═══════════════════════════════════════
# 11. Model files
# ═══════════════════════════════════════
print("\n📋 11. ML Model Files")

check("car_model.pkl exists", file_exists("model/car_model.pkl"))
check("encoder.pkl exists", file_exists("model/encoder.pkl"))
check("bundle.json exists", file_exists("model/bundle.json"))
check("metrics.json exists", file_exists("model/metrics.json"))

with open(os.path.join(BASE_DIR, "model", "metrics.json"), "r") as f:
    metrics = json.load(f)
check("Model is LightGBM", "LightGBM" in metrics.get("model", ""))
check("R2 score recorded", metrics.get("R2") is not None)
check("Model comparison exists", "comparison" in metrics)

# ═══════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════
print("\n" + "=" * 60)
print("  VERIFICATION RESULTS")
print("=" * 60)
for r in results:
    print(r)

print(f"\n  Total: {passed + failed} | Passed: {passed} | Failed: {failed}")
rate = passed / (passed + failed) * 100 if (passed + failed) > 0 else 0
print(f"  Pass Rate: {rate:.1f}%")
print("=" * 60)

sys.exit(0 if failed == 0 else 1)
