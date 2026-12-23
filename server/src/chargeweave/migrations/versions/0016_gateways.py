"""Several gateways, and noticing when one is gone."""

from alembic import op

revision = "0016"
down_revision = "0015"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE gateways (
            id uuid PRIMARY KEY,
            seen_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON gateways TO chargeweave_app")
    op.execute("ALTER TABLE stations ADD COLUMN gateway_id uuid")
    op.execute("""
        CREATE INDEX stations_gateway_id_idx ON stations (gateway_id) WHERE gateway_id IS NOT NULL
    """)
    # Of all organisations, so the server's own login can't do it.
    op.execute("""
        CREATE FUNCTION let_go_of_gateway(gone uuid, last_seen timestamptz)
        RETURNS TABLE (organisation_id uuid, station_id uuid)
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            WITH gateway AS (
                -- Not if it is back.
                DELETE FROM public.gateways WHERE id = gone AND seen_at = last_seen RETURNING id
            ), held AS (
                SELECT s.id FROM public.stations s JOIN gateway g ON s.gateway_id = g.id
                -- In the same order as elsewhere, so that nobody blocks each other.
                ORDER BY s.id FOR NO KEY UPDATE OF s
            )
            UPDATE public.stations s SET connection_id = NULL, gateway_id = NULL
            FROM held WHERE s.id = held.id
            RETURNING s.organisation_id, s.id;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION let_go_of_gateway FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION let_go_of_gateway TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION let_go_of_gateway")
    op.execute("ALTER TABLE stations DROP COLUMN gateway_id")
    op.execute("DROP TABLE gateways")
