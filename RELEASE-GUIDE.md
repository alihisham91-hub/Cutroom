# Cutroom release source

For the owner of alihisham91-hub/Cutroom. Keep the installed Windows folder private. Never publish generated CCX files, local logs, pairing keys, caches, backups or client media. Only the source files and workflow here belong in GitHub.

1. Merge the contents of this archive at the repository root on a reviewed branch. Include the hidden .github/workflows/cutroom.yml file. Check for conflicts with existing repository files before merging. Keep the repository private if you want to limit source access.
2. Review changes and restrict release tags and write access to trusted maintainers. A release carries executable code. The client trusts this repo and compares GitHub's SHA-256 asset digest. It does not independently verify the publisher.
3. After merging to the default branch, push a new tag v2.4.0 on that commit if the tag and release do not already exist. GitHub Actions needs permission to create releases. A tag push publishes the stable release and attaches Cutroom-2.4.0.zip. Do not publish the repository kit as an update asset.
4. For new versions edit the files under cutroom, bump Premiere/manifest.json and the Cutroom version label in Premiere/panel.js, review and test the changes, then push the matching vX.Y.Z tag. Use the same allowlisted file paths and existing Python 3.11 dependencies. Changing dependencies or the file list requires a separate migration. Existing installations ignore equal or older versions.
5. Manual alternative without Actions: create a GitHub release tagged v2.4.0 and attach the separate Cutroom-2.4.0.zip unchanged. For later releases run package_release.py from the repository root with GITHUB_REF_NAME set to the matching tag. Use a stable release and attach the generated ZIP as a release asset.

Client use: run the separate Enable-Cutroom-Updates.cmd once after reboot with Premiere closed. Look in Engine > Updates. Each new panel session checks the latest stable release. For private releases install GitHub CLI and sign in with gh auth login on the same Windows account. The panel uses your existing GitHub CLI session. Public checks normally need no login. The check contacts GitHub and sends no project data.

Save selects and handoffs before choosing Install on exit. Quit all Premiere windows and wait for Adobe to complete. The update is queued in memory. If the engine or Windows stops before installation, check again. Local backup and update logs are in %LOCALAPPDATA%/Cutroom. A failed Adobe command restores local files, but Adobe plugin registration must be verified in Premiere.
