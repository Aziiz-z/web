"""
Global error handlers – guarantee JSON responses for every failure.
"""
from flask import current_app
from app.utils.response import error_response


def register_error_handlers(app):

    @app.errorhandler(400)
    def bad_request(e):
        return error_response("BAD_REQUEST", str(e), status_code=400)

    @app.errorhandler(401)
    def unauthorized(e):
        return error_response("UNAUTHORIZED", "Authentication required", status_code=401)

    @app.errorhandler(403)
    def forbidden(e):
        return error_response("FORBIDDEN", "Access denied", status_code=403)

    @app.errorhandler(404)
    def not_found(e):
        return error_response("NOT_FOUND", "Resource not found", status_code=404)

    @app.errorhandler(405)
    def method_not_allowed(e):
        return error_response("METHOD_NOT_ALLOWED", "Method not allowed", status_code=405)

    @app.errorhandler(409)
    def conflict(e):
        return error_response("CONFLICT", "Resource conflict", status_code=409)

    @app.errorhandler(413)
    def request_entity_too_large(e):
        return error_response("FILE_TOO_LARGE", "File exceeds maximum size (50 MB)", status_code=413)

    @app.errorhandler(500)
    def internal_error(e):
        current_app.logger.exception("Internal Server Error")
        return error_response(
            "INTERNAL_ERROR",
            "An unexpected error occurred",
            status_code=500
        )
