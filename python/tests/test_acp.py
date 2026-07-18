from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import pytest

from kimi_agent_sdk.acp import (
    AcpClient,
    AcpRequestError,
    AcpStateError,
    AgentMessageChunk,
    AgentThoughtChunk,
    PermissionHandlerFn,
    PermissionRequest,
    PermissionSelected,
    TextContent,
    ToolCallStart,
    TurnEnded,
)
from kimi_agent_sdk.acp._connection import JsonRpcConnection


class _FeedWriter:
    """Write side that feeds a peer StreamReader (in-memory duplex)."""

    def __init__(self, peer: asyncio.StreamReader) -> None:
        self._peer = peer

    def write(self, data: bytes) -> None:
        self._peer.feed_data(data)

    async def drain(self) -> None:
        return None

    def close(self) -> None:
        self._peer.feed_eof()


class _FakeAgent:
    """Scripted ACP agent living on the other end of an in-memory duplex."""

    def __init__(self) -> None:
        self.connection: JsonRpcConnection | None = None
        self.cancelled = asyncio.Event()
        self.client_capabilities: Mapping[str, object] = {}
        self.written_files: dict[str, str] = {}
        self.load_session = True

    async def handle_request(self, method: str, params: Mapping[str, object]) -> object:
        conn = self.connection
        assert conn is not None
        match method:
            case "initialize":
                caps = params.get("clientCapabilities")
                if isinstance(caps, Mapping):
                    self.client_capabilities = cast(Mapping[str, object], caps)
                return {
                    "protocolVersion": 1,
                    "agentCapabilities": {"loadSession": self.load_session},
                    "agentInfo": {"name": "fake-agent", "version": "1.0.0"},
                    "authMethods": [{"id": "device-code", "name": "Device code"}],
                }
            case "session/new":
                return {"sessionId": "sess_test"}
            case "session/load":
                await conn.notify(
                    "session/update",
                    {
                        "sessionId": "sess_old",
                        "update": {
                            "sessionUpdate": "user_message_chunk",
                            "content": {"type": "text", "text": "earlier question"},
                        },
                    },
                )
                return {}
            case "session/prompt":
                return await self._run_turn(conn, params)
            case _:
                raise AssertionError(f"unexpected method {method}")

    async def _run_turn(self, conn: JsonRpcConnection, params: Mapping[str, object]) -> object:
        session_id = params.get("sessionId")
        assert session_id == "sess_test"
        await conn.notify(
            "session/update",
            {
                "sessionId": "sess_test",
                "update": {
                    "sessionUpdate": "agent_thought_chunk",
                    "content": {"type": "text", "text": "thinking..."},
                },
            },
        )
        await conn.notify(
            "session/update",
            {
                "sessionId": "sess_test",
                "update": {
                    "sessionUpdate": "tool_call",
                    "toolCallId": "call_1",
                    "title": "Writing file",
                    "kind": "edit",
                    "status": "pending",
                },
            },
        )
        permission = await conn.request(
            "session/request_permission",
            {
                "sessionId": "sess_test",
                "toolCall": {"toolCallId": "call_1"},
                "options": [
                    {"optionId": "allow", "name": "Allow", "kind": "allow_once"},
                    {"optionId": "reject", "name": "Reject", "kind": "reject_once"},
                ],
            },
        )
        assert isinstance(permission, Mapping)
        outcome = cast(Mapping[str, object], permission).get("outcome")
        assert isinstance(outcome, Mapping)
        outcome_map = cast(Mapping[str, object], outcome)
        if outcome_map.get("optionId") == "allow":
            target = self.written_files["target"]
            await conn.request(
                "fs/write_text_file",
                {"sessionId": "sess_test", "path": target, "content": "written by agent"},
            )
        if self.cancelled.is_set():
            return {"stopReason": "cancelled"}
        await conn.notify(
            "session/update",
            {
                "sessionId": "sess_test",
                "update": {
                    "sessionUpdate": "agent_message_chunk",
                    "content": {"type": "text", "text": "done"},
                },
            },
        )
        return {"stopReason": "end_turn"}

    async def handle_notification(self, method: str, params: Mapping[str, object]) -> None:
        if method == "session/cancel":
            self.cancelled.set()


def _connect_fake_agent(
    agent: _FakeAgent,
    *,
    permission_handler: PermissionHandlerFn | None = None,
    yolo: bool = False,
) -> tuple[AcpClient, JsonRpcConnection]:
    client_reader = asyncio.StreamReader()
    agent_reader = asyncio.StreamReader()
    agent_conn = JsonRpcConnection(
        agent_reader,
        _FeedWriter(client_reader),
        on_request=agent.handle_request,
        on_notification=agent.handle_notification,
    )
    agent.connection = agent_conn
    agent_conn.start()
    client = AcpClient.from_streams(
        reader=client_reader,
        writer=_FeedWriter(agent_reader),
        permission_handler=permission_handler,
        yolo=yolo,
    )
    return client, agent_conn


