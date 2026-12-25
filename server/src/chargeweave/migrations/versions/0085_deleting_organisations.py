"""Organisations can be deleted. Their books stay for as long as businesses have to keep them."""

from alembic import op

revision = "0085"
down_revision = "0084"


def upgrade() -> None:
    op.execute("""
        ALTER TABLE organisations
        ADD deleted_at timestamptz,
        ADD emptied_at timestamptz,
        ADD CONSTRAINT organisations_emptied_check
            CHECK (emptied_at IS NULL OR deleted_at IS NOT NULL)
    """)
    # At once: nobody gets in any more, and nobody else hears of it or finds it.
    op.execute("""
        CREATE FUNCTION delete_organisation(gone uuid) RETURNS void
        LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            UPDATE public.organisations
            SET deleted_at = now(), roaming_country = NULL, roaming_party = NULL
            WHERE id = gone AND deleted_at IS NULL;
            UPDATE public.sites SET guest_reserve = NULL, roaming_address = NULL
            WHERE organisation_id = gone;
            DELETE FROM public.webhooks WHERE organisation_id = gone;
            DELETE FROM public.scim_tokens WHERE organisation_id = gone;
            DELETE FROM public.identity_providers WHERE organisation_id = gone;
            DELETE FROM public.organisation_domains WHERE organisation_id = gone;
            DELETE FROM public.invitations WHERE organisation_id = gone;
            -- API keys are users without an address.
            DELETE FROM public.users WHERE email IS NULL
                AND id IN (SELECT user_id FROM public.api_keys WHERE organisation_id = gone);
            DELETE FROM public.memberships WHERE organisation_id = gone;
        END
    """)
    # Later, because it can take a while. Everything that belongs to an organisation points at it,
    # or at something that does.
    op.execute("""
        CREATE FUNCTION empty_deleted_organisations() RETURNS integer
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            gone uuid;
            emptied integer := 0;
            found record;
        BEGIN
            FOR gone IN
                SELECT id FROM public.organisations
                WHERE deleted_at IS NOT NULL AND emptied_at IS NULL
                FOR UPDATE SKIP LOCKED
            LOOP
                -- API keys that were deleted before. Only the log still names them.
                DELETE FROM public.users u WHERE u.email IS NULL AND EXISTS (
                    SELECT FROM public.audit_log a
                    WHERE a.organisation_id = gone AND a.actor_id = u.id
                );
                -- What others point at without going along with it, in the order that works.
                DELETE FROM public.stations WHERE organisation_id = gone;
                DELETE FROM public.circuits WHERE organisation_id = gone;
                DELETE FROM public.sites WHERE organisation_id = gone;
                FOR found IN
                    SELECT conrelid::regclass AS name FROM pg_constraint
                    WHERE contype = 'f' AND confrelid = 'public.organisations'::regclass
                        AND conrelid <> ALL (ARRAY[
                            'public.ledger_transactions', 'public.statements', 'public.payments',
                            'public.invoices', 'public.invoice_details', 'public.logos'
                        ]::regclass[])
                LOOP
                    EXECUTE format('DELETE FROM %s WHERE organisation_id = $1', found.name)
                    USING gone;
                END LOOP;
                -- Payments that came to nothing are no books.
                DELETE FROM public.payments p WHERE p.organisation_id = gone AND p.captured = 0
                    AND NOT EXISTS (SELECT FROM public.provider_entries e
                        WHERE e.organisation_id = gone AND e.payment_id = p.id);
                UPDATE public.organisations SET emptied_at = now() WHERE id = gone;
                -- Without books, nothing at all stays.
                DELETE FROM public.organisations o WHERE o.id = gone
                    AND NOT EXISTS (
                        SELECT FROM public.ledger_transactions l WHERE l.organisation_id = o.id
                    )
                    AND NOT EXISTS (SELECT FROM public.payments p WHERE p.organisation_id = o.id)
                    AND NOT EXISTS (SELECT FROM public.invoices i WHERE i.organisation_id = o.id);
                emptied := emptied + 1;
            END LOOP;
            DELETE FROM public.organisations
            WHERE emptied_at IS NOT NULL
                AND deleted_at < date_trunc('year', now()) - interval '10 years';
            RETURN emptied;
        END $$
    """)
    for function in ("delete_organisation(uuid)", "empty_deleted_organisations()"):
        op.execute(f"REVOKE EXECUTE ON FUNCTION {function} FROM PUBLIC")
        op.execute(f"GRANT EXECUTE ON FUNCTION {function} TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION empty_deleted_organisations")
    op.execute("DROP FUNCTION delete_organisation")
    op.execute("ALTER TABLE organisations DROP emptied_at, DROP deleted_at")
