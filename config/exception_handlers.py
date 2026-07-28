from collections.abc import Mapping

from rest_framework.exceptions import ErrorDetail, ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


STATUS_CODE_TO_ERROR_CODE = {
    401: "NOT_AUTHENTICATED",
    403: "FORBIDDEN",
    405: "METHOD_NOT_ALLOWED",
    429: "THROTTLED",
}


def _to_native(value):
    if isinstance(value, ErrorDetail):
        return {"message": str(value), "code": value.code}
    if isinstance(value, Mapping):
        return {key: _to_native(val) for key, val in value.items()}
    if isinstance(value, list):
        return [_to_native(item) for item in value]
    return value


def _message_from_data(data):
    if isinstance(data, Mapping):
        if "detail" in data:
            return str(data["detail"])
        if data:
            first_value = next(iter(data.values()))
            return str(first_value)
        return "Request failed."
    if isinstance(data, list):
        return "; ".join(str(item) for item in data) if data else "Request failed."
    if data is None:
        return "Request failed."
    return str(data)


def _field_label(field_name):
    if field_name.lower() == "url":
        return "URL"
    return field_name.replace("_", " ").title()


def _field_limit(field, constraint):
    if field is None:
        return None

    if constraint == "max_length":
        return getattr(field, "max_length", None)
    if constraint == "min_length":
        return getattr(field, "min_length", None)
    if constraint == "max_value":
        return getattr(field, "max_value", None)
    if constraint == "min_value":
        return getattr(field, "min_value", None)

    return None


def _serializer_fields(context):
    view = context.get("view")
    if view is None or not hasattr(view, "get_serializer"):
        return {}

    try:
        serializer = view.get_serializer()
    except Exception:
        return {}

    return getattr(serializer, "fields", {}) or {}


def _first_error_item(data):
    if isinstance(data, Mapping):
        for field_name, errors in data.items():
            if isinstance(errors, list) and errors:
                return field_name, errors[0]
            return field_name, errors

    if isinstance(data, list) and data:
        return "non_field_errors", data[0]

    return "non_field_errors", data


def _validation_envelope(original_data, context):
    field_name, error_item = _first_error_item(original_data)

    if isinstance(error_item, Mapping):
        constraint = str(error_item.get("code", "invalid"))
        message = str(error_item.get("message", "Invalid input."))
    else:
        constraint = getattr(error_item, "code", "invalid")
        message = str(error_item)

    serializer_fields = _serializer_fields(context)
    field = serializer_fields.get(field_name)

    details = {
        "field": field_name,
        "constraint": constraint,
    }

    limit = _field_limit(field, constraint)
    if limit is not None:
        details["limit"] = limit

    return message, details


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    original_data = response.data

    if isinstance(exc, ValidationError):
        message, details = _validation_envelope(original_data, context)
        response.data = {
            "error": {
                "code": "VALIDATION_ERROR",
                "message": message,
                "details": details,
            }
        }
        return response

    status_code = response.status_code
    code = STATUS_CODE_TO_ERROR_CODE.get(status_code, "BAD_REQUEST")
    if status_code >= 500:
        code = "INTERNAL_SERVER_ERROR"

    payload = {
        "error": {
            "code": code,
            "message": _message_from_data(original_data),
        }
    }

    details = _to_native(original_data)
    if details not in (None, {}, []):
        payload["error"]["details"] = details

    response.data = payload
    return response