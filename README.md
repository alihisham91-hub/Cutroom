# Cutroom Studio 8 for Windows

This branch distributes application updates for an existing Studio 7 installation. The main branch serves the older Cutroom 3 client.

## Claude makes the edit
Studio 8.1 replaces the previous AI provider with Claude. Requests go through the official Claude Code program with your own Claude plan. API keys in the environment are ignored, so nothing is billed per request. Install Claude Code on the PC, open Studio and choose **Sign in to Claude**. Studio shares your plan's five-hour and weekly limits. When a limit is reached, the job waits and resumes after the reset.

Claude receives still frames labelled with their time, and a transcript timed on your PC by the local Whisper model in `Cutroom-Models/whisper`. It does not hear the audio or see movement between frames. The video file is not uploaded.

## Explainer
For one person talking to camera in vertical video. Add up to 12 clips and choose a client. Claude removes false starts, repeats and filler, corrects misheard words and designs the graphics. Each finished clip has a folder in Salma5/Explainer with:

- Cut.xml, the Premiere sequence with a marker for every graphic
- Graphics.jsx, the native After Effects graphics
- Captions.srt

Review the transcript, the wording and Claude's list of things to check. Change anything, then choose **Rebuild files**. Rebuilding does not use Claude. Client profiles hold colors, fonts, corrections and notes. Profiles from Cutroom 3 are copied on first use. Install the client's fonts before opening the After Effects script.

## Director
From Studio 7.2, install the 7.3 bridge first. Fully quit and restart before checking again for 8.0. Do not overwrite your Windows installation with a GitHub source ZIP.

Director gives Claude frames from the clip and its transcript. Supply approved copy and check all transcription. The first pass sees only the footage, brief and copy. Optional reference video gets a separate silent study of the first 12 seconds. The designer receives written observations. Review style frames at source aspect, animate a selection, edit individual layers, compare with the original and check text bounds. Source is conformed to 30 fps and a 1920 pixel long edge for design. Keep your original media.

Save before changing sessions. Point tracking follows a high-contrast detail for up to 15 seconds and can drift. Critique reviews a sampled composite. It is advisory. Check every factual claim, word, face, gesture and transition yourself. Revise creates a new project. Proof files and revisions remain in the Director8 project directory.

Adobe files generates Build.jsx in a child folder of the conformed plate. Keep these together. Run the script inside After Effects to build native graphics and accept the optional MOGRT export. Install matching fonts. Premiere can edit exposed controls and import caption SRT. Edit vector geometry and keyframes in After Effects. Preview typography and temporal interpolation may differ across hosts. No Adobe runtime is bundled.

## Full installation
`installer/build.sh` makes `Cutroom-Setup-<version>.zip` on Linux. It holds this app, Windows Python, fonts and small starter files. On the PC, extract the ZIP and run **Install Cutroom.cmd**. It downloads the remaining parts, checks each one, and can be run again after an interruption. It installs to `%LOCALAPPDATA%\CutroomStudio` and never touches projects or a newer version. The original design library, example films and studio research list are not included.

## Install an update

In Salma or the main editor, choose **Updates** and then **Install & restart**. Save your edits first. Starting in 7.2 the updater runs separately on loopback port 47845. The open window can check and download while the editor server is offline. Installation waits for Salma, queued jobs and Premiere handoffs to clear. Keep the launcher open during restart. Studio 7.0 needs the one-time updater package. The source archive alone cannot start the application. The Windows runtime, installed dependencies, example media, local design assets, account data and project state are outside this channel.

If the app cannot open, close Cutroom and run **Update Cutroom.cmd** in the installation folder. The 7.2 launcher creates that file on first run. This route requires the bundled Python runtime and internet access. It uses the same installation lock, version checks and startup rollback.

The updater resolves the studio-8 branch to a commit and loads the release manifest and archive from that exact revision. It checks paths and SHA-256 digests, backs up changed files, and restores them if startup fails. This trusts maintainers with write access to this branch. Checksums detect mismatches and do not independently authenticate maintainers.

## Publish the next release

1. Start with the current studio-8 branch. Edit the application files under app and increment the three-part version in app/version.txt.
2. Run `python -B release.py "Short release notes"`. Test against a disposable Studio installation. Leave untracked files outside app.
3. Commit the application and release.json together and push to studio-8. A higher version appears on the next check. No GitHub token or Git installation is required on the receiving PC.

Keep the runtime base unchanged for incremental updates. Use a full installation for runtime changes, dependency upgrades, renames or removals. Old paths are never deleted by the update channel.
