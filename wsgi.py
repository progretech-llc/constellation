"""Production entry point for a dedicated signed Constellation deployment."""
import os
from pathlib import Path

if os.environ.get("CONSTELLATION_HOSTED") != "1":
    raise RuntimeError("Signed hosting must be explicitly enabled")
state = os.environ.get("CONSTELLATION_STATE_DIR", "")
if not Path(state).is_absolute():
    raise RuntimeError("Configure a private absolute state directory before startup")

from tenant_identity import require_hosted_configuration

require_hosted_configuration()
from web import app
