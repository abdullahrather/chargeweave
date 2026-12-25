"""When the database was last copied, so that somebody hears of it when it wasn't."""

from alembic import op

revision = "0083"
down_revision = "0082"


def upgrade() -> None:
    # deploy/backup/copy.sh writes it, as the owner of the database.
    op.execute("""
        CREATE TABLE backups (
            id uuid PRIMARY KEY DEFAULT uuidv7(),
            finished_at timestamptz NOT NULL DEFAULT now(),
            bytes bigint NOT NULL
        )
    """)
    op.execute("""
        CREATE FUNCTION backup_measures()
        RETURNS TABLE (backup_age double precision, unsaved_for double precision)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
        BEGIN ATOMIC
            -- Neither is known where nobody makes any.
            SELECT
                (SELECT extract(epoch FROM now() - max(finished_at)) FROM public.backups),
                (SELECT coalesce(extract(epoch FROM now() - inactive_since), 0)
                    FROM pg_replication_slots WHERE slot_name = 'archive');
        END
    """)
    op.execute("REVOKE EXECUTE ON FUNCTION backup_measures FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION backup_measures TO chargeweave_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION backup_measures")
    op.execute("DROP TABLE backups")
