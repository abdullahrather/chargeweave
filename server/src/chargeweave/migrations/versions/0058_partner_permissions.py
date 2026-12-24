"""Which drivers of partners were allowed to charge, and why."""

from alembic import op

revision = "0058"
down_revision = "0057"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE partner_permissions (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            partner_id uuid,
            station_id uuid NOT NULL,
            country_code text NOT NULL,
            party_id text NOT NULL,
            type text NOT NULL,
            uid text NOT NULL,
            contract_id text NOT NULL,
            method text NOT NULL,
            reference text,
            place jsonb NOT NULL,
            given_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (organisation_id, id),
            FOREIGN KEY (organisation_id, partner_id) REFERENCES partners (organisation_id, id)
                ON DELETE SET NULL (partner_id),
            FOREIGN KEY (organisation_id, station_id) REFERENCES stations (organisation_id, id)
                ON DELETE CASCADE,
            CONSTRAINT partner_permissions_method_check
                CHECK (method IN ('AUTH_REQUEST', 'WHITELIST'))
        )
    """)
    op.execute("""
        CREATE INDEX partner_permissions_station_idx
        ON partner_permissions (organisation_id, station_id, uid, given_at)
    """)
    op.execute("""
        CREATE INDEX partner_permissions_partner_idx
        ON partner_permissions (organisation_id, partner_id)
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON partner_permissions TO chargeweave_app")
    op.execute("ALTER TABLE partner_permissions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON partner_permissions
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    op.execute("""
        ALTER TABLE charging_sessions ADD COLUMN partner_permission_id uuid,
            ADD FOREIGN KEY (organisation_id, partner_permission_id)
                REFERENCES partner_permissions (organisation_id, id)
                ON DELETE SET NULL (partner_permission_id)
    """)
    op.execute("""
        CREATE INDEX charging_sessions_partner_permission_idx
        ON charging_sessions (organisation_id, partner_permission_id)
        WHERE partner_permission_id IS NOT NULL
    """)


def downgrade() -> None:
    op.execute("ALTER TABLE charging_sessions DROP COLUMN partner_permission_id")
    op.execute("DROP TABLE partner_permissions")
