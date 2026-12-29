"""Private Constellation entry. SecureAuth verifies the account, PostgreSQL assigns access."""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import time

from flask import abort, g, render_template_string, request, session
import psycopg
from psycopg.conninfo import conninfo_to_dict
from werkzeug.wrappers import Response

from secureauth_client import install
from tenant_identity import bind

HOST = "constellation.progretech.com"
ORIGIN = "https://" + HOST
CLIENT = "constellation"
ISSUER = "https://secureauth.progretech.com"
DATABASE = "pt_046_constellation"
PAGE = Path(__file__).with_name("managed-access.html").read_text(encoding="utf-8")
IDENTIFIER = re.compile(r"[A-Za-z0-9_.:@-]{1,200}")


def subject_key(subject):
    return hashlib.sha256((ISSUER + "\0" + subject).encode()).hexdigest()


def _segment(payload):
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def _sign(subject, tenant):
    # The existing consumer uses this issuer and spelling to derive the durable scope.
    claims = dict(iss="progretech", aud=CLIENT, sub=subject, tenant=tenant, exp=int(time.time()) + 45)
    payload = "v1." + _segment(json.dumps(claims, separators=(",", ":")).encode())
    key = os.environ["CONSTELLATION_SIGNED_IDENTITY_SECRET"].encode()
    return payload + "." + _segment(hmac.digest(key, payload.encode(), "sha256"))


def protect_edge(app, peer):
    """Only the identified Caddy peer supplies HTTPS forwarding metadata."""
    address = ipaddress.ip_address(peer)
    if address.version != 4 or not address.is_private or address.is_loopback or address.is_link_local or address.is_unspecified:
        raise RuntimeError("Expected the private application-network proxy address")

    def checked(env, start_response):
        health = env.get("REMOTE_ADDR") == "127.0.0.1" and env.get("PATH_INFO") == "/health" and env.get("REQUEST_METHOD") == "GET"
        if not health and (env.get("REMOTE_ADDR") != str(address) or env.get("HTTP_HOST") != HOST
                           or env.get("HTTP_X_FORWARDED_HOST") != HOST or env.get("HTTP_X_FORWARDED_PROTO") != "https"):
            return Response("Access denied", 403, headers={"Cache-Control": "no-store"})(env, start_response)
        env["HTTP_HOST"] = HOST
        env["wsgi.url_scheme"] = "https"
        for key in tuple(env):
            if key.startswith(("HTTP_X_FORWARDED_", "HTTP_X_PT_", "HTTP_X_CONSTELLATION_")) or key in (
                    "HTTP_FORWARDED", "HTTP_X_REAL_IP", "HTTP_AUTHORIZATION"):
                del env[key]
        return app(env, start_response)

    return checked


def verify_database(conn):
    role = conn.execute("""
        SELECT NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls),
          current_schema() = 'constellation',
          NOT has_schema_privilege('constellation', 'CREATE'),
          NOT has_schema_privilege('public', 'CREATE'),
          NOT has_database_privilege(current_database(), 'CREATE'),
          has_table_privilege('tenant_memberships', 'SELECT'),
          NOT has_table_privilege('tenant_memberships', 'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER'),
          has_table_privilege('constellation_hosted_sources', 'SELECT'),
          has_table_privilege('constellation_hosted_sources', 'INSERT'),
          has_table_privilege('constellation_hosted_sources', 'UPDATE'),
          NOT has_table_privilege('constellation_hosted_sources', 'DELETE,TRUNCATE,TRIGGER'),
          row_security_active('constellation_hosted_sources')
        FROM pg_roles WHERE rolname=current_user
    """).fetchone()
    if not role or not all(role):
        raise RuntimeError("Managed storage requires the restricted workspace role and row policies")


def _lookup(dsn, subject):
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        rows = conn.execute("""
            SELECT tenant FROM constellation.tenant_memberships
            WHERE subject_key=%s AND revoked_at IS NULL
              AND (valid_until IS NULL OR valid_until > statement_timestamp())
            LIMIT 2
        """, (subject_key(subject),)).fetchall()
    if len(rows) != 1 or not IDENTIFIER.fullmatch(rows[0][0]):
        abort(403)
    return rows[0][0]


