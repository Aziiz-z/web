"""
SQLAlchemy models – User, PredictionHistory, FeatureImportance, ModelInfo.
Matches the ERD (Figure 3.11) and Class Diagram (Figure 3.10) from Project Documentation.
"""
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


# ════════════════════════════════════════════
#  User  (ERD: User entity)
# ════════════════════════════════════════════
class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")  # 'user' | 'admin'
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    # Relationship
    valuations = db.relationship("PredictionHistory", backref="user", lazy="dynamic")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self, include_email=False):
        data = {
            "id": self.id,
            "username": self.username,
            "role": self.role,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_email:
            data["email"] = self.email
        return data

    def __repr__(self):
        return f"<User id={self.id} username={self.username} role={self.role}>"


# ════════════════════════════════════════════
#  PredictionHistory  (ERD: CarValuation entity)
# ════════════════════════════════════════════
class PredictionHistory(db.Model):
    __tablename__ = "prediction_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Foreign key to User (nullable for guest users)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)

    # Input fields
    make = db.Column(db.String(50), nullable=False)
    type = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    origin = db.Column(db.String(30), nullable=False)
    color = db.Column(db.String(30), nullable=False)
    options = db.Column(db.String(30), nullable=False)
    engine_size = db.Column(db.Float, nullable=False)
    fuel_type = db.Column(db.String(20), nullable=False)
    gear_type = db.Column(db.String(20), nullable=False)
    mileage = db.Column(db.Integer, nullable=False)
    region = db.Column(db.String(50), nullable=False)

    # Output fields
    predicted_price = db.Column(db.Float, nullable=False)
    ci90_lower = db.Column(db.Float)
    ci90_upper = db.Column(db.Float)
    segment = db.Column(db.String(20))
    model_name = db.Column(db.String(30))

    # Relationship to FeatureImportance
    feature_importances = db.relationship(
        "FeatureImportance", backref="valuation", lazy="dynamic",
        cascade="all, delete-orphan"
    )

    def to_dict(self, include_shap=False):
        data = {
            "id": self.id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "user_id": self.user_id,
            "input": {
                "Make": self.make,
                "Type": self.type,
                "Year": self.year,
                "Origin": self.origin,
                "Color": self.color,
                "Options": self.options,
                "Engine_Size": self.engine_size,
                "Fuel_Type": self.fuel_type,
                "Gear_Type": self.gear_type,
                "Mileage": self.mileage,
                "Region": self.region,
            },
            "output": {
                "predicted_price": self.predicted_price,
                "ci90_lower": self.ci90_lower,
                "ci90_upper": self.ci90_upper,
                "segment": self.segment,
                "model_name": self.model_name,
            },
        }
        if include_shap:
            data["shap_explanation"] = [fi.to_dict() for fi in self.feature_importances.all()]
        return data

    def __repr__(self):
        return f"<PredictionHistory id={self.id} make={self.make} type={self.type} year={self.year}>"


# ════════════════════════════════════════════
#  FeatureImportance  (ERD: FeatureImportance entity)
# ════════════════════════════════════════════
class FeatureImportance(db.Model):
    __tablename__ = "feature_importance"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    valuation_id = db.Column(
        db.Integer, db.ForeignKey("prediction_history.id"), nullable=False, index=True
    )
    feature_name = db.Column(db.String(50), nullable=False)
    shap_value = db.Column(db.Float, nullable=False)
    contribution_direction = db.Column(db.String(10), nullable=False)  # 'positive' | 'negative'

    def to_dict(self):
        return {
            "feature": self.feature_name,
            "shap_value": self.shap_value,
            "direction": self.contribution_direction,
        }

    def __repr__(self):
        return f"<FeatureImportance {self.feature_name}={self.shap_value}>"


# ════════════════════════════════════════════
#  ModelInfo  (ERD: ModelInfo entity)
# ════════════════════════════════════════════
class ModelInfo(db.Model):
    __tablename__ = "model_info"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    model_name = db.Column(db.String(100), nullable=False)
    version = db.Column(db.String(50), nullable=False)
    trained_on = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    mae = db.Column(db.Float)
    rmse = db.Column(db.Float)
    r2 = db.Column(db.Float)
    mape = db.Column(db.Float)
    notes = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=False, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "model_name": self.model_name,
            "version": self.version,
            "trained_on": self.trained_on.isoformat() if self.trained_on else None,
            "mae": self.mae,
            "rmse": self.rmse,
            "r2": self.r2,
            "mape": self.mape,
            "notes": self.notes,
            "is_active": self.is_active,
        }

    def __repr__(self):
        return f"<ModelInfo id={self.id} name={self.model_name} v={self.version}>"
