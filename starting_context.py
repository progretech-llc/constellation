"""Starting context (phase 6) — starting context."""


def starting_context(items):
    """Phase 6 — Starting context: starting context."""
    x = list(items or [])
    return {"items": x, "count": len(x), "ready": True}
