"""Optional browser companion (phase 21) — optional browser companion."""


def optional_browser_companion(items):
    """Phase 21 — Optional browser companion: optional browser companion."""
    x = list(items or [])
    return {"items": x, "count": len(x), "ready": True}
