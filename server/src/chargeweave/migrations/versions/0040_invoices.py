"""Guests get an invoice for what they paid."""

from alembic import op

revision = "0040"
down_revision = "0039"


def upgrade() -> None:
    # Who the invoices are from, and the number of the next one.
    op.execute("""
        CREATE TABLE invoice_details (
            organisation_id uuid PRIMARY KEY REFERENCES organisations ON DELETE CASCADE,
            name text NOT NULL,
            address text NOT NULL,
            tax_number text NOT NULL,
            prefix text NOT NULL,
            next_number integer NOT NULL DEFAULT 1
        )
    """)
    # Like the ledger, they name what they are about without pointing at it.
    op.execute("""
        CREATE TABLE invoices (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            number text NOT NULL,
            payment_id uuid NOT NULL,
            cancels uuid,
            issued_at timestamptz NOT NULL DEFAULT now(),
            currency text NOT NULL,
            total bigint NOT NULL CHECK (total <> 0),
            tax bigint NOT NULL,
            content jsonb NOT NULL,
            UNIQUE (organisation_id, id),
            UNIQUE (organisation_id, number),
            UNIQUE (organisation_id, cancels),
            CHECK ((cancels IS NULL) = (total > 0)),
            FOREIGN KEY (organisation_id, cancels)
                REFERENCES invoices (organisation_id, id) DEFERRABLE INITIALLY DEFERRED
        )
    """)
    op.execute("CREATE INDEX ON invoices (organisation_id, payment_id, id)")
    op.execute("GRANT SELECT, INSERT, UPDATE ON invoice_details TO chargeweave_app")
    # They are never changed or deleted, only cancelled by another one.
    op.execute("GRANT SELECT, INSERT ON invoices TO chargeweave_app")
    for table in ("invoice_details", "invoices"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)
    op.execute("""
        ALTER TABLE payments
            ADD COLUMN language text NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'de')),
            ADD COLUMN bill_to text
    """)
    # From now on guests can only pay if it is known who the invoice is from.
    op.execute("UPDATE sites SET guest_reserve = NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE payments DROP COLUMN language, DROP COLUMN bill_to")
    op.execute("DROP TABLE invoices")
    op.execute("DROP TABLE invoice_details")
