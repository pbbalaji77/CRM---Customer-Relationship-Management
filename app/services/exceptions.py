"""Shared domain exception for CRM service layer."""


class ServiceError(Exception):
    """Domain error with an associated HTTP status code."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
