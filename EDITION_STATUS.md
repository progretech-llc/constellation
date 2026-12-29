# Edition status

## Release 1.3.0 · 29 December 2026

Each edition includes INSTALL-UPGRADE.md and a VERSION marker. The host profile starts with wsgi:app behind a trusted identity gateway. A local main.py launch binds only the loopback interface. The free local source edition keeps its own SQLite and browser state. Neither local nor signed operation synchronizes personal Orbit notes with other users.

The release candidate passed isolated local source upgrades, signed tenant boundaries, native map rendering and rollback against disposable synthetic records. Live gateway, remote APIs, public deployment and GNOME desktop installation remain unverified. Earlier qualification notes below describe prior builds.

## Earlier status · 2026-12-14

SaaS and store both launch the native interactive Bokeh Constellation map through default-Python Flask `main.py`. Settings selects built-in or validated JSON/CSV reviewed activity snapshots, optional HTTPS API or read-only database, plus an absolute directory root. Local private SQLite persists the source choice and activity snapshot; each map render uses that selection. The unsigned local and Store PWA caches the last opened map for disconnected inspection. Store needs no external database service by default.

Hosted SaaS now requires an opt-in signed tenant/user assertion and a configured shared PostgreSQL database. It writes and restores source snapshots from a dedicated tenant-scoped table, and Bokeh render files and directory roots are confined to that principal's workspace. Signed mode serves a private service worker that never caches a user map across sessions. Local cross-tenant tests rendered an uploaded activity for tenant A, confirmed it was absent for tenant B with an overlapping subject, rejected another tenant's directory root and rejected missing/invalid signatures. Unsigned local rendering still passed. External connectors, shared PostgreSQL migration/query and BTP deployment were not tested per owner; the hosted gateway and database binding still require qualification. See `SIGNED_HOSTING.md`.
