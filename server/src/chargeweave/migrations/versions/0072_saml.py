"""Single sign-on with SAML, next to OpenID Connect."""

from alembic import op

revision = "0072"
down_revision = "0071"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE identity_providers
            ADD COLUMN kind text NOT NULL DEFAULT 'oidc',
            ADD COLUMN metadata_url text,
            ADD COLUMN metadata_text text,
            ALTER COLUMN client_id DROP NOT NULL,
            ALTER COLUMN client_secret DROP NOT NULL,
            ADD CONSTRAINT identity_providers_kind_check CHECK (CASE kind
                WHEN 'oidc' THEN client_id IS NOT NULL AND client_secret IS NOT NULL
                    AND metadata_url IS NULL AND metadata_text IS NULL
                WHEN 'saml' THEN client_id IS NULL AND client_secret IS NULL
                    AND num_nonnulls(metadata_url, metadata_text) = 1
                ELSE false
            END)
    """)
    op.execute("ALTER TABLE identity_providers ALTER COLUMN kind DROP DEFAULT")
    op.execute("""
        ALTER TABLE sso_sign_ins
            ALTER COLUMN verifier DROP NOT NULL,
            ADD COLUMN code_hash bytea,
            ADD COLUMN claims jsonb,
            ADD CONSTRAINT sso_sign_ins_claims_check
                CHECK ((code_hash IS NULL) = (claims IS NULL))
    """)
    op.execute("GRANT UPDATE (code_hash, claims) ON sso_sign_ins TO chargeweave_app")


def downgrade() -> None:
    op.execute("REVOKE UPDATE (code_hash, claims) ON sso_sign_ins FROM chargeweave_app")
    op.execute("DELETE FROM sso_sign_ins WHERE verifier IS NULL")
    op.execute("""
        ALTER TABLE sso_sign_ins
            DROP COLUMN code_hash,
            DROP COLUMN claims,
            ALTER COLUMN verifier SET NOT NULL
    """)
    # Their people need a password again, as when an owner ends it.
    op.execute("""
        UPDATE organisations SET sso_required = false
        WHERE id IN (SELECT organisation_id FROM identity_providers WHERE kind = 'saml')
    """)
    op.execute("""
        DELETE FROM sessions WHERE sso_organisation_id IN
            (SELECT organisation_id FROM identity_providers WHERE kind = 'saml')
    """)
    op.execute("""
        DELETE FROM identities WHERE organisation_id IN
            (SELECT organisation_id FROM identity_providers WHERE kind = 'saml')
    """)
    op.execute("DELETE FROM identity_providers WHERE kind = 'saml'")
    op.execute("""
        ALTER TABLE identity_providers
            DROP COLUMN kind,
            DROP COLUMN metadata_url,
            DROP COLUMN metadata_text,
            ALTER COLUMN client_id SET NOT NULL,
            ALTER COLUMN client_secret SET NOT NULL
    """)
