from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Awaitable, Callable, Mapping
from typing import Protocol

from kimi_agent_sdk.acp._exception import AcpConnectionError, AcpRequestError
from kimi_agent_sdk.acp._types import normalize_mapping

type RequestHandlerFn = Callable[[str, Mapping[str, object]], Awaitable[object]]
"""Handles an incoming agent request; returns the result or raises AcpRequestError."""

type NotificationHandlerFn = Callable[[str, Mapping[str, object]], Awaitable[None]]
"""Handles an incoming agent notification."""

_INTERNAL_ERROR = -32603
_METHOD_NOT_FOUND = -32601


class WriteStream(Protocol):
    """Minimal write side of a stream (satisfied by asyncio.StreamWriter)."""

    def write(self, data: bytes, /) -> object: ...

    def drain(self) -> Awaitable[None]: ...

    def close(self) -> object: ...


class JsonRpcConnection:
    """
    Bidirectional JSON-RPC 2.0 peer over newline-delimited JSON streams.

    Outgoing requests are correlated by integer id; incoming requests and
    notifications are dispatched to the provided handlers. This is the transport
    layer of the ACP client and is protocol-agnostic beyond JSON-RPC itself.
    """

    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: WriteStream,
        *,
        on_request: RequestHandlerFn,
        on_notification: NotificationHandlerFn,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._on_request = on_request
        self._on_notification = on_notification
        self._next_id = 0
        self._pending: dict[int, asyncio.Future[object]] = {}
        self._tasks: set[asyncio.Task[None]] = set()
        self._read_task: asyncio.Task[None] | None = None
        self._closed = False
        self.closed_event = asyncio.Event()

    def start(self) -> None:
        """Start the background read loop."""
        if self._read_task is None:
            self._read_task = asyncio.create_task(self._read_loop())

    async def request(self, method: str, params: Mapping[str, object] | None = None) -> object:
        """
        Send a request and wait for its response.

        Raises:
            AcpRequestError: When the peer responds with a JSON-RPC error.
            AcpConnectionError: When the connection closes before a response arrives.
        """
        if self._closed:
            raise AcpConnectionError("connection is closed")
        request_id = self._next_id
        self._next_id += 1
        future: asyncio.Future[object] = asyncio.get_running_loop().create_future()
        self._pending[request_id] = future
        message: dict[str, object] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if params is not None:
            message["params"] = dict(params)
        try:
            await self._send(message)
            return await future
        finally:
            self._pending.pop(request_id, None)

    async def notify(self, method: str, params: Mapping[str, object] | None = None) -> None:
        """Send a notification (no response expected)."""
        if self._closed:
            raise AcpConnectionError("connection is closed")
        message: dict[str, object] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = dict(params)
        await self._send(message)

    async def aclose(self) -> None:
        """Close the connection and fail all pending requests."""
        if self._closed:
            return
        self._closed = True
        if self._read_task is not None:
            self._read_task.cancel()
        for task in self._tasks:
            task.cancel()
        self._fail_pending(AcpConnectionError("connection closed"))
        with contextlib.suppress(OSError):
            self._writer.close()
        self.closed_event.set()

    async def _send(self, message: Mapping[str, object]) -> None:
        data = json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n"
        try:
            self._writer.write(data)
            await self._writer.drain()
        except (ConnectionError, OSError) as exc:
            raise AcpConnectionError(f"failed to write to agent: {exc}") from exc

    async def _read_loop(self) -> None:
        try:
            while True:
                line = await self._reader.readline()
                if not line:
                    break
                try:
                    parsed: object = json.loads(line)
                except json.JSONDecodeError:
                    continue
                message = normalize_mapping(parsed)
                if message is not None:
                    self._dispatch(message)
        finally:
            self._closed = True
            self._fail_pending(AcpConnectionError("agent closed the connection"))
            self.closed_event.set()

    def _dispatch(self, message: Mapping[str, object]) -> None:
        method = message.get("method")
        message_id = message.get("id")
        if isinstance(method, str):
            params = normalize_mapping(message.get("params")) or {}
            if message_id is None:
                task = asyncio.create_task(self._run_notification(method, params))
            else:
                task = asyncio.create_task(self._run_request(message_id, method, params))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)
        elif isinstance(message_id, int):
            self._resolve(message_id, message)

    def _resolve(self, message_id: int, message: Mapping[str, object]) -> None:
        future = self._pending.pop(message_id, None)
        if future is None or future.done():
            return
        error_map = normalize_mapping(message.get("error"))
        if error_map is not None:
            code = error_map.get("code")
            error_message = error_map.get("message")
            future.set_exception(
                AcpRequestError(
                    code=code if isinstance(code, int) else _INTERNAL_ERROR,
                    message=error_message if isinstance(error_message, str) else "unknown error",
                    data=error_map.get("data"),
                )
            )
        else:
            future.set_result(message.get("result"))

    async def _run_request(
        self, message_id: object, method: str, params: Mapping[str, object]
    ) -> None:
        response: dict[str, object] = {"jsonrpc": "2.0", "id": message_id}
        try:
            response["result"] = await self._on_request(method, params)
        except AcpRequestError as exc:
            error: dict[str, object] = {"code": exc.code, "message": exc.message}
            if exc.data is not None:
                error["data"] = exc.data
            response["error"] = error
        except NotImplementedError:
            response["error"] = {
                "code": _METHOD_NOT_FOUND,
                "message": f"method not found: {method}",
            }
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - errors must become JSON-RPC error responses
            response["error"] = {"code": _INTERNAL_ERROR, "message": str(exc)}
        if not self._closed:
            await self._send(response)

    async def _run_notification(self, method: str, params: Mapping[str, object]) -> None:
        try:
            await self._on_notification(method, params)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - notification handlers must not kill the read loop
            pass

    def _fail_pending(self, exc: AcpConnectionError) -> None:
        for future in self._pending.values():
            if not future.done():
                future.set_exception(exc)
        self._pending.clear()
