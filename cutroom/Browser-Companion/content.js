function platform() {
  const host = location.hostname.replace(/^www\./, "");
  if (host.includes("instagram")) return "instagram";
  if (host.includes("tiktok")) return "tiktok";
  return "youtube";
}

function extract() {
  const site = platform();
  const out = [];
  const seen = new Set();

  for (const anchor of document.querySelectorAll("a[href]")) {
    let urlObject;
    try { urlObject = new URL(anchor.href, location.href); }
    catch (_) { continue; }

    const path = urlObject.pathname;
    const supported = site === "instagram"
      ? /^\/(reel|reels|p)\//.test(path)
      : site === "tiktok"
        ? /^\/@[^/]+\/video\//.test(path)
        : /^\/shorts\//.test(path);

    if (!supported) continue;
    const url = urlObject.origin + path;
    if (seen.has(url)) continue;
    seen.add(url);

    let node = anchor;
    for (let i = 0; i < 5 && node && node.parentElement; i++) {
      node = node.parentElement;
    }

    const text = (node?.innerText || anchor.innerText ||
      anchor.getAttribute("aria-label") || "").replace(/\s+/g, " ").trim();
    const author = (text.match(/@([\w.]+)/) || [])[0] || "";
    const views = (text.match(/[\d,.]+\s*[KMB]?\s*(?:views|plays)/i) || [])[0] || "";
    const date = (text.match(/(?:\d{4}-\d{2}-\d{2}|\d+\s*(?:h|d|w)\s*ago)/i) || [])[0] || "";

    out.push({
      url,
      title: text.slice(0, 220),
      author,
      views,
      date,
      observation: text.slice(0, 450)
    });
    if (out.length >= 25) break;
  }
  return out;
}

chrome.runtime.onMessage.addListener((message) => {
  if (message.type !== "CUTROOM_SCAN") return;

  let attempts = 0;
  const timer = setInterval(() => {
    attempts++;
    const items = extract();

    if (items.length || attempts >= 8) {
      clearInterval(timer);
      chrome.runtime.sendMessage({
        type: "CUTROOM_SCAN_RESULT",
        platform: message.platform || platform(),
        items
      }).catch(() => {});
    } else {
      window.scrollBy(0, Math.max(450, innerHeight * 0.75));
    }
  }, 1800);
});
