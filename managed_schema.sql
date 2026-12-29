-- Run via psql -X -v ON_ERROR_STOP=1 -v app_role=... -v owner_role=...
-- from the designated database operator. The runtime has no DDL or access-management grant.
BEGIN;
SET LOCAL ROLE :"owner_role";
CREATE SCHEMA IF NOT EXISTS constellation;
REVOKE ALL ON SCHEMA constellation FROM PUBLIC, :"app_role";
GRANT USAGE ON SCHEMA constellation TO :"app_role";
SET LOCAL search_path TO constellation;

CREATE TABLE IF NOT EXISTS tenant_memberships (
    subject_key text NOT NULL CHECK (subject_key ~ '^[0-9a-f]{64}$'),
    tenant text NOT NULL CHECK (tenant ~ '^[A-Za-z0-9_.:@-]{1,200}$'),
    valid_until timestamptz, revoked_at timestamptz,
    PRIMARY KEY (subject_key, tenant)
);
CREATE TABLE IF NOT EXISTS constellation_hosted_sources (
    scope text PRIMARY KEY, tenant_id text NOT NULL, subject text NOT NULL,
    mode text NOT NULL, location text NOT NULL, root_path text NOT NULL,
    payload jsonb NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS constellation_hosted_tenant ON constellation_hosted_sources(tenant_id,subject);
REVOKE ALL ON tenant_memberships, constellation_hosted_sources FROM PUBLIC, :"app_role";
GRANT SELECT ON tenant_memberships TO :"app_role";
GRANT SELECT, INSERT, UPDATE ON constellation_hosted_sources TO :"app_role";

-- Recheck membership on each read and write, including the final upload statement.
ALTER TABLE constellation_hosted_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE constellation_hosted_sources FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS private_snapshot ON constellation_hosted_sources;
CREATE POLICY private_snapshot ON constellation_hosted_sources TO :"app_role"
USING (
    scope = current_setting('constellation.scope', true)
    AND tenant_id = current_setting('constellation.tenant', true)
    AND subject = current_setting('constellation.subject', true)
    AND tenant_id = (
        SELECT CASE WHEN count(*)=1 THEN min(tenant) END
        FROM tenant_memberships
        WHERE subject_key=current_setting('constellation.subject_key', true)
          AND revoked_at IS NULL AND (valid_until IS NULL OR valid_until>statement_timestamp())
    )
);
RESET ROLE;
ALTER ROLE :"app_role" SET search_path TO constellation;
COMMIT;
