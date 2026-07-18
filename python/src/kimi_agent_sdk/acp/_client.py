from __future__ import annotations

import asyncio
import importlib.metadata
import inspect
import os
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from kimi_agent_sdk.acp._connection import JsonRpcConnection, WriteStream
from kimi_agent_sdk.acp._exception import (
    AcpConnectionError,
    AcpProtocolError,
    AcpRequestError,
    AcpStateError,
)
from kimi_agent_sdk.acp._types import (
    PROTOCOL_VERSION,
    InitializeResult,
    PermissionCancelled,
    PermissionOutcome,
    PermissionRequest,
    PermissionSelected,
    PromptInput,
    SessionUpdate,
    TurnEnded,
    initialize_result_from_raw,
    normalize_mapping,
    permission_outcome_to_raw,
    permission_request_from_raw,
    prompt_input_to_raw,
    session_update_from_raw,
)

DEFAULT_COMMAND: tuple[str, ...] = ("kimi", "acp")
"""Default command used to spawn the ACP agent subprocess."""

type PermissionHandlerFn = Callable[
    [PermissionRequest], PermissionOutcome | Awaitable[PermissionOutcome]
]
"""
Permission handler callback type.

Receives a PermissionRequest and returns a PermissionOutcome — either
PermissionSelected(option_id) choosing one of request.options, or
PermissionCancelled(). May be sync or async.
"""

_READ_ERROR = -32603


def _sdk_version() -> str:
    try:
        return importlib.metadata.version("kimi-agent-sdk")
    except importlib.metadata.PackageNotFoundError:
        return "0.0.0"


def _default_permission_outcome(request: PermissionRequest, *, yolo: bool) -> PermissionOutcome:
    preferred = ("allow_once", "allow_always") if yolo else ("reject_once", "reject_always")
    for kind in preferred:
        for option in request.options:
            if option.kind == kind:
                return PermissionSelected(option_id=option.option_id)
    if request.options:
        return PermissionSelected(option_id=request.options[0].option_id)
    return PermissionCancelled()


@dataclass(slots=True)
class _ActiveTurn:
    queue: asyncio.Queue[SessionUpdate | TurnEnded | BaseException]


class AcpSession:
    """A conversation session on an ACP agent. Create via AcpClient.new_session()."""

    def __init__(self, client: AcpClient, session_id: str) -> None:
        self._client = client
        self._id = session_id
        self._turn: _ActiveTurn | None = None
        self.replay: list[SessionUpdate] = []
        """Updates received outside a prompt turn (e.g. history replayed by session/load)."""

    @property
    def id(self) -> str:
        """Session ID assigned by the agent."""
        return self._id

    async def prompt(
        self, user_input: PromptInput
    ) -> AsyncGenerator[SessionUpdate | TurnEnded, None]:
        """
        Send a prompt and stream the agent's session updates.

        Yields SessionUpdate items as the agent works and ends with a single
        TurnEnded carrying the stop reason.

        Raises:
            AcpStateError: When a prompt is already running on this session.
            AcpRequestError: When the agent rejects the prompt.
            AcpConnectionError: When the agent connection is lost mid-turn.
        """
        if self._turn is not None:
            raise AcpStateError("session already has an active prompt turn")
        turn = _ActiveTurn(queue=asyncio.Queue())
        self._turn = turn

        async def _run() -> None:
            try:
                result = await self._client.connection.request(
                    "session/prompt",
                    {"sessionId": self._id, "prompt": prompt_input_to_raw(user_input)},
                )
                reason = (normalize_mapping(result) or {}).get("stopReason")
                turn.queue.put_nowait(
                    TurnEnded(stop_reason=reason if isinstance(reason, str) else "end_turn")
                )
            except BaseException as exc:  # noqa: BLE001 - surfaced to the consuming generator
                turn.queue.put_nowait(exc)

        request_task = asyncio.create_task(_run())
        try:
            while True:
                item = await turn.queue.get()
                if isinstance(item, BaseException):
                    raise item
                yield item
                if isinstance(item, TurnEnded):
                    return
        finally:
            request_task.cancel()
            self._turn = None

    async def cancel(self) -> None:
        """
        Cancel the ongoing prompt turn.

        The active prompt generator finishes with TurnEnded(stop_reason="cancelled")
        once the agent acknowledges the cancellation.
        """
        await self._client.connection.notify("session/cancel", {"sessionId": self._id})

    async def set_mode(self, mode_id: str) -> None:
        """Switch the agent's operating mode (requires agent support for session/set_mode)."""
        await self._client.connection.request(
            "session/set_mode", {"sessionId": self._id, "modeId": mode_id}
        )

    def _deliver(self, update: SessionUpdate) -> None:
        if self._turn is not None:
            self._turn.queue.put_nowait(update)
        else:
            self.replay.append(update)


