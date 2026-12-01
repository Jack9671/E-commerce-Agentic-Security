"""Safe application failures shared by tools and HTTP handlers."""  # Never expose database exception text.


class ServiceError(Exception):  # Carry an HTTP status and a stable public message.
    def __init__(self, status_code: int, code: str, message: str, *, policy_id: str | None = None) -> None:  # Keep policy attribution internal and optional.
        super().__init__(message)  # Preserve a safe tool-facing explanation.
        self.status_code: int = status_code  # Select the HTTP response status.
        self.code: str = code  # Let clients distinguish expected failures.
        self.policy_id: str | None = policy_id  # Let agent middleware explain the exact failed business rule.
