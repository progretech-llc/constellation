"""Opt-in signed tenant identity for Constellation source and render scopes."""
import base64
import binascii
import hashlib
import hmac
import json
import os
import re
import time
from flask import abort, g, request


def _decode(value):
    return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


def signed_mode():
    return bool(os.environ.get('CONSTELLATION_SIGNED_IDENTITY_SECRET'))


def bind():
    secret = os.environ.get('CONSTELLATION_SIGNED_IDENTITY_SECRET')
    if not secret:
        g.identity = None
        return
    token = request.headers.get('X-Constellation-Identity', '')
    try:
        version, body, signature = token.split('.')
        if version != 'v1' or len(body) > 2048:
            raise ValueError()
        expected = hmac.new(secret.encode(), ('v1.' + body).encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(_decode(signature), expected):
            raise ValueError()
        claims = json.loads(_decode(body))
        if (not isinstance(claims, dict) or claims.get('iss') != os.environ.get('CONSTELLATION_IDENTITY_ISSUER', 'progretech')
                or claims.get('aud') != 'constellation' or not isinstance(claims.get('exp'), int)
                or not time.time() < claims['exp'] <= time.time() + 3600):
            raise ValueError()
        for field in ('tenant', 'sub'):
            if not isinstance(claims.get(field), str) or not re.fullmatch(r'[A-Za-z0-9_.:@-]{1,200}', claims[field]):
                raise ValueError()
    except (ValueError, TypeError, KeyError, UnicodeError, binascii.Error):
        abort(401)
    g.identity = claims
    g.scope = hashlib.sha256((claims['iss'] + '\0' + claims['tenant'] + '\0' + claims['sub']).encode()).hexdigest()


def require_hosted_configuration():
    if os.environ.get('CONSTELLATION_HOSTED') == '1' and (
            not signed_mode() or len(os.environ.get('CONSTELLATION_SIGNED_IDENTITY_SECRET','')) < 32
            or not os.environ.get('CONSTELLATION_DATABASE_URL')):
        raise RuntimeError('Hosted Constellation requires a strong signed identity secret and shared PostgreSQL')
