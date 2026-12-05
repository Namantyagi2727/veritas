class ApiError(Exception):
    """Raise from any endpoint; the app answers with the contract's error shape."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