class Gateway:
    def __init__(self, app, dsn, status_token, peer):
        private = os.environ.get("CONSTELLATION_SIGNED_IDENTITY_SECRET", "")
        if (not app.secret_key or min(map(len, (app.secret_key, private, status_token))) < 32
                or len({app.secret_key, private, status_token}) != 3
                or os.environ.get("CONSTELLATION_IDENTITY_ISSUER", "progretech") != "progretech"):
            raise RuntimeError("Independent signing, status and session credentials required")
        self.dsn = dsn
        app.config.update(PROGRETECH_SECURITY_STATUS_TOKEN=status_token, SESSION_COOKIE_NAME="__Host-constellation",
                          SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_PATH="/", SESSION_COOKIE_DOMAIN=None,
                          SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True)
        self.client = install(app, client_id=CLIENT, origin=ORIGIN, issuer=ISSUER, return_path="/",
                              load_identity_in_context=False)
        app.add_url_rule("/account", "account", self.account)
        app.extensions["constellation_gateway"] = self
        app.wsgi_app = protect_edge(app.wsgi_app, peer)
        for code in (401, 403, 503):
            app.register_error_handler(code, self.denied)
        # Flask finalizers run in reverse. Keep the account form's same-origin
        # referrer policy after the shared Orbit shell has set its defaults.
        app.after_request_funcs[None].insert(0, self.headers)

    @staticmethod
    def headers(response):
        if request.path != "/" and request.path != "/health":
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        if response.headers.get("X-Constellation-Account"):
            response.headers["Referrer-Policy"] = "same-origin"
            response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
            response.headers["Cache-Control"] = "no-store"
        return response

    @staticmethod
    def account(status=200):
        return (render_template_string(PAGE, status=status, signed=bool(session.get("secureauth_identity"))),
                status, {"X-Constellation-Account": "1"})

    def denied(self, error):
        if request.path in ("/", "/settings", "/map", "/account") or request.path.startswith("/account/"):
            return self.account(error.code)
        return {"error": "Workspace access unavailable."}, error.code

    def authorize(self):
        g.identity = None
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("Origin") != ORIGIN:
            abort(403)
        if request.blueprint == "secureauth_client" or request.endpoint == "health":
            return None
        try:
            identity = self.client["identity"]()
            if not identity:
                session.pop("secureauth_identity", None)
                if request.path in ("/", "/account") and request.method in ("GET", "HEAD"):
                    return self.account()
                abort(401)
            subject = identity["sub"]
            if not IDENTIFIER.fullmatch(subject):
                abort(403)
            tenant = _lookup(self.dsn, subject)
        except psycopg.Error:
            abort(503)
        request.environ["HTTP_X_CONSTELLATION_IDENTITY"] = _sign(subject, tenant)
        bind()
        if session.get("workspace") != g.scope:
            session.pop("map_id", None)
            session.pop("csrf", None)
            session["workspace"] = g.scope
            if request.method not in ("GET", "HEAD"):
                abort(403)
        return None

    @staticmethod
    def bind_transaction(conn):
        # Never use connection-global variables. A new connection without context sees no rows.
        conn.execute("""SELECT set_config('constellation.scope', %s, true),
                      set_config('constellation.tenant', %s, true),
                      set_config('constellation.subject', %s, true),
                      set_config('constellation.subject_key', %s, true)""",
                     (g.scope, g.identity["tenant"], g.identity["sub"], subject_key(g.identity["sub"])))


def application():
    """Production entry. No local test identity, database fallback or registration overrides."""
    if (os.environ.get("CONSTELLATION_HOSTED") != "1" or os.environ.get("PT_HOSTED_CLIENT_ID") != CLIENT
            or os.environ.get("PT_HOSTED_GATEWAY") != "secureauth"
            or os.environ.get("CONSTELLATION_STATE_DIR") != "/var/lib/constellation"):
        raise RuntimeError("Explicit Constellation managed service settings required")
    dsn = os.environ.get("CONSTELLATION_DATABASE_URL", "")
    try:
        pg = conninfo_to_dict(dsn)
        host = ipaddress.ip_address(pg["host"])
        if (pg["user"] != DATABASE or pg["dbname"] != DATABASE or pg["port"] != "5432"
                or pg["sslmode"] != "verify-full" or pg["sslrootcert"] != "/run/pt-db-ca.crt"
                or not host.is_private or host.is_loopback or not pg["password"]
                or set(pg) - {"user", "dbname", "port", "host", "password", "sslmode", "sslrootcert", "connect_timeout"}):
            raise ValueError
        with psycopg.connect(dsn, connect_timeout=5) as conn:
            verify_database(conn)
            if not conn.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()").fetchone()[0]:
                raise ValueError
    except (KeyError, ValueError, TypeError, psycopg.Error):
        raise RuntimeError("Verified private database binding required") from None
    from wsgi import app
    Gateway(app, dsn, os.environ.get("PROGRETECH_SECURITY_STATUS_TOKEN", ""), os.environ["PT_HOSTED_PROXY"])
    return app
