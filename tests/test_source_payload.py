"""Database drivers return text, bytes or already decoded JSON."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class SourcePayloadTests(unittest.TestCase):
    def test_text_and_decoded_activity_documents(self):
        program = """
import json
from web import source_rows
rows = [{'author': 'analyst', 'project': 'Example'}]
data = {'activities': rows}
expected = source_rows(json.dumps(rows))
assert expected[0]['project'] == 'Example'
for payload in [rows, data, json.dumps(data), json.dumps(rows).encode()]:
    assert source_rows(payload) == expected
for payload in [None, 3, [], {}, 'not JSON', [{'author': ''}], {'activities': [{}]}]:
    try:
        source_rows(payload)
    except ValueError:
        continue
    raise AssertionError('An invalid source was accepted')
"""
        with tempfile.TemporaryDirectory() as folder:
            env = dict(PATH=os.environ["PATH"], HOME=folder, CONSTELLATION_HOSTED="0",
                       CONSTELLATION_STATE_DIR=folder, PYTHONDONTWRITEBYTECODE="1")
            subprocess.run([sys.executable, "-B", "-c", program], cwd=Path(__file__).resolve().parents[1],
                           check=True, env=env, timeout=30)
