# Cutroom 3.0 Browser Companion

## Install the browser companion (Microsoft Edge)
1. Update Cutroom to 3.0.0 and fully restart Premiere Pro.
2. In Microsoft Edge, open `edge://extensions`.
3. Turn on **Developer mode**.
4. Choose **Load unpacked** and select the `Browser-Companion` folder at the root of the extracted Cutroom 3.0 release ZIP.
5. Pin **Cutroom Browser Companion** to the Edge toolbar.
6. In Premiere, open Cutroom > References > Social video > Browser Companion and click **Pair browser extension**.
7. Open the extension popup, enter the six-digit one-time code, and pair.
8. Keep Edge open and signed in to the social platforms. Enter the video category in Cutroom and start discovery.

## What it does
- Opens searches in your existing Chrome profile for Instagram, TikTok and YouTube Shorts.
- Reads post links and visible page text from the search results DOM.
- Captures a viewport screenshot as supporting visual evidence when Chrome permits it.
- Sends discovered post URLs and visible metadata to the local Cutroom engine. One viewport screenshot per result page is captured and held in the current engine session; it is not yet fed into the editing agents.
- Lets you select posts in Premiere and save their links and notes into the local reference library.

## Important limitations
- This first companion release does **not** download or extract social-platform video files, bypass login, defeat DRM, or automate likes/follows.
- The current agent workflow uses collected metadata and your review notes; it does not yet watch complete video playback or analyze the captured screenshots. A viewport screenshot and page text are not equivalent to watching the complete video. View counts, upload dates and search ranking can be incomplete or unavailable.
- Platform layouts and anti-automation controls change. If a platform blocks or changes its results page, open and review the posts manually in the signed-in browser.
- Discovery runs locally on loopback. The extension uses a short-lived one-time pairing code and a separate random session token. Disconnect it from the extension popup to revoke its token.
- Respect platform terms, creator rights and client confidentiality. Only use material you are authorized to reference.

## Troubleshooting
- If the extension says Cutroom is unreachable, start the local engine from Premiere and pair again. Edge is Chromium-based and supports this unpacked Manifest V3 extension.
- If pairing expires, generate a new code in Premiere.
- If a platform returns no results, confirm you are signed in, search manually once, then refresh discovery.
