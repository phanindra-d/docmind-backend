# Custom Exception Classes

class AppError(Exception):
    """Base exception for application errors."""
    def __init__(self, message: str, status_code: int = 500):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


# PDF Processing Errors
class PDFLoadError(AppError):
    """Base exception for PDF loading errors."""
    def __init__(self, message: str):
        super().__init__(message, status_code=400)


class PasswordProtectedError(PDFLoadError):
    """Raised when PDF is password protected."""
    def __init__(self):
        super().__init__("PDF is password protected")


class CorruptPDFError(PDFLoadError):
    """Raised when PDF file is corrupted or damaged."""
    def __init__(self):
        super().__init__("PDF file is corrupted or damaged")


class FileTooLargeError(PDFLoadError):
    """Raised when PDF file exceeds size limit."""
    def __init__(self, size: int, max_size: int):
        super().__init__(f"PDF too large: {size} bytes (max: {max_size} bytes)")


class InvalidPDFError(PDFLoadError):
    """Raised when file is not a valid PDF."""
    def __init__(self):
        super().__init__("File is not a valid PDF")


class EmptyPDFError(PDFLoadError):
    """Raised when PDF has no extractable text."""
    def __init__(self):
        super().__init__("PDF has no extractable text (might be scanned)")


# Authentication Errors
class AuthenticationError(AppError):
    """Raised for authentication failures."""
    def __init__(self, message: str = "Authentication failed"):
        super().__init__(message, status_code=401)


class AuthorizationError(AppError):
    """Raised for authorization failures."""
    def __init__(self, message: str = "Access denied"):
        super().__init__(message, status_code=403)


# Resource Errors
class NotFoundError(AppError):
    """Raised when resource not found."""
    def __init__(self, resource: str):
        super().__init__(f"{resource} not found", status_code=404)


class ValidationError(AppError):
    """Raised for validation errors."""
    def __init__(self, message: str):
        super().__init__(message, status_code=422)
