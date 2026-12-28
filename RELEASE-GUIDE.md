# Cutroom releases

The Premiere panel reads public, stable GitHub releases from alihisham91-hub/Cutroom. The package contains only the files listed in package_release.py. Keep local installations, pairing keys, session files, CCX files, logs, client media, profiles and backups out of Git.

## Publish a version

1. Review and test changes under cutroom/. Update the version in Premiere/manifest.json, Premiere/panel.js and Premiere/index.html together. Use a new three-part version number.
2. Merge the manifest change to main. Publish Cutroom builds the update and creates a release for that commit. The workflow also accepts a matching version tag or a manual run on main. Existing releases are never overwritten.
3. Check the Actions run and the stable release asset. For 2.7.0 the asset is Cutroom-2.7.0.zip. The workflow checks the downloaded contents against the source and the SHA-256 digest against GitHub. Never substitute an automatic source archive or setup bundle for this asset.
4. If a release fails, inspect the run before retrying. Use a higher version to distribute a correction. Do not move an existing tag.

The 2.7.0 update format requires the one-time Windows updater setup for older installations. It does not install Python dependencies, Adobe registration or the protected Windows helper. The client refuses unknown file lists and detects local edits. Changes to dependencies, the file list or the helper may require another setup package.

Restrict release access to trusted maintainers. Repository write access can affect executable updates. A GitHub asset digest is not an independent publisher signature.
