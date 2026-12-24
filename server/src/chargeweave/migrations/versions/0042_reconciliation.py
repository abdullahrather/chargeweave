"""What Stripe itself says it has booked, to compare the ledger with."""

from alembic import op

revision = "0042"
down_revision = "0041"


def upgrade() -> None:
    op.execute("""
        CREATE TABLE provider_entries (
            id text PRIMARY KEY,
            organisation_id uuid NOT NULL,
            payment_id uuid NOT NULL,
            happened_at timestamptz NOT NULL,
            kind text NOT NULL,
            amount bigint NOT NULL,
            fee bigint NOT NULL,
            FOREIGN KEY (organisation_id, payment_id)
                REFERENCES payments (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON provider_entries (organisation_id, payment_id)")
    # Only the function below writes into it.
    op.execute("GRANT SELECT ON provider_entries TO chargeweave_app")
    op.execute("ALTER TABLE provider_entries ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY same_organisation ON provider_entries
        USING (organisation_id = (SELECT asking_organisation()))
    """)
    # Stripe's list is of all organisations. Returns whether there is such a payment.
    op.execute("""
        CREATE FUNCTION keep_provider_entry(
            entry text, payment uuid, at timestamptz, what text, cents bigint, kept bigint
        ) RETURNS boolean
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            INSERT INTO public.provider_entries
            SELECT entry, organisation_id, id, at, what, cents, kept
            FROM public.payments WHERE id = payment
            ON CONFLICT DO NOTHING;
            SELECT EXISTS (SELECT FROM public.payments WHERE id = payment);
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION keep_provider_entry FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION keep_provider_entry TO chargeweave_app")

    # How far Stripe's list was read. There is one row.
    op.execute("""
        CREATE TABLE provider_reading (
            single boolean PRIMARY KEY DEFAULT true CHECK (single),
            read_until timestamptz NOT NULL,
            next_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        INSERT INTO provider_reading (read_until)
        SELECT coalesce(min(created_at), now()) FROM payments
    """)
    op.execute("GRANT SELECT, UPDATE ON provider_reading TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP TABLE provider_reading")
    op.execute("DROP FUNCTION keep_provider_entry")
    op.execute("DROP TABLE provider_entries")
