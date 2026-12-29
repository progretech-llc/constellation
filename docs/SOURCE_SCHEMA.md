# Reviewed activity source

JSON: 1–100 activity objects, or an object with an `activities` array. Each item needs `author` and can include `memory_id`, `project`, `technical_steps` (array of text) and `evidence` (array of text). File references must be absolute paths inside the configured directory root and exist on the rendering computer before they appear as file nodes.

CSV header: `author,project,technical_step,evidence`; each row becomes one activity. Database sources accept text columns containing JSON or PostgreSQL JSON and JSONB values. They read `constellation_source(payload)` as the JSON shape. Local SQLite uses `sqlite:////absolute/path`; PostgreSQL connections are supplied with a `CONSTELLATION_SOURCE_...` environment secret.
