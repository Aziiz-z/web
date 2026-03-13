"""
Car Pricing Backend – Application Factory
Supports: Authentication, Prediction, History, Reports, Admin
"""
from flask import Flask
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
import os

load_dotenv()

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)

    # ---------- Config ----------
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "DATABASE_URL", "sqlite:///history.db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JSON_SORT_KEYS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max upload

    # ---------- Extensions ----------
    CORS(app)
    db.init_app(app)

    # ---------- Logging ----------
    from app.utils.logger import setup_logger
    setup_logger(app)

    # ---------- Error Handlers ----------
    from app.utils.errors import register_error_handlers
    register_error_handlers(app)

    # ---------- Blueprints ----------
    from app.routes.predict import predict_bp
    from app.routes.history import history_bp
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.report import report_bp

    app.register_blueprint(predict_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(report_bp)

    # ---------- Create Tables ----------
    with app.app_context():
        from app.database.models import (  # noqa
            User, PredictionHistory, FeatureImportance, ModelInfo
        )
        db.create_all()

        # Seed default admin user if none exists
        _seed_admin(app)

        # Seed model info from metrics.json if no models registered
        _seed_model_info(app)

    # ---------- Health Check ----------
    @app.route("/", methods=["GET"])
    def health():
        from app.utils.response import success_response
        return success_response({
            "status": "running",
            "service": "car-pricing-api",
            "version": "2.0.0",
            "endpoints": {
                "auth": ["/auth/register", "/auth/login", "/auth/profile"],
                "predict": ["/predict"],
                "history": ["/history", "/history/<id>"],
                "report": ["/report/<id>", "/report/<id>/download"],
                "admin": ["/admin/users", "/admin/stats", "/admin/models",
                          "/admin/upload-dataset", "/admin/predictions"],
            }
        })

    return app


def _seed_admin(app):
    """Create a default admin user if no admin exists."""
    from app.database.models import User

    admin = User.query.filter_by(role="admin").first()
    if not admin:
        admin = User(
            username="admin",
            email="admin@carpricing.com",
            role="admin",
        )
        admin.set_password(os.getenv("ADMIN_PASSWORD", "admin123"))
        db.session.add(admin)
        db.session.commit()
        app.logger.info("Default admin user created (username: admin)")


def _seed_model_info(app):
    """Register current model from metrics.json if no models exist in DB."""
    from app.database.models import ModelInfo
    import json

    if ModelInfo.query.count() > 0:
        return

    metrics_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "model", "metrics.json"
    )
    if not os.path.exists(metrics_path):
        return

    try:
        with open(metrics_path, "r", encoding="utf-8") as f:
            metrics = json.load(f)

        model_info = ModelInfo(
            model_name=metrics.get("model", "LightGBM"),
            version="1.0.0",
            mae=metrics.get("MAE"),
            rmse=metrics.get("RMSE"),
            r2=metrics.get("R2"),
            mape=metrics.get("MAPE"),
            notes=f"Auto-registered from metrics.json. Trained on {metrics.get('rows', 'N/A')} rows.",
            is_active=True,
        )
        db.session.add(model_info)
        db.session.commit()
        app.logger.info(f"Model info seeded: {model_info.model_name} v1.0.0")
    except Exception as e:
        app.logger.warning(f"Could not seed model info: {e}")