class AcpClient:
    """
    Client for an Agent Client Protocol (ACP) agent such as `kimi acp`.

    Unlike the rest of this SDK, which wraps kimi-cli in-process, this client
    spawns the agent as a subprocess and speaks ACP (JSON-RPC over stdio) —
    the transport ACP mandates.

    Example:

    ```python
    import asyncio

    from kimi_agent_sdk.acp import AcpClient, AgentMessageChunk, TextContent


    async def main() -> None:
        async with await AcpClient.connect(yolo=True) as client:
            session = await client.new_session()
            async for item in session.prompt("What is the capital of France?"):
                if isinstance(item, AgentMessageChunk) and isinstance(item.content, TextContent):
                    print(item.content.text, end="", flush=True)


    asyncio.run(main())
    ```
    """

    def __init__(
        self,
        connection: JsonRpcConnection,
        *,
        process: asyncio.subprocess.Process | None = None,
        permission_handler: PermissionHandlerFn | None = None,
        yolo: bool = False,
        fs_read: bool = True,
        fs_write: bool = True,
    ) -> None:
        self._connection = connection
        self._process = process
        self._permission_handler = permission_handler
        self._yolo = yolo
        self._fs_read = fs_read
        self._fs_write = fs_write
        self._sessions: dict[str, AcpSession] = {}
        self._initialize_result: InitializeResult | None = None
        self._closed = False

    @classmethod
    async def connect(
        cls,
        *,
        command: Sequence[str] = DEFAULT_COMMAND,
        env: Mapping[str, str] | None = None,
        permission_handler: PermissionHandlerFn | None = None,
        yolo: bool = False,
        fs_read: bool = True,
        fs_write: bool = True,
        client_name: str = "kimi-agent-sdk",
        client_version: str | None = None,
    ) -> AcpClient:
        """
        Spawn the agent subprocess and perform the ACP initialize handshake.

        Args:
            command: Command to spawn, defaults to ("kimi", "acp").
            env: Extra environment variables merged over the current environment.
            permission_handler: Callback resolving session/request_permission calls.
                Without one, requests are auto-resolved: rejected by default,
                approved when yolo=True.
            yolo: Auto-approve permission requests when no handler is set.
            fs_read: Serve fs/read_text_file from the local filesystem.
            fs_write: Serve fs/write_text_file to the local filesystem.
            client_name: Client name reported to the agent.
            client_version: Client version reported to the agent.

        Raises:
            AcpConnectionError: When the subprocess cannot be spawned.
            AcpProtocolError: When the agent does not speak a supported ACP version.
        """
        merged_env = {**os.environ, **(env or {})}
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                env=merged_env,
            )
        except OSError as exc:
            raise AcpConnectionError(f"failed to spawn {command[0]!r}: {exc}") from exc
        assert process.stdout is not None and process.stdin is not None
        client = cls.from_streams(
            reader=process.stdout,
            writer=process.stdin,
            process=process,
            permission_handler=permission_handler,
            yolo=yolo,
            fs_read=fs_read,
            fs_write=fs_write,
        )
        try:
            await client.initialize(client_name=client_name, client_version=client_version)
        except BaseException:
            await client.close()
            raise
        return client

    @classmethod
    def from_streams(
        cls,
        *,
        reader: asyncio.StreamReader,
        writer: WriteStream,
        process: asyncio.subprocess.Process | None = None,
        permission_handler: PermissionHandlerFn | None = None,
        yolo: bool = False,
        fs_read: bool = True,
        fs_write: bool = True,
    ) -> AcpClient:
        """
        Build a client over an existing stream pair and start the read loop.

        Advanced constructor for custom transports and tests; the returned client
        still needs `await client.initialize()` before use. Prefer connect().
        """
        client: AcpClient | None = None

        async def on_request(method: str, params: Mapping[str, object]) -> object:
            assert client is not None
            return await client._handle_request(method, params)

        async def on_notification(method: str, params: Mapping[str, object]) -> None:
            assert client is not None
            client._handle_notification(method, params)

        connection = JsonRpcConnection(
            reader, writer, on_request=on_request, on_notification=on_notification
        )
        client = cls(
            connection,
            process=process,
            permission_handler=permission_handler,
            yolo=yolo,
            fs_read=fs_read,
            fs_write=fs_write,
        )
        connection.start()
        return client

    @property
    def connection(self) -> JsonRpcConnection:
        """The underlying JSON-RPC connection, for advanced use (unmodeled ACP methods)."""
        return self._connection

    @property
    def initialize_result(self) -> InitializeResult:
        """Result of the initialize handshake (capabilities, auth methods, agent info)."""
        if self._initialize_result is None:
            raise AcpStateError("client is not initialized")
        return self._initialize_result

    async def authenticate(self, method_id: str) -> None:
        """Authenticate with the agent using one of initialize_result.auth_methods."""
        await self._connection.request("authenticate", {"methodId": method_id})

    async def new_session(
        self,
        cwd: Path | str | None = None,
        *,
        mcp_servers: Sequence[Mapping[str, object]] | None = None,
    ) -> AcpSession:
        """
        Create a new session.

        Args:
            cwd: Working directory for the session (absolute); defaults to os.getcwd().
            mcp_servers: Raw ACP MCP server configurations to pass to the agent.
        """
        params: dict[str, object] = {
            "cwd": str(Path(cwd).absolute()) if cwd is not None else os.getcwd(),
            "mcpServers": [dict(server) for server in mcp_servers or []],
        }
        result = await self._connection.request("session/new", params)
        return self._register_session(result)

    async def load_session(
        self,
        session_id: str,
        cwd: Path | str | None = None,
        *,
        mcp_servers: Sequence[Mapping[str, object]] | None = None,
    ) -> AcpSession:
        """
        Load an existing session (requires the agent's loadSession capability).

        The replayed conversation history is collected in the returned
        session's `replay` list.
        """
        if not self.initialize_result.capabilities.load_session:
            raise AcpStateError("agent does not support loading sessions")
        session = self._sessions.setdefault(session_id, AcpSession(self, session_id))
        params: dict[str, object] = {
            "sessionId": session_id,
            "cwd": str(Path(cwd).absolute()) if cwd is not None else os.getcwd(),
            "mcpServers": [dict(server) for server in mcp_servers or []],
        }
        await self._connection.request("session/load", params)
        return session

    async def close(self) -> None:
        """Close the connection and terminate the agent subprocess."""
        if self._closed:
            return
        self._closed = True
        await self._connection.aclose()
        if self._process is not None and self._process.returncode is None:
            self._process.terminate()
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5)
            except TimeoutError:
                self._process.kill()
                await self._process.wait()

    async def __aenter__(self) -> AcpClient:
        """Async context manager entry."""
        return self

    async def __aexit__(self, *args: object) -> None:
        """Async context manager exit."""
        await self.close()

    async def initialize(
        self, *, client_name: str = "kimi-agent-sdk", client_version: str | None = None
    ) -> None:
        """Perform the ACP initialize handshake (connect() does this automatically)."""
        if self._initialize_result is not None:
            raise AcpStateError("client is already initialized")
        # kimi acp requires clientInfo.version, so always send one.
        client_info: dict[str, object] = {
            "name": client_name,
            "version": client_version if client_version is not None else _sdk_version(),
        }
        result = await self._connection.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "clientCapabilities": {
                    "fs": {"readTextFile": self._fs_read, "writeTextFile": self._fs_write}
                },
                "clientInfo": client_info,
            },
        )
        result_map = normalize_mapping(result)
        if result_map is None:
            raise AcpProtocolError(f"initialize returned non-object result: {result!r}")
        parsed = initialize_result_from_raw(result_map)
        if parsed.protocol_version > PROTOCOL_VERSION:
            raise AcpProtocolError(
                f"agent requires ACP protocol version {parsed.protocol_version}, "
                f"this client supports up to {PROTOCOL_VERSION}"
            )
        self._initialize_result = parsed

    def _register_session(self, result: object) -> AcpSession:
        result_map = normalize_mapping(result)
        if result_map is None:
            raise AcpProtocolError(f"session/new returned non-object result: {result!r}")
        session_id = result_map.get("sessionId")
        if not isinstance(session_id, str):
            raise AcpProtocolError(f"session/new result without sessionId: {result!r}")
        session = AcpSession(self, session_id)
        self._sessions[session_id] = session
        return session

    async def _handle_request(self, method: str, params: Mapping[str, object]) -> object:
        match method:
            case "session/request_permission":
                return await self._handle_permission(params)
            case "fs/read_text_file" if self._fs_read:
                return self._handle_fs_read(params)
            case "fs/write_text_file" if self._fs_write:
                return self._handle_fs_write(params)
            case _:
                raise NotImplementedError(method)

    async def _handle_permission(self, params: Mapping[str, object]) -> object:
        request = permission_request_from_raw(params)
        if self._permission_handler is None:
            outcome: PermissionOutcome = _default_permission_outcome(request, yolo=self._yolo)
        else:
            result = self._permission_handler(request)
            outcome = await result if inspect.isawaitable(result) else result
        return permission_outcome_to_raw(outcome)

    def _handle_fs_read(self, params: Mapping[str, object]) -> object:
        path = params.get("path")
        if not isinstance(path, str):
            raise AcpRequestError(_READ_ERROR, "fs/read_text_file requires a string path")
        try:
            content = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise AcpRequestError(_READ_ERROR, f"failed to read {path}: {exc}") from exc
        line = params.get("line")
        limit = params.get("limit")
        if isinstance(line, int) or isinstance(limit, int):
            lines = content.splitlines(keepends=True)
            start = line - 1 if isinstance(line, int) and line > 0 else 0
            end = start + limit if isinstance(limit, int) else len(lines)
            content = "".join(lines[start:end])
        return {"content": content}

    def _handle_fs_write(self, params: Mapping[str, object]) -> object:
        path = params.get("path")
        content = params.get("content")
        if not isinstance(path, str) or not isinstance(content, str):
            raise AcpRequestError(
                _READ_ERROR, "fs/write_text_file requires string path and content"
            )
        try:
            Path(path).write_text(content, encoding="utf-8")
        except OSError as exc:
            raise AcpRequestError(_READ_ERROR, f"failed to write {path}: {exc}") from exc
        return {}

    def _handle_notification(self, method: str, params: Mapping[str, object]) -> None:
        if method != "session/update":
            return
        session_id = params.get("sessionId")
        update_raw = normalize_mapping(params.get("update"))
        if not isinstance(session_id, str) or update_raw is None:
            return
        session = self._sessions.get(session_id)
        if session is None:
            return
        session._deliver(session_update_from_raw(update_raw))  # pyright: ignore[reportPrivateUsage]
