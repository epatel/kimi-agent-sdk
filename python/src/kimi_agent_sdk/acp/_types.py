from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import cast

from kimi_agent_sdk.acp._exception import AcpProtocolError

PROTOCOL_VERSION = 1
"""Latest ACP protocol major version supported by this client."""


def _require_str(raw: Mapping[str, object], key: str, context: str) -> str:
    value = raw.get(key)
    if not isinstance(value, str):
        raise AcpProtocolError(f"{context}: expected string field {key!r}, got {value!r}")
    return value


def _opt_str(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    return value if isinstance(value, str) else None


def _opt_mapping(raw: Mapping[str, object], key: str) -> Mapping[str, object] | None:
    return normalize_mapping(raw.get(key))


def normalize_mapping(value: object) -> dict[str, object] | None:
    """Return a str-keyed copy of an untyped JSON object, or None if it is not a mapping."""
    if not isinstance(value, Mapping):
        return None
    return {str(k): v for k, v in cast("Mapping[object, object]", value).items()}


def _mapping_list(value: object) -> list[Mapping[str, object]]:
    """Extract the mapping elements of an untyped JSON array."""
    result: list[Mapping[str, object]] = []
    if isinstance(value, Sequence) and not isinstance(value, str | bytes):
        for item in cast(Sequence[object], value):
            normalized = normalize_mapping(item)
            if normalized is not None:
                result.append(normalized)
    return result


# ---------------------------------------------------------------------------
# Content blocks
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class TextContent:
    """A plain text content block."""

    text: str


@dataclass(frozen=True, slots=True)
class ImageContent:
    """A base64-encoded image content block."""

    data: str
    mime_type: str
    uri: str | None = None


@dataclass(frozen=True, slots=True)
class AudioContent:
    """A base64-encoded audio content block."""

    data: str
    mime_type: str


@dataclass(frozen=True, slots=True)
class ResourceLink:
    """A link to a resource the agent can access."""

    uri: str
    name: str | None = None


@dataclass(frozen=True, slots=True)
class EmbeddedResource:
    """A resource embedded directly in the prompt (requires embeddedContext capability)."""

    resource: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class UnknownContent:
    """A content block of a type this client does not model; carries the raw payload."""

    raw: Mapping[str, object]


type ContentBlock = (
    TextContent | ImageContent | AudioContent | ResourceLink | EmbeddedResource | UnknownContent
)


def content_block_from_raw(raw: Mapping[str, object]) -> ContentBlock:
    """Parse a raw ACP content block into a typed ContentBlock."""
    block_type = _opt_str(raw, "type")
    match block_type:
        case "text":
            return TextContent(text=_require_str(raw, "text", "text content"))
        case "image":
            return ImageContent(
                data=_require_str(raw, "data", "image content"),
                mime_type=_require_str(raw, "mimeType", "image content"),
                uri=_opt_str(raw, "uri"),
            )
        case "audio":
            return AudioContent(
                data=_require_str(raw, "data", "audio content"),
                mime_type=_require_str(raw, "mimeType", "audio content"),
            )
        case "resource_link":
            return ResourceLink(
                uri=_require_str(raw, "uri", "resource link"),
                name=_opt_str(raw, "name"),
            )
        case "resource":
            resource = _opt_mapping(raw, "resource")
            if resource is None:
                raise AcpProtocolError(f"resource content without resource object: {raw!r}")
            return EmbeddedResource(resource=resource)
        case _:
            return UnknownContent(raw=raw)


def content_block_to_raw(block: ContentBlock | str) -> dict[str, object]:
    """Serialize a ContentBlock (or bare string, treated as text) to its raw ACP form."""
    match block:
        case str():
            return {"type": "text", "text": block}
        case TextContent():
            return {"type": "text", "text": block.text}
        case ImageContent():
            raw: dict[str, object] = {
                "type": "image",
                "data": block.data,
                "mimeType": block.mime_type,
            }
            if block.uri is not None:
                raw["uri"] = block.uri
            return raw
        case AudioContent():
            return {"type": "audio", "data": block.data, "mimeType": block.mime_type}
        case ResourceLink():
            raw = {"type": "resource_link", "uri": block.uri}
            if block.name is not None:
                raw["name"] = block.name
            return raw
        case EmbeddedResource():
            return {"type": "resource", "resource": dict(block.resource)}
        case UnknownContent():
            return dict(block.raw)


type PromptInput = str | Sequence[ContentBlock | str]
"""User input for a prompt turn: plain text or a sequence of content blocks."""


def prompt_input_to_raw(user_input: PromptInput) -> list[dict[str, object]]:
    """Convert prompt input into the raw ACP prompt array."""
    if isinstance(user_input, str):
        return [content_block_to_raw(user_input)]
    return [content_block_to_raw(block) for block in user_input]


# ---------------------------------------------------------------------------
# Initialization
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AuthMethod:
    """An authentication method advertised by the agent."""

    id: str
    name: str | None = None
    description: str | None = None


@dataclass(frozen=True, slots=True)
class AgentInfo:
    """Name and version the agent reported during initialization."""

    name: str
    version: str | None = None
    title: str | None = None


@dataclass(frozen=True, slots=True)
class AgentCapabilities:
    """Capabilities the agent reported during initialization; raw holds the full payload."""

    load_session: bool
    raw: Mapping[str, object] = field(default_factory=dict[str, object])


@dataclass(frozen=True, slots=True)
class InitializeResult:
    """Result of the ACP initialize handshake."""

    protocol_version: int
    capabilities: AgentCapabilities
    auth_methods: tuple[AuthMethod, ...]
    agent_info: AgentInfo | None


def initialize_result_from_raw(raw: Mapping[str, object]) -> InitializeResult:
    version = raw.get("protocolVersion")
    if not isinstance(version, int):
        raise AcpProtocolError(f"initialize result without integer protocolVersion: {raw!r}")

    caps_raw = _opt_mapping(raw, "agentCapabilities") or {}
    capabilities = AgentCapabilities(
        load_session=caps_raw.get("loadSession") is True,
        raw=caps_raw,
    )

    auth_methods = [
        AuthMethod(
            id=_require_str(method_raw, "id", "auth method"),
            name=_opt_str(method_raw, "name"),
            description=_opt_str(method_raw, "description"),
        )
        for method_raw in _mapping_list(raw.get("authMethods"))
    ]

    agent_info: AgentInfo | None = None
    info_raw = _opt_mapping(raw, "agentInfo")
    if info_raw is not None:
        agent_info = AgentInfo(
            name=_require_str(info_raw, "name", "agent info"),
            version=_opt_str(info_raw, "version"),
            title=_opt_str(info_raw, "title"),
        )

    return InitializeResult(
        protocol_version=version,
        capabilities=capabilities,
        auth_methods=tuple(auth_methods),
        agent_info=agent_info,
    )


# ---------------------------------------------------------------------------
# Session updates
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class AgentMessageChunk:
    """A chunk of the agent's message to the user."""

    content: ContentBlock


@dataclass(frozen=True, slots=True)
class AgentThoughtChunk:
    """A chunk of the agent's internal reasoning."""

    content: ContentBlock


@dataclass(frozen=True, slots=True)
class UserMessageChunk:
    """A replayed chunk of a user message (seen when loading sessions)."""

    content: ContentBlock


@dataclass(frozen=True, slots=True)
class ToolCallStart:
    """The agent reported a new tool call."""

    tool_call_id: str
    title: str
    kind: str | None
    status: str | None
    raw: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ToolCallProgress:
    """The agent reported progress or results for an existing tool call."""

    tool_call_id: str
    status: str | None
    raw: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class PlanUpdate:
    """The agent shared or updated its execution plan."""

    entries: tuple[Mapping[str, object], ...]


@dataclass(frozen=True, slots=True)
class CurrentModeUpdate:
    """The agent switched to a different operating mode."""

    current_mode_id: str


@dataclass(frozen=True, slots=True)
class UnknownUpdate:
    """A session update this client does not model; carries the raw payload."""

    session_update: str
    raw: Mapping[str, object]


type SessionUpdate = (
    AgentMessageChunk
    | AgentThoughtChunk
    | UserMessageChunk
    | ToolCallStart
    | ToolCallProgress
    | PlanUpdate
    | CurrentModeUpdate
    | UnknownUpdate
)


@dataclass(frozen=True, slots=True)
class TurnEnded:
    """Terminal item of a prompt turn carrying the agent's stop reason.

    Stop reasons defined by ACP: "end_turn", "max_tokens", "max_turn_requests",
    "refusal", "cancelled".
    """

    stop_reason: str


def _content_from_update(raw: Mapping[str, object]) -> ContentBlock:
    content = _opt_mapping(raw, "content")
    if content is None:
        raise AcpProtocolError(f"session update without content: {raw!r}")
    return content_block_from_raw(content)


def session_update_from_raw(raw: Mapping[str, object]) -> SessionUpdate:
    """Parse the update object of a session/update notification."""
    kind = _require_str(raw, "sessionUpdate", "session update")
    match kind:
        case "agent_message_chunk":
            return AgentMessageChunk(content=_content_from_update(raw))
        case "agent_thought_chunk":
            return AgentThoughtChunk(content=_content_from_update(raw))
        case "user_message_chunk":
            return UserMessageChunk(content=_content_from_update(raw))
        case "tool_call":
            return ToolCallStart(
                tool_call_id=_require_str(raw, "toolCallId", "tool call"),
                title=_require_str(raw, "title", "tool call"),
                kind=_opt_str(raw, "kind"),
                status=_opt_str(raw, "status"),
                raw=raw,
            )
        case "tool_call_update":
            return ToolCallProgress(
                tool_call_id=_require_str(raw, "toolCallId", "tool call update"),
                status=_opt_str(raw, "status"),
                raw=raw,
            )
        case "plan":
            return PlanUpdate(entries=tuple(_mapping_list(raw.get("entries"))))
        case "current_mode_update":
            return CurrentModeUpdate(
                current_mode_id=_require_str(raw, "currentModeId", "mode update")
            )
        case _:
            return UnknownUpdate(session_update=kind, raw=raw)


# ---------------------------------------------------------------------------
# Permission requests
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PermissionOption:
    """A choice the agent offers in a permission request.

    Kinds defined by ACP: "allow_once", "allow_always", "reject_once", "reject_always".
    """

    option_id: str
    name: str
    kind: str | None


@dataclass(frozen=True, slots=True)
class PermissionRequest:
    """An agent request for permission to run a tool call."""

    session_id: str
    options: tuple[PermissionOption, ...]
    tool_call: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class PermissionSelected:
    """Resolve a permission request by selecting one of the offered options."""

    option_id: str


@dataclass(frozen=True, slots=True)
class PermissionCancelled:
    """Resolve a permission request as cancelled (the prompt turn was cancelled)."""


type PermissionOutcome = PermissionSelected | PermissionCancelled


def permission_request_from_raw(raw: Mapping[str, object]) -> PermissionRequest:
    session_id = _require_str(raw, "sessionId", "permission request")
    tool_call = _opt_mapping(raw, "toolCall") or {}
    options = [
        PermissionOption(
            option_id=_require_str(option_raw, "optionId", "permission option"),
            name=_require_str(option_raw, "name", "permission option"),
            kind=_opt_str(option_raw, "kind"),
        )
        for option_raw in _mapping_list(raw.get("options"))
    ]
    return PermissionRequest(
        session_id=session_id,
        options=tuple(options),
        tool_call=tool_call,
    )


def permission_outcome_to_raw(outcome: PermissionOutcome) -> dict[str, object]:
    match outcome:
        case PermissionSelected():
            return {"outcome": {"outcome": "selected", "optionId": outcome.option_id}}
        case PermissionCancelled():
            return {"outcome": {"outcome": "cancelled"}}
