"""Webhooks: programs of an organisation are told what happens."""

from alembic import op

revision = "0069"
down_revision = "0068"

# The table, what has to happen to a row, and the type of the event.
EVENTS = (
    ("charging_sessions", "INSERT", None, "session.started"),
    ("charging_sessions", "INSERT", "NEW.ended_at IS NOT NULL", "session.ended"),
    (
        "charging_sessions",
        "UPDATE OF ended_at",
        "OLD.ended_at IS NULL AND NEW.ended_at IS NOT NULL",
        "session.ended",
    ),
    ("session_costs", "INSERT", None, "session.billed"),
    ("alarms", "INSERT", None, "alarm.raised"),
    (
        "alarms",
        "UPDATE OF closed_at",
        "OLD.closed_at IS NULL AND NEW.closed_at IS NOT NULL",
        "alarm.closed",
    ),
    ("tickets", "INSERT", None, "ticket.added"),
    ("tickets", "UPDATE", "OLD.* IS DISTINCT FROM NEW.*", "ticket.changed"),
    ("invoices", "INSERT", None, "invoice.issued"),
)


def upgrade() -> None:
    op.execute("""
        CREATE TABLE webhooks (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL REFERENCES organisations ON DELETE CASCADE,
            url text NOT NULL,
            secret bytea NOT NULL,
            events text[] NOT NULL,
            paused text CHECK (paused IN ('person', 'gone', 'failing')),
            created_at timestamptz NOT NULL DEFAULT now(),
            created_by uuid REFERENCES users ON DELETE SET NULL,
            failures integer NOT NULL DEFAULT 0,
            failing_since timestamptz,
            rests_until timestamptz,
            UNIQUE (organisation_id, id)
        )
    """)
    op.execute("CREATE INDEX ON webhooks (created_by)")
    op.execute("""
        CREATE TABLE webhook_deliveries (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            organisation_id uuid NOT NULL,
            webhook_id uuid NOT NULL,
            type text NOT NULL,
            data jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            state text NOT NULL DEFAULT 'waiting'
                CHECK (state IN ('waiting', 'delivered', 'failed')),
            tries integer NOT NULL DEFAULT 0,
            next_at timestamptz NOT NULL DEFAULT now(),
            tried_at timestamptz,
            status integer,
            problem text,
            FOREIGN KEY (organisation_id, webhook_id)
                REFERENCES webhooks (organisation_id, id) ON DELETE CASCADE
        )
    """)
    op.execute("CREATE INDEX ON webhook_deliveries (organisation_id, webhook_id, id)")
    op.execute("""
        CREATE INDEX webhook_deliveries_waiting_idx ON webhook_deliveries (webhook_id, next_at)
        WHERE state = 'waiting'
    """)
    op.execute("CREATE INDEX ON webhook_deliveries (created_at)")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON webhooks TO chargeweave_app")
    op.execute("""
        GRANT SELECT, INSERT, UPDATE (state, tries, next_at, tried_at, status, problem)
        ON webhook_deliveries TO chargeweave_app
    """)
    for table in ("webhooks", "webhook_deliveries"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY same_organisation ON {table}
            USING (organisation_id = (SELECT asking_organisation()))
        """)

    # In the same transaction as what happened, so that nothing is told that didn't happen, and
    # nothing is forgotten. Only ids: the program asks the API for the rest, with a key that says
    # what it may see. A webhook that is being deleted is left out, or what happened would fail.
    op.execute("""
        CREATE FUNCTION tell_webhooks() RETURNS trigger LANGUAGE plpgsql
        SET search_path = pg_catalog, pg_temp AS $$
        BEGIN
            IF current_setting('chargeweave.no_webhooks', true) = 'yes' THEN
                RETURN NULL;
            END IF;
            INSERT INTO public.webhook_deliveries (organisation_id, webhook_id, type, data)
            SELECT NEW.organisation_id, id, TG_ARGV[0], (
                SELECT jsonb_strip_nulls(jsonb_build_object(
                    'organisation_id', NEW.organisation_id,
                    'id', coalesce(it -> 'session_id', it -> 'id'),
                    'site_id', it -> 'site_id',
                    'station_id', it -> 'station_id'
                )) FROM to_jsonb(NEW) AS it
            )
            FROM public.webhooks
            WHERE organisation_id = NEW.organisation_id AND paused IS NULL
                AND TG_ARGV[0] = ANY(events)
            FOR KEY SHARE;
            RETURN NULL;
        END
        $$
    """)
    for number, (table, change, condition, event) in enumerate(EVENTS):
        op.execute(f"""
            CREATE TRIGGER tell_webhooks_{number} AFTER {change} ON {table} FOR EACH ROW
            {f"WHEN ({condition})" if condition else ""}
            EXECUTE FUNCTION tell_webhooks('{event}')
        """)

    # Of all organisations. The server enters each one after that.
    op.execute("""
        CREATE FUNCTION webhooks_to_tell()
        RETURNS TABLE (organisation_id uuid, webhook_id uuid)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            SELECT webhooks.organisation_id, webhooks.id FROM public.webhooks
            WHERE paused IS NULL AND (rests_until IS NULL OR rests_until <= now()) AND EXISTS (
                SELECT FROM public.webhook_deliveries AS delivery
                WHERE delivery.webhook_id = webhooks.id AND state = 'waiting' AND next_at <= now()
            );
        END
    """)
    op.execute("""
        CREATE FUNCTION delete_old_webhook_deliveries() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            DELETE FROM public.webhook_deliveries WHERE created_at < now() - interval '30 days';
        END
    """)
    for function in ("webhooks_to_tell", "delete_old_webhook_deliveries"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION delete_old_webhook_deliveries, webhooks_to_tell")
    for number, (table, *_) in enumerate(EVENTS):
        op.execute(f"DROP TRIGGER tell_webhooks_{number} ON {table}")
    op.execute("DROP FUNCTION tell_webhooks")
    op.execute("DROP TABLE webhook_deliveries, webhooks")
