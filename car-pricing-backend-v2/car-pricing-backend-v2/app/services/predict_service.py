"""
Predict Service (compatible with: car_model.pkl + encoder.pkl + bundle.json + metrics.json)

- Loads model + encoder + bundle + metrics
- Applies the SAME feature engineering used in training
- Encodes categorical features using OrdinalEncoder
- Converts log(price) prediction back to SAR
- Returns prediction + 90% CI + segment + SHAP explanations
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
import shap
from datetime import datetime
from flask import current_app

_model = None
_encoder = None
_bundle = None
_metrics = None
_explainer = None


def _model_dir():
    # project_root/model
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "model"
    )


def load_model():
    """Load model + encoder + bundle + metrics + SHAP explainer from disk (called once)."""
    global _model, _encoder, _bundle, _metrics, _explainer

    model_path = os.path.join(_model_dir(), "car_model.pkl")
    encoder_path = os.path.join(_model_dir(), "encoder.pkl")
    bundle_path = os.path.join(_model_dir(), "bundle.json")
    metrics_path = os.path.join(_model_dir(), "metrics.json")

    missing = [p for p in [model_path, encoder_path, bundle_path] if not os.path.exists(p)]
    if missing:
        raise FileNotFoundError(f"Missing required file(s): {missing}")

    _model = joblib.load(model_path)
    _encoder = joblib.load(encoder_path)

    with open(bundle_path, "r", encoding="utf-8") as f:
        _bundle = json.load(f)

    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            _metrics = json.load(f)
    else:
        _metrics = {}

    # ----- SHAP Explainer (TreeExplainer for LightGBM) -----
    _explainer = shap.TreeExplainer(_model)

    current_app.logger.info(
        f"Model loaded: {_metrics.get('model', 'unknown')} | "
        f"R2={_metrics.get('R2', 'N/A')} | SHAP explainer ready"
    )


def _segment_key_from_price(price: float) -> str:
    # Must match training bundle labels
    if price < 30000:
        return "<30K"
    elif price < 60000:
        return "30-60K"
    elif price < 100000:
        return "60-100K"
    elif price < 200000:
        return "100-200K"
    else:
        return "200K+"


def predict(payload: dict) -> dict:
    """
    Run prediction on validated payload.
    Returns dict with predicted_price, ci90_lower, ci90_upper, segment, model_name.
    """

    if _model is None or _encoder is None or _bundle is None:
        load_model()

    features = _bundle["features"]
    cat_cols = _bundle["cat_cols"]
    mileage_cap = float(_bundle["mileage_cap"])
    make_freq_map = _bundle.get("make_freq_map", {})

    segment_ci90 = _bundle.get("segment_ci90", {})
    global_ci90 = float(_bundle.get("global_ci90", 5000))

    # ----- Normalize input like training -----
    car = dict(payload)

    for c in cat_cols:
        car[c] = str(car.get(c, "")).strip().title()

    # ----- Feature engineering (same as training) -----
    current_year = datetime.now().year

    car_age = current_year - int(car["Year"])
    car["Car_Age"] = car_age

    car["Mileage"] = min(int(car["Mileage"]), int(mileage_cap))

    car["Mileage_Per_Year"] = float(car["Mileage"]) / max(car_age, 1)

    car["Make_Freq"] = float(make_freq_map.get(car["Make"], 0.0))

    # ----- Build row -----
    row = pd.DataFrame([car])[features]

    # ----- Encode categorical -----
    row_enc = row.copy()
    row_enc[cat_cols] = _encoder.transform(row[cat_cols])

    # ----- Predict (MODEL OUTPUT = log(price)) -----
    log_price = float(_model.predict(row_enc)[0])

    # convert back to SAR
    predicted = float(np.expm1(log_price))
    predicted = max(predicted, 0.0)

    # ----- CI -----
    seg_key = _segment_key_from_price(predicted)
    margin = float(segment_ci90.get(seg_key, global_ci90))

    ci_lower = max(predicted - margin, 0.0)
    ci_upper = predicted + margin

    # ----- SHAP Explanation -----
    shap_top = []
    try:
        shap_values = _explainer.shap_values(row_enc)
        sv = shap_values[0]  # single row

        # Sort by absolute impact, take top 5 features
        shap_top = sorted(
            [
                {
                    "feature": f,
                    "shap_value": round(float(v), 6),
                    "direction": "positive" if v >= 0 else "negative",
                }
                for f, v in zip(features, sv)
            ],
            key=lambda x: abs(x["shap_value"]),
            reverse=True,
        )[:5]
    except Exception:
        current_app.logger.warning("SHAP computation failed, returning prediction without explanation")

    return {
        "predicted_price": round(predicted, 2),
        "ci90_lower": round(ci_lower, 2),
        "ci90_upper": round(ci_upper, 2),
        "segment": seg_key,
        "model_name": _metrics.get("model", _metrics.get("Best_Model", "unknown")),
        "car_age": car_age,
        "shap_explanation": shap_top,
    }