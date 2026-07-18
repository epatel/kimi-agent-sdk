from __future__ import annotations


class AcpError(Exception):
    """Base class for all ACP client errors."""


class AcpConnectionError(AcpError, ConnectionError):
    """The connection to the agent process was lost or could not be established."""


class AcpProtocolError(AcpError, ValueError):
    """The agent sent a message that does not conform to the ACP specification."""


class AcpStateError(AcpError, RuntimeError):
    """The client or session is in an invalid state for the requested operation."""


class AcpRequestError(AcpError):
    """The agent answered a request with a JSON-RPC error response."""

    def __init__(self, code: int, message: str, data: object = None) -> None:
        super().__init__(f"ACP request failed ({code}): {message}")
        self.code = code
        self.message = message
        self.data = data
