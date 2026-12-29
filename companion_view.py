"""Companion view (phase 79) — companion view."""


def companion_view(items):
    """Phase 79 — Companion view: companion view."""
    x = list(items or [])
    return {"items": x, "count": len(x), "ready": True}
