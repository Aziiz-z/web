"""
GET    /history       – list prediction history (user's own if authenticated)
GET    /history/<id>  – get a single record with SHAP details
DELETE /history/<id>  – delete a single record (owner or admin only)
"""
from flask import Blueprint, request, current_app, g
from app.database.models import PredictionHistory
from app.utils.response import success_response, error_response
from app.utils.auth import login_required, optional_auth
from app import db

history_bp = Blueprint("history", __name__)


@history_bp.route("/history", methods=["GET"])
@optional_auth
def get_history():
    """
    Query params (all optional):
      - limit : int (default 20, max 100)
      - offset: int (default 0)
      - make  : str (filter by car make)

    If authenticated → returns only the user's own records.
    If guest → returns all records (public history).
    """
    try:
        limit = min(int(request.args.get("limit", 20)), 100)
        offset = int(request.args.get("offset", 0))
    except ValueError:
        return error_response("VALIDATION_ERROR",
                              "limit and offset must be integers",
                              status_code=400)

    query = PredictionHistory.query

    # If user is authenticated, show only their records
    user = g.current_user
    if user and user.role != "admin":
        query = query.filter_by(user_id=user.id)

    # Optional filter by make
    make_filter = request.args.get("make")
    if make_filter:
        query = query.filter(PredictionHistory.make.ilike(f"%{make_filter}%"))

    total = query.count()
    records = (
        query
        .order_by(PredictionHistory.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    current_app.logger.info(
        f"GET /history – returned {len(records)}/{total} records"
        f"{' [user=' + str(user.username) + ']' if user else ' [guest]'}"
    )

    return success_response({
        "total": total,
        "limit": limit,
        "offset": offset,
        "records": [r.to_dict(include_shap=True) for r in records],
    })


@history_bp.route("/history/<int:record_id>", methods=["GET"])
@optional_auth
def get_single_record(record_id):
    """Get a single prediction record with SHAP details."""
    record = PredictionHistory.query.get(record_id)

    if not record:
        return error_response("NOT_FOUND", f"Record with id={record_id} not found", status_code=404)

    # Check ownership
    user = g.current_user
    if user and user.role != "admin" and record.user_id and record.user_id != user.id:
        return error_response("FORBIDDEN", "You can only view your own records", status_code=403)

    return success_response(record.to_dict(include_shap=True))


@history_bp.route("/history/<int:record_id>", methods=["DELETE"])
@login_required
def delete_record(record_id):
    """Delete a single record. Owner or admin only."""
    record = PredictionHistory.query.get(record_id)

    if not record:
        current_app.logger.warning(f"DELETE /history/{record_id} – not found")
        return error_response(
            "NOT_FOUND",
            f"Record with id={record_id} not found",
            status_code=404
        )

    # Check ownership (admin can delete any)
    user = g.current_user
    if user.role != "admin" and record.user_id != user.id:
        return error_response("FORBIDDEN", "You can only delete your own records", status_code=403)

    db.session.delete(record)
    db.session.commit()

    current_app.logger.info(f"DELETE /history/{record_id} – deleted by {user.username}")
    return success_response({"deleted_id": record_id})
