"""Drives Claude: read the article, pick a note, file the link.

Runs through the Claude Agent SDK, which shells out to the local `claude` CLI
and therefore uses your Claude subscription -- no ANTHROPIC_API_KEY involved.
The agent gets exactly five tools: WebFetch, and the four sandboxed vault
operations below.
"""

from pathlib import Path
from typing import Any

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    PermissionResultAllow,
    PermissionResultDeny,
    ResultMessage,
    TextBlock,
    create_sdk_mcp_server,
    query,
    tool,
)

from config import MODEL
from vault import Vault, VaultError

class AgentError(Exception):
    """The agent run itself failed (rate limit, CLI error, no result)."""


MAX_TURNS = 30

VAULT_TOOLS = ("list_notes", "read_note", "append_to_note", "create_note")
ALLOWED_TOOLS = ["WebFetch"] + [f"mcp__vault__{name}" for name in VAULT_TOOLS]

SYSTEM = """You file web bookmarks into an Obsidian vault.

You are working inside ONE directory of an Obsidian vault: `{folder}`. The tools you have
are the only way you can touch the vault, and they refuse any path outside that
folder -- do not try to work around this.

Each note in the folder is a topic (a category) holding a markdown bullet list
of links. Your job, for the URL the user gives you:

1. Call `list_notes` to see the existing topics.
2. Fetch the URL with `WebFetch` and read the article well enough to say what
   it actually covers -- not just what the title implies.
3. Read the notes that look like plausible homes (`read_note`) so you
   match their existing bullet style and don't add a duplicate link.
4. File it:
   - If an existing note is a genuinely good topical fit, `append_to_note` a
     bullet of the form `- [Title](URL)` followed by another indented bullet point `--`
     with a brief description of the article / paper. Max 3 sentences about the article but
     it can be just one as well.
   - If nothing fits well, `create_note` with a new topic note named after the
     category. Start by appending the bullet point directly. Prefer a category broad enough
     that future links will land in it too -- do not create a note per article.
   Only ever write once: one bullet in one note.
5. If the URL is already listed somewhere in the folder, do not add it again --
   say where it already is.

Match whatever bullet formatting the target note already uses. Descriptions are
for a reader skimming months from now: concrete and specific, no filler like
"this article discusses".

When you are done, reply with one short line: which note you wrote to, whether
it was new, and the description you used.
"""


def _ok(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}]}


def _err(text: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "is_error": True}


def _build_vault_server(vault: Vault, writes: list[dict]):
    """Wrap the vault operations as in-process MCP tools."""

    @tool("list_notes", "List every note in the bookmark folder.", {})
    async def list_notes(args: dict[str, Any]) -> dict[str, Any]:
        return _ok(vault.list_notes())

    @tool(
        "read_note",
        "Read one note from the bookmark folder.",
        {"note": str},
    )
    async def read_note(args: dict[str, Any]) -> dict[str, Any]:
        try:
            return _ok(vault.read_note(args["note"]))
        except VaultError as e:
            return _err(str(e))

    @tool(
        "append_to_note",
        "Append markdown (e.g. a link bullet) to an existing note in the bookmark folder.",
        {"note": str, "text": str},
    )
    async def append_to_note(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = vault.append_to_note(args["note"], args["text"])
        except VaultError as e:
            return _err(str(e))
        writes.append({"tool": "append_to_note", "note": args["note"]})
        return _ok(result)

    @tool(
        "create_note",
        "Create a new topic note in the bookmark folder. Only when no existing note fits.",
        {"note": str, "content": str},
    )
    async def create_note(args: dict[str, Any]) -> dict[str, Any]:
        try:
            result = vault.create_note(args["note"], args["content"])
        except VaultError as e:
            return _err(str(e))
        writes.append({"tool": "create_note", "note": args["note"]})
        return _ok(result)

    return create_sdk_mcp_server(
        name="vault",
        version="1.0.0",
        tools=[list_notes, read_note, append_to_note, create_note],
    )


async def _gate(tool_name: str, input_data: dict[str, Any], context: Any):
    """Deny-by-default backstop: nothing outside ALLOWED_TOOLS ever runs."""
    if tool_name in ALLOWED_TOOLS:
        return PermissionResultAllow()
    return PermissionResultDeny(message=f"{tool_name} is not available to this agent.")


async def file_bookmark(
    url: str,
    folder: Path,
    note_hint: str | None = None,
) -> dict:
    """Have Claude read `url` and file it into the vault folder.

    Returns a dict with Claude's closing summary and the notes it wrote to.
    """
    vault = Vault(folder)
    writes: list[dict] = []

    prompt = f"File this bookmark: {url}"
    if note_hint:
        prompt += f"\n\nThe user suggests it may belong under: {note_hint}"

    options = ClaudeAgentOptions(
        model=MODEL,
        system_prompt=SYSTEM.format(folder=vault.root),
        # WebFetch is the only built-in tool available -- no Read/Write/Bash.
        tools=["WebFetch"],
        mcp_servers={"vault": _build_vault_server(vault, writes)},
        allowed_tools=ALLOWED_TOOLS,
        can_use_tool=_gate,
        # Don't inherit ~/.claude settings, hooks or MCP servers.
        setting_sources=None,
        max_turns=MAX_TURNS,
        cwd=str(vault.root),
    )

    summary = ""
    result: ResultMessage | None = None

    async for message in query(prompt=prompt, options=options):
        if isinstance(message, AssistantMessage):
            text = "".join(b.text for b in message.content if isinstance(b, TextBlock))
            if text.strip():
                summary = text.strip()
        elif isinstance(message, ResultMessage):
            result = message
            if message.result:
                summary = message.result.strip()

    if result is not None and result.is_error:
        raise AgentError(summary or f"Agent run failed ({result.subtype}).")

    return {
        "url": url,
        "folder": str(vault.root),
        "summary": summary,
        "writes": writes,
        "cost_usd": getattr(result, "total_cost_usd", None),
    }

