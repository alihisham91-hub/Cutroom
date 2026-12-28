# Cutroom Browser Companion · Edge

## Install the browser companion (Microsoft Edge)
1. Update Cutroom to 3.0.1 and fully restart Premiere Pro.
2. In Microsoft Edge, open `edge://extensions`.
3. Turn on **Developer mode**.
4. Choose **Load unpacked** and select `%LOCALAPPDATA%\\Cutroom\\Browser-Companion` (the updater-managed folder).
5. Pin **Cutroom Browser Companion** to the Edge toolbar. After future Cutroom updates, return here and click **Reload** for the extension.
6. In Premiere, open Cutroom > References > Social video > Browser Companion and click **Pair browser extension**.
7. Open the extension popup, enter the six-digit one-time code, and pair.
8. Keep Edge open, signed in, and allow the video tab to remain visible during playback sampling. Enter the video category in Cutroom and start discovery.

## What it does
- Opens searches in your existing Edge profile for Instagram, TikTok and YouTube Shorts.
- Reads post links and visible page text from the search results DOM.
- Opens individual discovered posts, attempts muted playback, and captures up to 24 timestamped viewport frames per video while the Edge tab remains active. Frames are downscaled before sending to the local engine.
- Sends the frames and post metadata to the local Cutroom engine for local vision analysis. No social video file is downloaded.
- Lets you select posts in Premiere, run local visual analysis, and save approved references into the local library.

## Important limitations
- This first companion release does **not** download or extract social-platform video files, bypass login, defeat DRM, or automate likes/follows.
- Playback is best-effort: autoplay restrictions, login gates, consent prompts, hidden players and platform changes may stop capture. The extension reports failures instead of pretending a video was analyzed.
- Analysis uses timed screenshots of the visible player, not the platform's original media file or audio track. It is therefore a visual sample, not a frame-perfect full-resolution download. View counts, upload dates and ranking can be incomplete or unavailable.
- Platform layouts and anti-automation controls change. If a platform blocks or changes its results page, open and review the posts manually in the signed-in browser.
- Discovery runs locally on loopback. The extension uses a short-lived one-time pairing code and a separate random session token. Disconnect it from the extension popup to revoke its token.
- Respect platform terms, creator rights and client confidentiality. Only use material you are authorized to reference.

## Troubleshooting
- If the extension says Cutroom is unreachable, start the local engine from Premiere and pair again. Edge is Chromium-based and supports this unpacked Manifest V3 extension.
- If pairing expires, generate a new code in Premiere.
- If a platform returns no results, confirm you are signed in, search manually once, then refresh discovery.


## Advanced local semantic video models (optional)

Cutroom 3.0.14 can use additional local-only models for action labels, object tracking and cross-shot appearance candidates. These models are not bundled and are never downloaded automatically.

Create `%USERPROFILE%\\Cutroom-Models\\` and place:
- `yolo11n.pt`: a locally obtained Ultralytics YOLO model. This enables object detection and ByteTrack IDs within each analyzed source shot.
- `action-recognition\\`: a local Hugging Face video-classification model folder containing `config.json`, model weights and processor configuration. A Kinetics-trained VideoMAE-compatible classifier is suitable.

Install the optional runtime packages in the Cutroom Python environment:
```powershell
python -m pip install ultralytics transformers
```
PyTorch must also be installed with a build compatible with the computer's CPU/GPU. Model files must already be present locally. Premiere > Sound > Check advanced analysis tools reports which capabilities are actually ready.

Cross-shot product/subject matching compares appearance signatures for the same detected class. These are candidates for editor confirmation, not guaranteed identity or face recognition. Action recognition is a clip-level prediction and may not describe every action in the clip.


## Connected commercial story analysis

Cutroom builds an evidence-linked story graph during Team review and final-export comparison. The optional action model classifies consecutive four-second windows (up to 12 windows per analyzed clip) rather than assigning one label to an entire clip. It maps the selected edit order onto sequence time and connects:
- Shot nodes and source in/out points.
- Within-shot scene-change and black/fade candidates.
- YOLO object detections and source-local ByteTrack subject tracks when the optional detector is installed.
- Cross-shot appearance-similarity candidates for matching detector classes.
- Four-second action-classification windows when a local action model is installed.
- Timestamped OCR and Whisper/SRT speech events.
- Edit-order cut edges and editorial technique hypotheses with supporting evidence and risks.

Open Premiere > Review > Team report > Connected visual story. The graph distinguishes measurements from model predictions. A color-histogram similarity is not proof that two detections are the same product; ByteTrack IDs do not persist across source files. The graph does not measure audience emotion. Its explanation of why a cut or text reveal may work is an editorial hypothesis to validate with playback and audience testing.
