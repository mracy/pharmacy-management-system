import logging

from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import exception_handler

logger = logging.getLogger("django.request")


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        return Response(
            {
                "success": False,
                "message": "An unexpected error occurred.",
                "error_code": "INTERNAL_SERVER_ERROR",
                "details": {},
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    details = response.data
    code = getattr(exc, "default_code", "API_ERROR")
    message = getattr(exc, "detail", "Request failed.")
    if hasattr(exc, "details"):
        readable_message = str(message)
        details = exc.details
    elif isinstance(message, dict) and "message" in message:
        readable_message = message["message"]
        details = message.get("details", details)
    elif isinstance(exc, APIException) and isinstance(message, str):
        readable_message = message
    else:
        readable_message = "The request could not be processed."
    response.data = {
        "success": False,
        "message": readable_message,
        "error_code": str(code).upper().replace(" ", "_"),
        "details": details,
    }
    if response.status_code >= 500:
        logger.error(
            "API request failed",
            extra={"error_code": response.data["error_code"], "status_code": response.status_code},
        )
    return response
