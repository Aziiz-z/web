"""
Admin routes (all require admin role):
  GET    /admin/users              – list all users
  PUT    /admin/users/<id>/toggle  – enable/disable user account
  DELETE /admin/users/<id>         – delete user account
  GET    /admin/stats              – system activity & model performance
  GET    /admin/models             – list trained models
  POST   /admin/models             – register a new model version
  PUT    /admin/models/<id>/activate – activate a model version
  POST   /admin/upload-dataset     – upload new training data
"""
import os
import json
from datetime import datetime, timedelta
from flask import Blueprint, request, current_app, g

from app import db
from app.database.models import User, PredictionHistory, ModelInfo, FeatureImportance
from app.utils.response import success_response, error_response
from app.utils.auth import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


# ════════════════════════════════════════════
#  User Management
# ════════════════════════════════════════════

@admin_bp.route("/users", methods=["GET"])
@admin_required
def list_users():
    """List all users with pagination."""
    try:
        limit = min(int(request.args.get("limit", 20)), 100)
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return error_response("VALIDATION_ERROR", "limit and offset must be integers", status_code=400)

    role_filter = request.args.get("role")
    query = User.query

    if role_filter:
        query = query.filter_by(role=role_filter)

    total = query.count()
    users = query.order_by(User.created_at.desc()).offset(offset).limit(limit).all()

    current_app.logger.info(f"GET /admin/users – {len(users)}/{total} users")

    return success_response({
        "total": total,
        "limit": limit,
        "offset": offset,
        "users": [u.to_dict(include_email=True) for u in users],
    })


@admin_bp.route("/users/<int:user_id>/toggle", methods=["PUT"])
@admin_required
def toggle_user(user_id):
    """Enable or disable a user account."""
    user = User.query.get(user_id)
    if not user:
        return error_response("NOT_FOUND", f"User with id={user_id} not found", status_code=404)

    if user.id == g.current_user.id:
        return error_response("FORBIDDEN", "Cannot disable your own account", status_code=403)

    user.is_active = not user.is_active
    db.session.commit()

    status = "enabled" if user.is_active else "disabled"
    current_app.logger.info(f"PUT /admin/users/{user_id}/toggle – {user.username} {status}")

    return success_response({
        "message": f"User {user.username} has been {status}",
        "user": user.to_dict(include_email=True),
    })


@admin_bp.route("/users/<int:user_id>", methods=["DELETE"])
@admin_required
def delete_user(user_id):
    """Delete a user account."""
    user = User.query.get(user_id)
    if not user:
        return error_response("NOT_FOUND", f"User with id={user_id} not found", status_code=404)

    if user.id == g.current_user.id:
        return error_response("FORBIDDEN", "Cannot delete your own account", status_code=403)

    username = user.username
    db.session.delete(user)
    db.session.commit()

    current_app.logger.info(f"DELETE /admin/users/{user_id} – deleted {username}")

    return success_response({"message": f"User {username} deleted", "deleted_id": user_id})


# ════════════════════════════════════════════
#  System Stats & Monitoring
# ════════════════════════════════════════════

@admin_bp.route("/stats", methods=["GET"])
@admin_required
def system_stats():
    """System activity, prediction usage, and model performance metrics."""
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active=True).count()
    total_predictions = PredictionHistory.query.count()

    # Predictions in last 24h / 7d / 30d
    now = datetime.utcnow()
    preds_24h = PredictionHistory.query.filter(
        PredictionHistory.created_at >= now - timedelta(hours=24)
    ).count()
    preds_7d = PredictionHistory.query.filter(
        PredictionHistory.created_at >= now - timedelta(days=7)
    ).count()
    preds_30d = PredictionHistory.query.filter(
        PredictionHistory.created_at >= now - timedelta(days=30)
    ).count()

    # Average predicted price
    from sqlalchemy import func
    avg_price = db.session.query(func.avg(PredictionHistory.predicted_price)).scalar()

    # Top makes
    top_makes = (
        db.session.query(PredictionHistory.make, func.count(PredictionHistory.id))
        .group_by(PredictionHistory.make)
        .order_by(func.count(PredictionHistory.id).desc())
        .limit(10)
        .all()
    )

    # Active model
    active_model = ModelInfo.query.filter_by(is_active=True).first()

    # Load metrics.json for model performance
    metrics_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "model", "metrics.json"
    )
    model_metrics = {}
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            model_metrics = json.load(f)

    current_app.logger.info("GET /admin/stats – system stats retrieved")

    return success_response({
        "users": {
            "total": total_users,
            "active": active_users,
        },
        "predictions": {
            "total": total_predictions,
            "last_24h": preds_24h,
            "last_7d": preds_7d,
            "last_30d": preds_30d,
            "average_price": round(avg_price, 2) if avg_price else 0,
        },
        "top_makes": [{"make": m, "count": c} for m, c in top_makes],
        "active_model": active_model.to_dict() if active_model else None,
        "model_metrics": {
            "model": model_metrics.get("model"),
            "R2": model_metrics.get("R2"),
            "MAE": model_metrics.get("MAE"),
            "RMSE": model_metrics.get("RMSE"),
            "MAPE": model_metrics.get("MAPE"),
            "rows": model_metrics.get("rows"),
            "comparison": model_metrics.get("comparison"),
        },
    })


