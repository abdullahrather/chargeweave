"""Accounts can be deleted, and what was about people goes after a while."""

from alembic import op

revision = "0084"
down_revision = "0083"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE organisations
        ADD forget_drivers_after smallint DEFAULT 24
            CONSTRAINT organisations_forget_drivers_after_check
            CHECK (forget_drivers_after BETWEEN 1 AND 120)
    """)
    op.execute("""
        CREATE INDEX charging_sessions_with_driver_idx
        ON charging_sessions (organisation_id, started_at)
        WHERE card_number IS NOT NULL OR vehicle_id IS NOT NULL
    """)
    op.execute("CREATE INDEX audit_log_created_at_idx ON audit_log (created_at)")
    op.execute("CREATE INDEX audit_log_email_idx ON audit_log ((details ->> 'email'))")
    op.execute("CREATE INDEX payments_created_at_idx ON payments (created_at)")
    op.execute("""
        CREATE FUNCTION delete_account(person uuid) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            -- That somebody was invited or left stays in the log, but not who.
            UPDATE public.audit_log SET details = details - 'email'
            WHERE details ->> 'email' = (SELECT email FROM public.users WHERE id = person);
            DELETE FROM public.invitations
            WHERE email = (SELECT email FROM public.users WHERE id = person);
            DELETE FROM public.users WHERE id = person AND email IS NOT NULL;
        END
    """)
    # docs/personal-data.md has all the periods.
    op.execute("""
        CREATE FUNCTION forget_people() RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            UPDATE public.charging_sessions s SET card_number = NULL, vehicle_id = NULL
            FROM public.organisations o
            WHERE o.id = s.organisation_id
                AND s.started_at < now() - make_interval(months => o.forget_drivers_after)
                AND (s.card_number IS NOT NULL OR s.vehicle_id IS NOT NULL)
                AND (s.ended_at IS NOT NULL OR s.abandoned);
            DELETE FROM public.audit_log WHERE created_at < now() - interval '3 years';
            UPDATE public.payments SET phone = NULL
            WHERE phone IS NOT NULL AND look_at IS NULL AND created_at < now() - interval '30 days';
            DELETE FROM public.payments p
            WHERE captured = 0 AND state NOT IN ('reserved', 'captured') AND look_at IS NULL
                AND created_at < now() - interval '90 days'
                AND NOT EXISTS (SELECT FROM public.provider_entries e
                    WHERE e.organisation_id = p.organisation_id AND e.payment_id = p.id);
            -- Ten whole years after the one they are from. An invoice goes with its cancellation.
            WITH gone AS (
                DELETE FROM public.payments p
                WHERE look_at IS NULL AND state <> 'reserved'
                    AND created_at < date_trunc('year', now()) - interval '10 years'
                    AND NOT EXISTS (SELECT FROM public.invoices i
                        WHERE i.organisation_id = p.organisation_id AND i.payment_id = p.id
                            AND i.issued_at >= date_trunc('year', now()) - interval '10 years')
                RETURNING organisation_id, id
            )
            DELETE FROM public.invoices i USING gone
            WHERE i.organisation_id = gone.organisation_id AND i.payment_id = gone.id;
        END
    """)
    for function in ("delete_account(uuid)", "forget_people()"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION forget_people")
    op.execute("DROP FUNCTION delete_account")
    op.execute("DROP INDEX payments_created_at_idx")
    op.execute("DROP INDEX audit_log_email_idx")
    op.execute("DROP INDEX audit_log_created_at_idx")
    op.execute("DROP INDEX charging_sessions_with_driver_idx")
    op.execute("ALTER TABLE organisations DROP forget_drivers_after")
