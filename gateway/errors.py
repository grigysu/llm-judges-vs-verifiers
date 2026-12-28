NO_REPLY = 0  # logged status of a try that never got an HTTP response


class GatewayError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code
