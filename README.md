# Constellation — store source pack

**Release 1.3.0** · [Install, upgrade and recover your data](INSTALL-UPGRADE.md)

Install the dependencies in a virtual environment, run `python main.py`, then open the printed localhost URL. Open the offline workspace at `/offline` and the Bokeh map at `/map`. The app stores map settings in local SQLite under `~/.local/share/progretech-development/pt038-constellation/store`.

Open **Data settings** to choose the built-in sample, upload reviewed activity JSON/CSV, or configure an optional HTTPS API/database source. Choose an existing absolute directory root for file links. The selected data drives the actual rendered map. The PWA caches the last opened map in the browser for disconnected inspection. External API/database paths were implemented but not tested here.

## Orbit offline handoff

1. Start the app, open `/offline` in the browser profile you intend to use and wait for **Available offline**. Prepare each device once. **Open map** leads to the separate native map.
2. Open the sample or review an activity file. Finish any notes. Pick a password of 12–512 characters and select **Download encrypted file**. Give the JSON file to the intended recipient and send the password separately.
3. On the receiving device, use **Open a workspace**. Enter the opening password, select the encrypted JSON file and choose **Preview file**. Check the first record IDs, notes count and change totals. Cancel or acknowledge the switch and open the workspace.
4. The device save stays separate until you choose **Save on device**. You can return to the previous open workspace in the same tab until your next switch. Save or download before closing. **Device recovery** opens the current or previous save with its original password.

A device save belongs to the browser profile and site address. Keep a separate encrypted download before clearing browser storage. Orbit cannot recover forgotten passwords. Files and notes do not synchronize with team accounts or the map’s configured sources.

See `docs/SOURCE_SCHEMA.md` and `prompts/PROMPTS.md`.

## Explore the workflows

Open the [desktop activity map](docs/screenshots/run-desktop.png) or the [phone layout](docs/screenshots/run-mobile.png) to see how files connect to the people who worked on them. [Data settings](docs/screenshots/settings-desktop.png) shows the six reviewed activities behind these examples.

Use [the Orbit desk](docs/screenshots/orbit.png) to review records and save a private investigation. Inspect a proposed handoff before applying it. The [Spanish phone preview](docs/screenshots/review-es.png) and [Japanese review screen](docs/screenshots/review-ja.png) show how to check that the file belongs to the intended workspace.

These captures use fictional data. Desktop integration remains optional. See [the installation guide](INSTALL-UPGRADE.md) for the browser workspace and the Ubuntu GNOME 50 path.