@pytest.mark.asyncio
async def test_connection_request_response_and_error() -> None:
    reader = asyncio.StreamReader()
    sent: list[bytes] = []

    class _CaptureWriter:
        def write(self, data: bytes) -> None:
            sent.append(data)

        async def drain(self) -> None:
            return None

        def close(self) -> None:
            return None

    async def unreachable_request(_method: str, _params: Mapping[str, object]) -> object:
        raise AssertionError

    async def ignore_notification(_method: str, _params: Mapping[str, object]) -> None:
        return None

    conn = JsonRpcConnection(
        reader,
        _CaptureWriter(),
        on_request=unreachable_request,
        on_notification=ignore_notification,
    )
    conn.start()

    ok_task = asyncio.create_task(conn.request("ping", {"n": 1}))
    err_task = asyncio.create_task(conn.request("boom"))
    for _ in range(5):
        await asyncio.sleep(0)
    first = json.loads(sent[0])
    assert first == {"jsonrpc": "2.0", "id": 0, "method": "ping", "params": {"n": 1}}

    reader.feed_data(b'{"jsonrpc":"2.0","id":0,"result":{"pong":true}}\n')
    reader.feed_data(b'{"jsonrpc":"2.0","id":1,"error":{"code":-32000,"message":"bad"}}\n')
    assert await ok_task == {"pong": True}
    with pytest.raises(AcpRequestError) as exc_info:
        await err_task
    assert exc_info.value.code == -32000
    await conn.aclose()


@pytest.mark.asyncio
async def test_client_initialize_and_prompt_stream(tmp_path: Path) -> None:
    agent = _FakeAgent()
    target = tmp_path / "out.txt"
    agent.written_files["target"] = str(target)

    approved: list[PermissionRequest] = []

    def approve(request: PermissionRequest) -> PermissionSelected:
        approved.append(request)
        return PermissionSelected(option_id="allow")

    client, agent_conn = _connect_fake_agent(agent, permission_handler=approve)
    async with client:
        await client.initialize(client_name="test-client", client_version="0.0.0")
        info = client.initialize_result
        assert info.protocol_version == 1
        assert info.capabilities.load_session is True
        assert info.agent_info is not None and info.agent_info.name == "fake-agent"
        assert info.auth_methods[0].id == "device-code"

        session = await client.new_session(cwd=tmp_path)
        assert session.id == "sess_test"

        items = [item async for item in session.prompt("hello")]
        assert isinstance(items[0], AgentThoughtChunk)
        assert isinstance(items[1], ToolCallStart)
        assert items[1].tool_call_id == "call_1"
        assert isinstance(items[2], AgentMessageChunk)
        assert items[2].content == TextContent(text="done")
        assert items[-1] == TurnEnded(stop_reason="end_turn")

        assert len(approved) == 1
        assert approved[0].options[0].kind == "allow_once"
        assert target.read_text() == "written by agent"
    await agent_conn.aclose()


@pytest.mark.asyncio
async def test_client_default_permission_policy_rejects(tmp_path: Path) -> None:
    agent = _FakeAgent()
    agent.written_files["target"] = str(tmp_path / "never.txt")
    client, agent_conn = _connect_fake_agent(agent)
    async with client:
        await client.initialize(client_name="test-client")
        session = await client.new_session(cwd=tmp_path)
        items = [item async for item in session.prompt("hello")]
        assert items[-1] == TurnEnded(stop_reason="end_turn")
        assert not (tmp_path / "never.txt").exists()
    await agent_conn.aclose()


@pytest.mark.asyncio
async def test_client_load_session_replay(tmp_path: Path) -> None:
    agent = _FakeAgent()
    client, agent_conn = _connect_fake_agent(agent)
    async with client:
        await client.initialize(client_name="test-client")
        session = await client.load_session("sess_old", cwd=tmp_path)
        assert len(session.replay) == 1
    await agent_conn.aclose()


@pytest.mark.asyncio
async def test_client_load_session_requires_capability(tmp_path: Path) -> None:
    agent = _FakeAgent()
    agent.load_session = False
    client, agent_conn = _connect_fake_agent(agent)
    async with client:
        await client.initialize(client_name="test-client")
        with pytest.raises(AcpStateError):
            await client.load_session("sess_old", cwd=tmp_path)
    await agent_conn.aclose()


@pytest.mark.asyncio
async def test_concurrent_prompt_rejected(tmp_path: Path) -> None:
    agent = _FakeAgent()
    agent.written_files["target"] = str(tmp_path / "out.txt")
    client, agent_conn = _connect_fake_agent(agent, yolo=True)
    async with client:
        await client.initialize(client_name="test-client")
        session = await client.new_session(cwd=tmp_path)
        generator = session.prompt("hello")
        first = await anext(generator)
        assert isinstance(first, AgentThoughtChunk)
        with pytest.raises(AcpStateError):
            await anext(session.prompt("again"))
        await generator.aclose()
    await agent_conn.aclose()
