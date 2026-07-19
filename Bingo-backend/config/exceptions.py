"""
Custom DRF exception handler that returns standardized error responses.
"""

import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger('bingo')


def custom_exception_handler(exc, context):
    """
    Return standardized error response:
    {
        "success": false,
        "error": {
            "code": "ERROR_CODE",
            "message": "Human-readable message"
        }
    }
    """
    # Call the default handler first
    response = exception_handler(exc, context)

    if response is not None:
        # Map DRF status codes to our error codes
        error_code = 'SERVER_ERROR'
        message = 'An unexpected error occurred.'

        if response.status_code == status.HTTP_400_BAD_REQUEST:
            error_code = 'VALIDATION_ERROR'
            message = _extract_message(response.data)
        elif response.status_code == status.HTTP_401_UNAUTHORIZED:
            error_code = 'UNAUTHORIZED'
            message = 'Authentication credentials were not provided or are invalid.'
        elif response.status_code == status.HTTP_403_FORBIDDEN:
            error_code = 'FORBIDDEN'
            message = 'You do not have permission to perform this action.'
        elif response.status_code == status.HTTP_404_NOT_FOUND:
            error_code = 'NOT_FOUND'
            message = 'The requested resource was not found.'
        elif response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            error_code = 'RATE_LIMIT_EXCEEDED'
            message = 'Too many requests. Please slow down.'

        # Preserve custom error codes from BingoAPIError
        if isinstance(response.data, dict):
            error_code = response.data.get('code', error_code)
            message = response.data.get('message', message)

        response.data = {
            'success': False,
            'error': {
                'code': error_code,
                'message': message,
            }
        }

    return response


def _extract_message(data):
    """Extract the first readable message from DRF validation errors."""
    if isinstance(data, dict):
        for key, value in data.items():
            if isinstance(value, list) and value:
                return f'{key}: {value[0]}'
            elif isinstance(value, str):
                return f'{key}: {value}'
    elif isinstance(data, list) and data:
        return str(data[0])
    return str(data)
