"""POST endpoint the Chrome extension calls to file a URL into the vault."""

import logging

from claude_agent_sdk import CLIConnectionError, CLINotFoundError, ProcessError
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl

import config
from agent import AgentError, file_bookmark
from vault import VaultError

log = logging.getLogger("bookmark-sorter")

app = FastAPI(title="Bookmark Sorter")

# The extension calls this from a page context, so it needs CORS. Lock this
# down to your extension's origin once you know its ID:
#   allow_origins=["chrome-extension://<your-extension-id>"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST"],
    allow_headers=["*"],
)


class Bookmark(BaseModel):
    url: HttpUrl
    note_hint: str | None = Field(
        default=None,
        description="Optional user suggestion for which note this belongs in.",
    )


class BookmarkResult(BaseModel):
    url: str
    folder: str | None
    summary: str | None
    writes: list[dict] | None


@app.post("/v1/bookmark", response_model=BookmarkResult)
async def add_bookmark(bookmark: Bookmark) -> BookmarkResult:
    try:
        result = await file_bookmark(
            url=str(bookmark.url),
            folder=config.BOOKMARK_DIR,
            note_hint=bookmark.note_hint,
        )
    except VaultError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except CLINotFoundError as e:
        log.exception("claude CLI missing")
        raise HTTPException(
            status_code=500,
            detail="The `claude` CLI is not installed where the server runs.",
        ) from e
    except (CLIConnectionError, ProcessError) as e:
        log.exception("claude CLI failed")
        raise HTTPException(status_code=502, detail=f"claude CLI failed: {e}") from e
    except AgentError as e:
        log.warning("agent run failed: %s", e)
        raise HTTPException(status_code=502, detail=str(e)) from e

    return BookmarkResult(**{k: result[k] for k in ("url", "folder", "summary", "writes")})


@app.get("/healthz")
def healthz() -> dict:
    root = config.BOOKMARK_DIR
    return {"bookmark_dir": str(root), "dir_exists": root.is_dir()}
