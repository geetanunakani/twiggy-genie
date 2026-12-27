class CommerceError(Exception):
    """An expected failure with a stable code that is safe to show to the caller."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code, self.message = code, message
