"""
Report routes:
  GET /report/<id>       – get a detailed valuation report as JSON
  GET /report/<id>/download – download report as CSV
"""
import csv
import io
from flask import Blueprint, request, current_app, g, make_response

from app.database.models import PredictionHistory, FeatureImportance
from app.utils.response import success_response, error_response
from app.utils.auth import optional_auth

report_bp = Blueprint("report", __name__, url_prefix="/report")


@report_bp.route("/<int:record_id>", methods=["GET"])
@optional_auth
def get_report(record_id):
    """Get a detailed valuation report including SHAP explanations."""
    record = PredictionHistory.query.get(record_id)
    if not record:
        return error_response("NOT_FOUND", f"Record with id={record_id} not found", status_code=404)

    # If user is logged in, verify ownership (unless admin)
    user = g.current_user
    if user and user.role != "admin" and record.user_id and record.user_id != user.id:
        return error_response("FORBIDDEN", "You can only view your own reports", status_code=403)

    report_data = record.to_dict(include_shap=True)

    # Add formatted summary
    report_data["summary"] = {
        "car_description": f"{record.make} {record.type} {record.year}",
        "predicted_price_sar": f"{record.predicted_price:,.2f} SAR",
        "confidence_interval": f"{record.ci90_lower:,.2f} - {record.ci90_upper:,.2f} SAR",
        "price_segment": record.segment,
        "model_used": record.model_name,
    }

    current_app.logger.info(f"GET /report/{record_id} – report generated")

    return success_response(report_data)


@report_bp.route("/<int:record_id>/download", methods=["GET"])
@optional_auth
def download_report(record_id):
    """Download a valuation report as CSV file."""
    record = PredictionHistory.query.get(record_id)
    if not record:
        return error_response("NOT_FOUND", f"Record with id={record_id} not found", status_code=404)

    # If user is logged in, verify ownership (unless admin)
    user = g.current_user
    if user and user.role != "admin" and record.user_id and record.user_id != user.id:
        return error_response("FORBIDDEN", "You can only download your own reports", status_code=403)

    # Build CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Header section
    writer.writerow(["=== Automated Used Car Pricing Report ==="])
    writer.writerow([])
    writer.writerow(["Report ID", record.id])
    writer.writerow(["Date", record.created_at.strftime("%Y-%m-%d %H:%M:%S") if record.created_at else "N/A"])
    writer.writerow([])

    # Car Details
    writer.writerow(["=== Car Details ==="])
    writer.writerow(["Make", record.make])
    writer.writerow(["Type/Model", record.type])
    writer.writerow(["Year", record.year])
    writer.writerow(["Origin", record.origin])
    writer.writerow(["Color", record.color])
    writer.writerow(["Options", record.options])
    writer.writerow(["Engine Size", record.engine_size])
    writer.writerow(["Fuel Type", record.fuel_type])
    writer.writerow(["Gear Type", record.gear_type])
    writer.writerow(["Mileage (km)", record.mileage])
    writer.writerow(["Region", record.region])
    writer.writerow([])

    # Prediction Results
    writer.writerow(["=== Prediction Results ==="])
    writer.writerow(["Predicted Price (SAR)", f"{record.predicted_price:,.2f}"])
    writer.writerow(["90% CI Lower", f"{record.ci90_lower:,.2f}"])
    writer.writerow(["90% CI Upper", f"{record.ci90_upper:,.2f}"])
    writer.writerow(["Price Segment", record.segment])
    writer.writerow(["Model Used", record.model_name])
    writer.writerow([])

    # SHAP Explanations
    shap_records = record.feature_importances.all()
    if shap_records:
        writer.writerow(["=== Feature Impact (SHAP) ==="])
        writer.writerow(["Feature", "SHAP Value", "Direction"])
        for fi in shap_records:
            writer.writerow([fi.feature_name, f"{fi.shap_value:.6f}", fi.contribution_direction])

    # Create response
    response = make_response(output.getvalue())
    response.headers["Content-Disposition"] = f"attachment; filename=valuation_report_{record_id}.csv"
    response.headers["Content-Type"] = "text/csv; charset=utf-8"

    current_app.logger.info(f"GET /report/{record_id}/download – CSV downloaded")

    return response
