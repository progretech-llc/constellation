#!/usr/bin/env python3
"""Create the tenant-scoped snapshot table on the designated shared PostgreSQL."""
import os
import psycopg

SCHEMA = """CREATE TABLE IF NOT EXISTS constellation_hosted_sources(
 scope text PRIMARY KEY, tenant_id text NOT NULL, subject text NOT NULL,
 mode text NOT NULL, location text NOT NULL, root_path text NOT NULL,
 payload jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now());
CREATE INDEX IF NOT EXISTS constellation_hosted_tenant ON constellation_hosted_sources(tenant_id,subject);"""

dsn = os.environ.get('CONSTELLATION_DATABASE_URL')
if not dsn:
    raise SystemExit('CONSTELLATION_DATABASE_URL is required')
with psycopg.connect(dsn, connect_timeout=5) as db:
    db.execute(SCHEMA)
print('Constellation hosted source table ready')
