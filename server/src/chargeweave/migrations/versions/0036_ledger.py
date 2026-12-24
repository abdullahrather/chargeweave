"""The ledger: who owes what for which session, in double entry."""

from alembic import op

revision = "0036"
down_revision = "0035"


def upgrade() -> None:
    # It names sessions, sites and stations without pointing at them, because it stays when they
    # are deleted.
    op.execute("""
        CREATE TABLE ledger_transactions (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            booked_at timestamptz NOT NULL DEFAULT now(),
            session_id uuid NOT NULL,
            cost_id uuid NOT NULL,
            charged_at timestamptz NOT NULL,
            site_id uuid NOT NULL,
            site text NOT NULL,
            station text NOT NULL,
            currency text NOT NULL,
            takes_back uuid,
            UNIQUE (organisation_id, id),
            FOREIGN KEY (organisation_id, takes_back)
                REFERENCES ledger_transactions (organisation_id, id)
        )
    """)
    # Each result is booked once and taken back once, whatever crashes or runs twice.
    op.execute("""
        CREATE UNIQUE INDEX ledger_transactions_cost_id_idx
        ON ledger_transactions (organisation_id, cost_id) WHERE takes_back IS NULL
    """)
    op.execute("""
        CREATE UNIQUE INDEX ledger_transactions_takes_back_idx
        ON ledger_transactions (organisation_id, takes_back) WHERE takes_back IS NOT NULL
    """)
    op.execute("CREATE INDEX ON ledger_transactions (organisation_id, session_id, id)")
    op.execute("CREATE INDEX ON ledger_transactions (organisation_id, booked_at)")
    op.execute("""
        CREATE TABLE ledger_entries (
            organisation_id uuid NOT NULL,
            transaction_id uuid NOT NULL,
            account text NOT NULL CHECK (account IN ('drivers', 'revenue', 'tax')),
            amount bigint NOT NULL CHECK (amount <> 0),
            PRIMARY KEY (transaction_id, account),
            FOREIGN KEY (organisation_id, transaction_id)
                REFERENCES ledger_transactions (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON ledger_entries (organisation_id, transaction_id)")
    op.execute("""
        CREATE FUNCTION refuse_change() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            RAISE EXCEPTION 'the ledger is never changed, book the opposite instead';
        END $$
    """)
    # At the end of the database transaction, when all of its entries are there.
    op.execute("""
        CREATE FUNCTION check_balance() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        DECLARE
            booked uuid = CASE TG_TABLE_NAME WHEN 'ledger_entries'
                THEN to_jsonb(NEW) ->> 'transaction_id' ELSE to_jsonb(NEW) ->> 'id' END;
        BEGIN
            IF (SELECT coalesce(sum(amount), 0) <> 0 OR count(*) < 2
                FROM public.ledger_entries WHERE transaction_id = booked) THEN
                RAISE EXCEPTION 'ledger transaction % does not add up to zero', booked;
            END IF;
            RETURN NULL;
        END $$
    """)
    # Nothing is added to a transaction later on.
    op.execute("""
        CREATE FUNCTION only_with_its_transaction() RETURNS trigger
        LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF NOT EXISTS (
                SELECT FROM public.ledger_transactions
                WHERE organisation_id = NEW.organisation_id AND id = NEW.transaction_id
                    AND booked_at = now()
            ) THEN
                RAISE EXCEPTION 'entries are booked together with their transaction';
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER only_with_its_transaction BEFORE INSERT ON ledger_entries
        FOR EACH ROW EXECUTE FUNCTION only_with_its_transaction()
    """)
    for table in ("ledger_transactions", "ledger_entries"):
        op.execute(f"""
            CREATE TRIGGER refuse_change BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION refuse_change()
        """)
        op.execute(f"""
            CREATE CONSTRAINT TRIGGER check_balance AFTER INSERT ON {table}
            DEFERRABLE INITIALLY DEFERRED
            FOR EACH ROW EXECUTE FUNCTION check_balance()
        """)
        op.execute(f"GRANT SELECT, INSERT ON {table} TO chargeweave_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    # What sessions have cost so far gets booked, too.
    op.execute("""
        UPDATE charging_sessions SET cost_due = true
        WHERE id IN (SELECT session_id FROM session_costs)
    """)


def downgrade() -> None:
    op.execute("DROP TABLE ledger_entries")
    op.execute("DROP TABLE ledger_transactions")
    op.execute("DROP FUNCTION only_with_its_transaction")
    op.execute("DROP FUNCTION check_balance")
    op.execute("DROP FUNCTION refuse_change")
