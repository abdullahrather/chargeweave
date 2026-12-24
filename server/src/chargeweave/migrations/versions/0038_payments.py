"""Payments of guests: what is reserved on their card, taken and given back."""

from alembic import op

revision = "0038"
down_revision = "0037"


def upgrade() -> None:
    # Like the ledger, it names places and sessions without pointing at them, because it stays
    # when they are deleted.
    op.execute("""
        CREATE TABLE payments (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now(),
            site_id uuid NOT NULL,
            site text NOT NULL,
            station_id uuid NOT NULL,
            station text NOT NULL,
            evse integer NOT NULL,
            currency text NOT NULL,
            reserved bigint NOT NULL CHECK (reserved > 0),
            expires_at timestamptz NOT NULL,
            state text NOT NULL DEFAULT 'open' CHECK (
                state IN ('open', 'expired', 'reserved', 'released', 'captured', 'failed')
            ),
            reference text UNIQUE,
            session_id uuid,
            captured bigint NOT NULL DEFAULT 0 CHECK (captured BETWEEN 0 AND reserved),
            refunded bigint NOT NULL DEFAULT 0 CHECK (refunded BETWEEN 0 AND captured),
            fee bigint NOT NULL DEFAULT 0 CHECK (fee >= 0),
            problem text,
            look_at timestamptz,
            tries integer NOT NULL DEFAULT 0,
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, session_id)
        )
    """)
    op.execute("CREATE INDEX payments_look_at_idx ON payments (look_at) WHERE look_at IS NOT NULL")
    op.execute("""
        CREATE TABLE payment_orders (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            payment_id uuid NOT NULL,
            kind text NOT NULL CHECK (kind IN ('capture', 'release', 'refund')),
            amount bigint NOT NULL CHECK (amount > 0),
            ordered_at timestamptz NOT NULL DEFAULT now(),
            done_at timestamptz,
            refused text,
            UNIQUE (organisation_id, id),
            FOREIGN KEY (organisation_id, payment_id)
                REFERENCES payments (organisation_id, id) ON DELETE CASCADE
        )
    """)
    # One after the other.
    op.execute("""
        CREATE UNIQUE INDEX payment_orders_not_done_idx
        ON payment_orders (organisation_id, payment_id) WHERE done_at IS NULL
    """)
    op.execute("CREATE INDEX ON payment_orders (organisation_id, payment_id, id)")
    for table in ("payments", "payment_orders"):
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO chargeweave_app")
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    # Of all organisations, so the server's own login can't look for itself.
    op.execute("""
        CREATE FUNCTION payments_due(most integer)
        RETURNS TABLE (organisation_id uuid, payment_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT payments.organisation_id, payments.id
            FROM public.payments
            WHERE look_at <= now() ORDER BY look_at LIMIT most;
        END
    """)
    # When Stripe tells of something. While an order is under way, that is looked at anyway.
    op.execute("""
        CREATE FUNCTION look_at_payment(which uuid) RETURNS void
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            UPDATE public.payments SET look_at = now(), tries = 0
            WHERE id = which AND state IN ('open', 'reserved') AND NOT EXISTS (
                SELECT FROM public.payment_orders
                WHERE payment_id = payments.id AND done_at IS NULL
            );
        END
    """)
    for function in ("payments_due", "look_at_payment"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")

    # A booking is either of a session's cost or of money that moved.
    op.execute("""
        ALTER TABLE ledger_transactions
            ALTER COLUMN cost_id DROP NOT NULL,
            ADD COLUMN order_id uuid,
            ADD CONSTRAINT ledger_transactions_of_check
                CHECK (num_nonnulls(cost_id, order_id) = 1)
    """)
    op.execute("""
        CREATE UNIQUE INDEX ledger_transactions_order_id_idx
        ON ledger_transactions (organisation_id, order_id) WHERE order_id IS NOT NULL
    """)
    _accounts("'drivers', 'revenue', 'tax', 'provider', 'fees'")


def _accounts(names: str) -> None:
    op.execute(f"""
        ALTER TABLE ledger_entries
            DROP CONSTRAINT ledger_entries_account_check,
            ADD CONSTRAINT ledger_entries_account_check CHECK (account IN ({names}))
    """)


def downgrade() -> None:
    op.execute("DELETE FROM ledger_transactions WHERE order_id IS NOT NULL")
    _accounts("'drivers', 'revenue', 'tax'")
    op.execute("""
        ALTER TABLE ledger_transactions
            DROP COLUMN order_id,
            ALTER COLUMN cost_id SET NOT NULL
    """)
    op.execute("DROP FUNCTION look_at_payment")
    op.execute("DROP FUNCTION payments_due")
    op.execute("DROP TABLE payment_orders")
    op.execute("DROP TABLE payments")
