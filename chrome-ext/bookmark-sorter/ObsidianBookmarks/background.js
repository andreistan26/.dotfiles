// ObsidianBookmarks -- Alt+A sends the current tab's URL to the local
// bookmark-sorter server, which has Claude read the page and file it into the
// vault. No prompt, no options: the shortcut is the whole interface.

const ENDPOINT = "http://127.0.0.1:8000/v1/bookmark";
const REQUEST_TIMEOUT_MS = 180_000; // Claude reads the page first; give it room.

chrome.commands.onCommand.addListener((command) => {
  if (command === "add-bookmark") addCurrentTab();
});

// Clicking the toolbar icon does the same thing.
chrome.action.onClicked.addListener(() => addCurrentTab());

async function addCurrentTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.url) return;

  if (!/^https?:/.test(tab.url)) {
    notify("Can't bookmark this page", "Only http(s) pages can be filed.");
    return;
  }

  setBadge("...", "#563a94");

  try {
    const result = await postBookmark(tab.url);
    setBadge("OK", "#2e7d32");
    notify(tab.title || tab.url, result.summary || "Filed into the vault.");
  } catch (err) {
    setBadge("!", "#c62828");
    notify("Bookmark failed", String(err.message || err));
  } finally {
    // Clear the badge after a few seconds.
    setTimeout(() => setBadge("", "#000000"), 5000);
  }
}

async function postBookmark(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(ENDPOINT, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
      signal: controller.signal,
    });

    if (!response.ok) {
      // FastAPI puts the reason in `detail`; fall back to the status line.
      let detail = `${response.status} ${response.statusText}`;
      try {
        const body = await response.json();
        if (body.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      } catch {}
      throw new Error(detail);
    }

    return await response.json();
  } catch (err) {
    if (err.name === "AbortError") throw new Error("Timed out waiting for the server.");
    if (err instanceof TypeError) throw new Error("Can't reach the server -- is the container running?");
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

function setBadge(text, color) {
  chrome.action.setBadgeText({ text });
  if (text) chrome.action.setBadgeBackgroundColor({ color });
}

function notify(title, message) {
  chrome.notifications.create({
    type: "basic",
    iconUrl: chrome.runtime.getURL("icons/icon128.png"),
    title,
    message: message.slice(0, 300),
  });
}
