from collections import OrderedDict

from rest_framework.exceptions import ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


def _first_error_item(data):
    if isinstance(data, dict):
        for field_name, errors in data.items():
            if isinstance(errors, list) and errors:
                return field_name, errors[0]
            return field_name, errors
    if isinstance(data, list) and data:
        return "non_field_errors", data[0]
    return "non_field_errors", data


def custom_exception_handler(exc, context):
    response = drf_exception_handler(exc, context)

    if response is None:
        return None

    if not isinstance(exc, ValidationError):
        return response

    data = response.data
    field_name, error_item = _first_error_item(data)

    if isinstance(error_item, dict):
        message = error_item.get("message", "Invalid input.")
        constraint = error_item.get("code", "invalid")
    else:
        message = str(error_item)
        constraint = getattr(error_item, "code", "invalid")

    details = OrderedDict()
    details["field"] = field_name
    details["constraint"] = constraint

    serializer = context.get("view").get_serializer() if context.get("view") else None
    field = serializer.fields.get(field_name) if serializer and hasattr(serializer, "fields") else None

    if field is not None and constraint == "max_length" and hasattr(field, "max_length"):
        details["limit"] = field.max_length
    elif field is not None and constraint == "min_length" and hasattr(field, "min_length"):
        details["limit"] = field.min_length

    response.data = {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": message,
            "details": details,
        }
    }
    return response