"""Guests charge without an account: they pay at the charging point."""

from alembic import op

revision = "0039"
down_revision = "0038"


def upgrade() -> None:
    # What the QR codes at a station say. Random, so that nobody can go through them all.
    op.execute("""
        ALTER TABLE stations ADD COLUMN guest_code text NOT NULL UNIQUE
            DEFAULT substr(replace(gen_random_uuid()::text, '-', ''), 1, 10)
    """)
    # In whole euros, or whatever the prices are in.
    op.execute("""
        ALTER TABLE sites ADD COLUMN guest_reserve integer
            CHECK (guest_reserve BETWEEN 20 AND 5000)
    """)
    op.execute("""
        ALTER TABLE payments
            ADD COLUMN token_hash bytea NOT NULL UNIQUE,
            ADD COLUMN reserved_at timestamptz,
            ADD COLUMN command_id uuid,
            ADD COLUMN stop_wanted boolean NOT NULL DEFAULT false,
            ADD COLUMN stop_sent_at timestamptz,
            ADD COLUMN told boolean NOT NULL DEFAULT false
    """)
    op.execute("""
        CREATE INDEX payments_command_id_idx ON payments (organisation_id, command_id)
        WHERE command_id IS NOT NULL
    """)
    op.execute("""
        CREATE INDEX payments_reserved_idx ON payments (organisation_id, station_id)
        WHERE state = 'reserved'
    """)
    op.execute("DROP FUNCTION look_at_payment")
    _look_at_payment("look_at = now(), tries = 0, told = true")
    # Whoever knows the code or the token may see what it stands for, in whatever organisation.
    op.execute("""
        CREATE FUNCTION find_guest_station(code text)
        RETURNS TABLE (organisation_id uuid, station_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT stations.organisation_id, stations.id FROM public.stations
            WHERE guest_code = code;
        END
    """)
    op.execute("""
        CREATE FUNCTION find_guest_payment(token bytea)
        RETURNS TABLE (organisation_id uuid, payment_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT payments.organisation_id, payments.id FROM public.payments
            WHERE token_hash = token;
        END
    """)
    for function in ("find_guest_station", "find_guest_payment"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def _look_at_payment(change: str) -> None:
    op.execute(f"""
        CREATE FUNCTION look_at_payment(which uuid) RETURNS void
        LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            UPDATE public.payments SET {change}
            WHERE id = which AND state IN ('open', 'reserved') AND NOT EXISTS (
                SELECT FROM public.payment_orders
                WHERE payment_id = payments.id AND done_at IS NULL
            );
        END
    """)  # noqa: S608
    op.execute("REVOKE EXECUTE ON FUNCTION look_at_payment FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION look_at_payment TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION find_guest_payment")
    op.execute("DROP FUNCTION find_guest_station")
    op.execute("DROP FUNCTION look_at_payment")
    _look_at_payment("look_at = now(), tries = 0")
    op.execute("""
        ALTER TABLE payments
            DROP COLUMN token_hash,
            DROP COLUMN reserved_at,
            DROP COLUMN command_id,
            DROP COLUMN stop_wanted,
            DROP COLUMN stop_sent_at,
            DROP COLUMN told
    """)
    op.execute("ALTER TABLE sites DROP COLUMN guest_reserve")
    op.execute("ALTER TABLE stations DROP COLUMN guest_code")
