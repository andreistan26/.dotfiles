"""Configuration for the bookmark sorter.

Everything Claude is allowed to touch lives under BOOKMARK_DIR
"""

import os
from pathlib import Path

# In Docker the vault folder is bind-mounted and BOOKMARK_DIR is set to the
# path it is mounted at (see docker-compose.yml); locally it defaults to the
# real folder on this machine.
BOOKMARK_DIR = Path(
    os.environ.get("BOOKMARK_DIR", "/home/andrei/Documents/Vaults/Rebranded/Bookmarks")
)
MODEL = "claude-opus-5"
