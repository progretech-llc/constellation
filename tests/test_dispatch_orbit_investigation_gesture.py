import os, importlib.util
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def _load(name):
    spec = importlib.util.spec_from_file_location(name + "_impl", os.path.join(_ROOT, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)

_fn = _load("dispatch_orbit_investigation_gesture")


def test_dispatch_orbit_investigation_gesture():
    r = _fn([1, 2])
    assert r["count"] == 2
    assert r["ready"] is True


def test_dispatch_orbit_investigation_gesture_empty():
    r = _fn([])
    assert r["count"] == 0