# ════════════════════════════════════════════
#  Model Management
# ════════════════════════════════════════════

@admin_bp.route("/models", methods=["GET"])
@admin_required
def list_models():
    """List all registered model versions."""
    models = ModelInfo.query.order_by(ModelInfo.trained_on.desc()).all()

    current_app.logger.info(f"GET /admin/models – {len(models)} models")

    return success_response({
        "total": len(models),
        "models": [m.to_dict() for m in models],
    })


@admin_bp.route("/models", methods=["POST"])
@admin_required
def register_model():
    """Register a new model version (from metrics.json or manual input)."""
    body = request.get_json(silent=True)
    if not body:
        return error_response("INVALID_JSON", "Request body must be valid JSON", status_code=400)

    model_name = body.get("model_name")
    version = body.get("version")
    if not model_name or not version:
        return error_response("VALIDATION_ERROR", "model_name and version are required", status_code=400)

    model_info = ModelInfo(
        model_name=model_name,
        version=version,
        mae=body.get("mae"),
        rmse=body.get("rmse"),
        r2=body.get("r2"),
        mape=body.get("mape"),
        notes=body.get("notes"),
        is_active=False,
    )

    db.session.add(model_info)
    db.session.commit()

    current_app.logger.info(f"POST /admin/models – registered {model_name} v{version}")

    return success_response({
        "message": "Model registered successfully",
        "model": model_info.to_dict(),
    }, status_code=201)


@admin_bp.route("/models/<int:model_id>/activate", methods=["PUT"])
@admin_required
def activate_model(model_id):
    """Activate a model version (deactivates all others)."""
    model = ModelInfo.query.get(model_id)
    if not model:
        return error_response("NOT_FOUND", f"Model with id={model_id} not found", status_code=404)

    # Deactivate all models
    ModelInfo.query.update({"is_active": False})
    model.is_active = True
    db.session.commit()

    current_app.logger.info(f"PUT /admin/models/{model_id}/activate – activated {model.model_name}")

    return success_response({
        "message": f"Model {model.model_name} v{model.version} is now active",
        "model": model.to_dict(),
    })


# ════════════════════════════════════════════
#  Dataset Upload
# ════════════════════════════════════════════

@admin_bp.route("/upload-dataset", methods=["POST"])
@admin_required
def upload_dataset():
    """Upload a new CSV training dataset."""
    if "file" not in request.files:
        return error_response("VALIDATION_ERROR", "No file part in request", status_code=400)

    file = request.files["file"]
    if file.filename == "":
        return error_response("VALIDATION_ERROR", "No file selected", status_code=400)

    if not file.filename.endswith(".csv"):
        return error_response("VALIDATION_ERROR", "Only CSV files are accepted", status_code=400)

    # Save to data/ directory
    data_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "data"
    )
    os.makedirs(data_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"upload_{timestamp}_{file.filename}"
    filepath = os.path.join(data_dir, filename)

    file.save(filepath)

    # Get file size
    file_size = os.path.getsize(filepath)

    current_app.logger.info(f"POST /admin/upload-dataset – saved {filename} ({file_size} bytes)")

    return success_response({
        "message": "Dataset uploaded successfully",
        "filename": filename,
        "size_bytes": file_size,
        "path": filepath,
    }, status_code=201)


# ════════════════════════════════════════════
#  Issue Tracking (Simple)
# ════════════════════════════════════════════

@admin_bp.route("/predictions", methods=["GET"])
@admin_required
def list_all_predictions():
    """List all predictions across all users for admin monitoring."""
    try:
        limit = min(int(request.args.get("limit", 50)), 200)
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return error_response("VALIDATION_ERROR", "limit and offset must be integers", status_code=400)

    query = PredictionHistory.query

    # Filters
    make_filter = request.args.get("make")
    if make_filter:
        query = query.filter(PredictionHistory.make.ilike(f"%{make_filter}%"))

    user_filter = request.args.get("user_id")
    if user_filter:
        query = query.filter_by(user_id=int(user_filter))

    total = query.count()
    records = (
        query
        .order_by(PredictionHistory.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    current_app.logger.info(f"GET /admin/predictions – {len(records)}/{total} records")

    return success_response({
        "total": total,
        "limit": limit,
        "offset": offset,
        "records": [r.to_dict(include_shap=True) for r in records],
    })
