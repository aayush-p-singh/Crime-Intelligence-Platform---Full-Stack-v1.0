class APIError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


class DatabaseUnavailable(APIError):
    def __init__(self):
        super().__init__("DATABASE_UNAVAILABLE", "Historical database temporarily unavailable.", 503)
