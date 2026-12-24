"""Owners of sites get a share of what their site earns, settled once a month is over."""

from alembic import op

revision = "0041"
down_revision = "0040"


def upgrade() -> None:
    # What was agreed. It names the site without pointing at it, because the last month of a site
    # that was deleted is still to be settled.
    op.execute("""
        CREATE TABLE agreements (
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            site_id uuid PRIMARY KEY,
            name text NOT NULL,
            address text NOT NULL,
            percent numeric NOT NULL CHECK (percent BETWEEN 0 AND 100),
            per_kwh numeric NOT NULL CHECK (per_kwh >= 0),
            next_month text NOT NULL,
            CHECK (percent > 0 OR per_kwh > 0)
        )
    """)
    op.execute("CREATE INDEX ON agreements (organisation_id)")
    op.execute("""
        CREATE TABLE statements (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now(),
            site_id uuid NOT NULL,
            site text NOT NULL,
            month text NOT NULL,
            currency text NOT NULL,
            sessions integer NOT NULL,
            kwh numeric NOT NULL,
            revenue bigint NOT NULL,
            amount bigint NOT NULL,
            content jsonb NOT NULL,
            UNIQUE (organisation_id, site_id, month, currency)
        )
    """)
    op.execute("CREATE INDEX ON statements (organisation_id, id)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON agreements TO chargeweave_app")
    # What was settled stays. Corrections are in the next one.
    op.execute("GRANT SELECT, INSERT ON statements TO chargeweave_app")
    for table in ("agreements", "statements"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    # An hour later, so that whatever was being booked at midnight is there.
    op.execute("""
        CREATE FUNCTION settlements_due()
        RETURNS TABLE (organisation_id uuid, site_id uuid, last_month text)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT agreements.organisation_id, agreements.site_id, over.month
            FROM public.agreements, (
                SELECT to_char(
                    (now() - interval '1 hour') AT TIME ZONE 'Europe/Berlin' - interval '1 month',
                    'YYYY-MM'
                ) AS month
            ) AS over
            WHERE next_month <= over.month;
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION settlements_due FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION settlements_due TO chargeweave_app")

    # What was charged, also if it had no price. It stays in the ledger when a session is deleted.
    op.execute("ALTER TABLE session_costs ADD COLUMN kwh numeric")
    op.execute("""
        UPDATE session_costs SET kwh = greatest(meter_wh - meter_start_wh, 0) / 1000
        FROM charging_sessions WHERE charging_sessions.id = session_id
    """)
    # A settlement has no session.
    op.execute("""
        ALTER TABLE ledger_transactions
            ALTER COLUMN session_id DROP NOT NULL,
            ALTER COLUMN station DROP NOT NULL,
            ADD COLUMN kwh numeric,
            ADD COLUMN statement_id uuid,
            DROP CONSTRAINT ledger_transactions_of_check,
            ADD CONSTRAINT ledger_transactions_of_check
                CHECK (num_nonnulls(cost_id, order_id, statement_id) = 1),
            ADD CONSTRAINT ledger_transactions_session_check
                CHECK (statement_id IS NOT NULL OR num_nonnulls(session_id, station) = 2)
    """)
    op.execute("""
        CREATE UNIQUE INDEX ledger_transactions_statement_id_idx
        ON ledger_transactions (organisation_id, statement_id) WHERE statement_id IS NOT NULL
    """)
    op.execute("ALTER TABLE ledger_transactions DISABLE TRIGGER refuse_change")
    op.execute("""
        UPDATE ledger_transactions SET kwh = session_costs.kwh
        FROM session_costs WHERE session_costs.id = cost_id
    """)
    op.execute("ALTER TABLE ledger_transactions ENABLE TRIGGER refuse_change")
    _accounts("'drivers', 'revenue', 'tax', 'provider', 'fees', 'shares', 'owners'")


def _accounts(names: str) -> None:
    op.execute(f"""
        ALTER TABLE ledger_entries
            DROP CONSTRAINT ledger_entries_account_check,
            ADD CONSTRAINT ledger_entries_account_check CHECK (account IN ({names}))
    """)


def downgrade() -> None:
    op.execute("DELETE FROM ledger_transactions WHERE statement_id IS NOT NULL")
    _accounts("'drivers', 'revenue', 'tax', 'provider', 'fees'")
    op.execute("""
        ALTER TABLE ledger_transactions
            DROP COLUMN statement_id,
            DROP COLUMN kwh,
            ADD CONSTRAINT ledger_transactions_of_check
                CHECK (num_nonnulls(cost_id, order_id) = 1),
            ALTER COLUMN session_id SET NOT NULL,
            ALTER COLUMN station SET NOT NULL
    """)
    op.execute("ALTER TABLE session_costs DROP COLUMN kwh")
    op.execute("DROP FUNCTION settlements_due")
    op.execute("DROP TABLE statements")
    op.execute("DROP TABLE agreements")
