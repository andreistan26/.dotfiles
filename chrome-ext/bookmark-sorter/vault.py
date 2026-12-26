"""Sandboxed filesystem helpers -- the only way the agent can touch the disk.

These are plain functions with no agent framework in sight; agent.py wraps them
as tools. Every path argument is resolved and checked against the sandbox root
before anything is opened, so an absolute path, a `..`, or a symlink pointing
outside the bookmark folder raises instead of escaping.
"""

from pathlib import Path

MAX_NOTE_CHARS = 20_000


class VaultError(Exception):
    """Raised when the agent asks for something outside the sandbox."""


def _resolve(root: Path, note: str) -> Path:
    """Resolve `note` inside `root`, refusing anything that escapes it."""
    candidate = Path(note)
    if candidate.is_absolute():
        raise VaultError(f"Absolute paths are not allowed: {note}")
    if candidate.suffix != ".md":
        candidate = candidate.with_suffix(".md")

    # resolve() collapses `..` and follows symlinks, so the containment check
    # below covers both escape routes.
    target = (root / candidate).resolve()
    if target != root and root not in target.parents:
        raise VaultError(f"Path escapes the bookmark folder: {note}")
    return target


class Vault:
    """A bookmark folder, and the four operations allowed on it."""

    def __init__(self, folder: Path):
        folder = Path(folder)
        if not folder.is_dir():
            raise VaultError(f"Bookmark folder does not exist: {folder}")
        self.root = folder.resolve()

    def list_notes(self) -> str:
        lines = [f"- {p.relative_to(self.root)}" for p in sorted(self.root.rglob("*.md"))]
        return "\n".join(lines) if lines else "(the bookmark folder is empty)"

    def read_note(self, note: str) -> str:
        path = _resolve(self.root, note)
        if not path.is_file():
            raise VaultError(f"No such note: {note}")
        text = path.read_text(encoding="utf-8", errors="replace")
        if len(text) > MAX_NOTE_CHARS:
            text = text[:MAX_NOTE_CHARS] + "\n\n[...truncated...]"
        return text

    def append_to_note(self, note: str, text: str) -> str:
        path = _resolve(self.root, note)
        if not path.is_file():
            raise VaultError(f"No such note: {note}. Use create_note to make a new one.")
        existing = path.read_text(encoding="utf-8", errors="replace")
        separator = "" if existing.endswith("\n") or not existing else "\n"
        path.write_text(existing + separator + text.rstrip() + "\n", encoding="utf-8")
        return f"Appended to {path.relative_to(self.root)}"

    def create_note(self, note: str, content: str) -> str:
        path = _resolve(self.root, note)
        if path.exists():
            raise VaultError(f"{note} already exists -- use append_to_note instead.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.rstrip() + "\n", encoding="utf-8")
        return f"Created {path.relative_to(self.root)}"
