"""
ACP (Agent Client Protocol) client for Kimi Code.

This subpackage lets Python applications drive `kimi acp` — Kimi Code running as
an ACP server — over the protocol's standard JSON-RPC-over-stdio transport.
Unlike the rest of kimi_agent_sdk, which wraps kimi-cli in-process, the ACP
client spawns the agent as a subprocess, as the ACP specification mandates.

Use this surface when you specifically need ACP (e.g. to reuse client code that
talks to other ACP agents); prefer `kimi_agent_sdk.prompt` / `Session` for
Kimi-specific integrations — the wire surface is richer.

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

from __future__ import annotations

from kimi_agent_sdk.acp._client import (
    DEFAULT_COMMAND,
    AcpClient,
    AcpSession,
    PermissionHandlerFn,
)
from kimi_agent_sdk.acp._exception import (
    AcpConnectionError,
    AcpError,
    AcpProtocolError,
    AcpRequestError,
    AcpStateError,
)
from kimi_agent_sdk.acp._types import (
    PROTOCOL_VERSION,
    AgentCapabilities,
    AgentInfo,
    AgentMessageChunk,
    AgentThoughtChunk,
    AudioContent,
    AuthMethod,
    ContentBlock,
    CurrentModeUpdate,
    EmbeddedResource,
    ImageContent,
    InitializeResult,
    PermissionCancelled,
    PermissionOption,
    PermissionOutcome,
    PermissionRequest,
    PermissionSelected,
    PlanUpdate,
    PromptInput,
    ResourceLink,
    SessionUpdate,
    TextContent,
    ToolCallProgress,
    ToolCallStart,
    TurnEnded,
    UnknownContent,
    UnknownUpdate,
    UserMessageChunk,
)

__all__ = [
    # Client
    "AcpClient",
    "AcpSession",
    "PermissionHandlerFn",
    "DEFAULT_COMMAND",
    "PROTOCOL_VERSION",
    # Initialization
    "InitializeResult",
    "AgentCapabilities",
    "AgentInfo",
    "AuthMethod",
    # Content blocks
    "ContentBlock",
    "PromptInput",
    "TextContent",
    "ImageContent",
    "AudioContent",
    "ResourceLink",
    "EmbeddedResource",
    "UnknownContent",
    # Session updates
    "SessionUpdate",
    "AgentMessageChunk",
    "AgentThoughtChunk",
    "UserMessageChunk",
    "ToolCallStart",
    "ToolCallProgress",
    "PlanUpdate",
    "CurrentModeUpdate",
    "UnknownUpdate",
    "TurnEnded",
    # Permissions
    "PermissionRequest",
    "PermissionOption",
    "PermissionOutcome",
    "PermissionSelected",
    "PermissionCancelled",
    # Exceptions
    "AcpError",
    "AcpConnectionError",
    "AcpProtocolError",
    "AcpRequestError",
    "AcpStateError",
]
