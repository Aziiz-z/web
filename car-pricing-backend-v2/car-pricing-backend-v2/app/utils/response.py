from flask import jsonify


def _make_json_safe(obj):
    """
    Recursively convert Python objects into JSON-safe values.
    Useful for Pydantic/Exception objects inside validation details.
    """
    if isinstance(obj, dict):
        return {str(k): _make_json_safe(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_make_json_safe(v) for v in obj]
    elif isinstance(obj, tuple):
        return [_make_json_safe(v) for v in obj]
    elif isinstance(obj, Exception):
        return str(obj)
    else:
        return obj


def success_response(data=None, status_code=200):
    return jsonify({
        "success": True,
        "data": _make_json_safe(data),
        "error": None
    }), status_code


def error_response(code: str, message: str, details=None, status_code=400):
    return jsonify({
        "success": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "details": _make_json_safe(details)
        }
    }), status_code