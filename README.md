# TMUX install

1) Enter tmux

2) Press `prefix + I`

# Bookmark sorter (Chrome extension)

Alt+A files the current tab into your Obsidian vault. Needs Docker and a logged-in `claude` CLI.

1) `cd chrome-ext/bookmark-sorter && cp .env.example .env`, then edit the paths in `.env`

2) `docker compose up -d --build`

3) In `chrome://extensions`, enable Developer mode, click "Load unpacked" and pick `chrome-ext/bookmark-sorter/ObsidianBookmarks`
