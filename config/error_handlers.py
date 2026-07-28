from django.http import JsonResponse


def _error(code, message, status, details=None):
    payload = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return JsonResponse(payload, status=status)


def handler400(request, exception):
    return _error(
        "BAD_REQUEST",
        "The request could not be processed.",
        400,
        {"path": request.path},
    )


def handler403(request, exception):
    return _error(
        "FORBIDDEN",
        "You do not have permission to perform this action.",
        403,
        {"path": request.path},
    )


def handler404(request, exception):
    return _error(
        "NOT_FOUND",
        "The requested resource was not found.",
        404,
        {"path": request.path},
    )


def handler500(request):
    return _error(
        "INTERNAL_SERVER_ERROR",
        "An unexpected server error occurred.",
        500,
    )