# Cutroom Studio 7 for Windows

This branch distributes application updates for an existing Studio 7 installation. The main branch serves the older Cutroom 3 client.

## Install an update

In Salma or the main editor, choose **Updates** and then **Install & restart**. Save your edits first. Starting in 7.2 the updater runs separately on loopback port 47845. The open window can check and download while the editor server is offline. Installation waits for Salma, queued jobs and Premiere handoffs to clear. Keep the launcher open during restart. Studio 7.0 needs the one-time updater package. The source archive alone cannot start the application. The Windows runtime, installed dependencies, example media, local design assets, account data and project state are outside this channel.

If the app cannot open, close Cutroom and run **Update Cutroom.cmd** in the installation folder. The 7.2 launcher creates that file on first run. This route requires the bundled Python runtime and internet access. It uses the same installation lock, version checks and startup rollback.

The updater resolves the studio-7 branch to a commit and loads the release manifest and archive from that exact revision. It checks paths and SHA-256 digests, backs up changed files, and restores them if startup fails. This trusts maintainers with write access to this branch. Checksums detect mismatches and do not independently authenticate maintainers.

## Publish the next release

1. Start with the current studio-7 branch. Edit the application files under app and increment the three-part version in app/version.txt.
2. Run `python -B release.py "Short release notes"`. Test against a disposable Studio installation. Leave untracked files outside app.
3. Commit the application and release.json together and push to studio-7. A higher version appears on the next check. No GitHub token or Git installation is required on the receiving PC.

Keep the runtime base unchanged for incremental updates. Use a full installation for runtime changes, dependency upgrades, renames or removals. Old paths are never deleted by the update channel.
