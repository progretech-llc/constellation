# Constellation 1.3.0 for local use

This free source edition includes the native map and the Orbit activity workspace. The browser runs on the same computer as the local Python process. GNOME wallpaper support is optional. No cloud account, database service or external connector is needed for the sample.

## Install on Linux

Use a Python environment with venv and pip. This build was exercised with CPython 3.14 on Linux x86_64. To reproduce that environment exactly, use `requirements-3.14.txt` in place of `requirements.txt`. Start in the extracted folder containing VERSION.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

Open http://127.0.0.1:8781/offline in the same browser profile each time. Use the sample, change the language or search for an activity. Wait for **Available offline** before disconnecting. Keep this service on loopback. For the optional Ubuntu GNOME 50 desktop integration read the installer scripts before running them. The web workspace does not require those scripts. For the GNOME 50 extension on Ubuntu, `./install-ubuntu.sh` installs desktop prerequisites and runs the per-user installer. Keep extension settings and any existing configuration when prompted.

## Upgrade safely

1. If using the original GNOME application, preserve its installation, preferences and source files. The web workspace runs alongside that application. It does not import the GNOME settings or change the wallpaper.
2. In the existing browser, finish notes and download a password-protected copy of each Orbit workspace you want to keep. Check a copy in a separate profile without replacing the original data. Keep passwords separately. Clearing site data, switching profiles or changing the address or port can make a device save unavailable.
3. Stop the old Python process and make a private backup of its entire state directory. By default this is `~/.local/share/progretech-development/pt038-constellation/store`. If you set `CONSTELLATION_STATE_DIR`, keep that directory. Include `sources.sqlite3`, `session.key` and any referenced files. Preserve the same browser login cookie and any external data roots.
4. Install into a fresh directory, then start with the old settings. Open the same site and close older tabs after saving. Reopen the site online once to install the refreshed offline shell. Check the version at `/health`, the selected map at `/map` and the encrypted saves under **Device recovery**.
5. To undo an application upgrade, save your current work, stop the new process and launch the previous checkout against the same state and address. Retain the latest backup before restoring a snapshot. Older builds may not understand Orbit, so keep the 1.3.0 application and exports available.

## Scope and licensing

Orbit files, notes and device saves live separately from the map settings. The map can cache the most recently viewed local map for offline inspection. Use a private profile on a trusted machine. Settings changes, refreshes and external sources need the Python service. No automatic team synchronization or password recovery is included.

See [the activity format](docs/SOURCE_SCHEMA.md), [the license](LICENSE), [attribution](LICENSING.md) and [asset terms](assets/PROGRE-ASSET-LICENSE.md). The code license excludes the bundled visual artwork and trademarks.
