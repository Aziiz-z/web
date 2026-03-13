"""
POST /predict – receives car data, returns price prediction.
Supports both guest and authenticated users.
"""
import time
from flask import Blueprint, request, current_app, g
from pydantic import BaseModel, field_validator, ValidationError

from app.config import YEAR_MIN, YEAR_MAX, ENGINE_SIZE_MIN, ENGINE_SIZE_MAX
from app.services.predict_service import predict, load_model
from app.database.models import PredictionHistory, FeatureImportance
from app.utils.response import success_response, error_response
from app.utils.auth import optional_auth
from app import db

predict_bp = Blueprint("predict", __name__)


# ============ Pydantic Validation Schema ============

class CarInput(BaseModel):
    Make: str
    Type: str
    Year: int
    Origin: str
    Color: str
    Options: str
    Engine_Size: float
    Fuel_Type: str
    Gear_Type: str
    Mileage: int
    Region: str

    @field_validator("Year")
    @classmethod
    def validate_year(cls, v):
        if v < YEAR_MIN or v > YEAR_MAX:
            raise ValueError(f"Year must be between {YEAR_MIN} and {YEAR_MAX}")
        return v

    @field_validator("Mileage")
    @classmethod
    def validate_mileage(cls, v):
        if v < 0:
            raise ValueError("Mileage cannot be negative")
        return v

    @field_validator("Engine_Size")
    @classmethod
    def validate_engine(cls, v):
        if v < ENGINE_SIZE_MIN or v > ENGINE_SIZE_MAX:
            raise ValueError(
                f"Engine_Size must be between {ENGINE_SIZE_MIN} and {ENGINE_SIZE_MAX}"
            )
        return v

    @field_validator("Make", "Type", "Origin", "Color", "Options",
                     "Fuel_Type", "Gear_Type", "Region")
    @classmethod
    def not_empty(cls, v):
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()


def _sanitize_pydantic_errors(errors):
    """
    Convert Pydantic validation errors into JSON-safe objects.
    Important for Pydantic v2, where ctx may contain ValueError objects.
    """
    sanitized = []

    for err in errors:
        clean_err = dict(err)

        # Make loc always JSON-safe
        if "loc" in clean_err:
            clean_err["loc"] = [str(x) for x in clean_err["loc"]]

        # Make ctx always JSON-safe
        if "ctx" in clean_err and isinstance(clean_err["ctx"], dict):
            clean_ctx = {}
            for k, v in clean_err["ctx"].items():
                if isinstance(v, Exception):
                    clean_ctx[k] = str(v)
                else:
                    clean_ctx[k] = v
            clean_err["ctx"] = clean_ctx

        sanitized.append(clean_err)

    return sanitized


# ============ Endpoint ============

@predict_bp.route("/predict", methods=["POST"])
@optional_auth
def predict_endpoint():
    start = time.time()

    # ---- 0. Ensure model loaded ----
    try:
        load_model()
    except FileNotFoundError as e:
        current_app.logger.error(f"Model files missing: {e}")
        return error_response(
            "MODEL_NOT_FOUND",
            "ML model files missing. Please place these files in /model/: "
            "car_model.pkl, encoder.pkl, bundle.json (and optionally metrics.json).",
            status_code=500
        )
    except Exception:
        current_app.logger.exception("Failed to load model")
        return error_response(
            "MODEL_LOAD_ERROR",
            "Failed to load ML model. Check server logs for details.",
            status_code=500
        )

    # ---- 1. Parse JSON ----
    body = request.get_json(silent=True)
    if not body:
        current_app.logger.warning("POST /predict – empty or invalid JSON body")
        return error_response(
            "INVALID_JSON",
            "Request body must be valid JSON",
            status_code=400
        )

    # ---- 2. Validate ----
    try:
        car = CarInput(**body)
    except ValidationError as e:
        raw_errors = e.errors()
        errors = _sanitize_pydantic_errors(raw_errors)

        messages = "; ".join(
            f"{err['loc'][-1]}: {err['msg']}" for err in errors
        )

        current_app.logger.warning(f"POST /predict – validation failed: {messages}")

        return error_response(
            "VALIDATION_ERROR",
            messages,
            details=errors,
            status_code=400
        )

    # ---- 3. Predict ----
    try:
        result = predict(car.model_dump())
    except FileNotFoundError as e:
        current_app.logger.error(f"Model files missing: {e}")
        return error_response(
            "MODEL_NOT_FOUND",
            "ML model files missing. Please place these files in /model/: "
            "car_model.pkl, encoder.pkl, bundle.json (and optionally metrics.json).",
            status_code=500
        )
    except Exception as e:
        current_app.logger.exception("Prediction failed")
        return error_response(
            "PREDICTION_ERROR",
            f"Prediction failed: {str(e)}",
            status_code=500
        )

    # ---- 4. Save to History (linked to user if authenticated) ----
    try:
        user = g.current_user  # None for guests
        record = PredictionHistory(
            user_id=user.id if user else None,
            make=car.Make,
            type=car.Type,
            year=car.Year,
            origin=car.Origin,
            color=car.Color,
            options=car.Options,
            engine_size=car.Engine_Size,
            fuel_type=car.Fuel_Type,
            gear_type=car.Gear_Type,
            mileage=car.Mileage,
            region=car.Region,
            predicted_price=result["predicted_price"],
            ci90_lower=result["ci90_lower"],
            ci90_upper=result["ci90_upper"],
            segment=result["segment"],
            model_name=result["model_name"],
        )
        db.session.add(record)
        db.session.flush()  # get the ID before committing

        # ---- 5. Save SHAP to FeatureImportance table ----
        for shap_item in result.get("shap_explanation", []):
            fi = FeatureImportance(
                valuation_id=record.id,
                feature_name=shap_item["feature"],
                shap_value=shap_item["shap_value"],
                contribution_direction=shap_item["direction"],
            )
            db.session.add(fi)

        db.session.commit()
        result["history_id"] = record.id
    except Exception:
        current_app.logger.exception("Failed to save prediction to history")
        db.session.rollback()
        # Still return prediction even if saving fails

    elapsed = round(time.time() - start, 4)
    current_app.logger.info(
        f"POST /predict – {car.Make} {car.Type} {car.Year} → "
        f"{result['predicted_price']} SAR ({elapsed}s)"
        f"{' [user=' + str(g.current_user.username) + ']' if g.current_user else ' [guest]'}"
    )

    return success_response(result)
