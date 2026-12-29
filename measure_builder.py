"""Measure builder (phase 17) — measure builder."""


def measure_builder(items):
    """Phase 17 — Measure builder: measure builder."""
    x = list(items or [])
    return {"items": x, "count": len(x), "ready": True}
