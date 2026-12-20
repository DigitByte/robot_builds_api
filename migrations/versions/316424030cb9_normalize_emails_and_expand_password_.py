"""Normalize emails and expand password storage

Revision ID: 316424030cb9
Revises: 0002
Create Date: 2026-12-20 11:12:57.300106

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "316424030cb9"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    # Use the same Unicode normalization as the API. Never merge accounts.
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, email FROM users")).all()
    emails = [email.strip().lower() for _, email in rows]
    if len(set(emails)) != len(rows) or any(not 1 <= len(e) <= 255 for e in emails):
        raise RuntimeError(
            "Resolve invalid or conflicting email addresses before migrating."
        )
    for (uid, old), new in zip(rows, emails):
        if new != old:
            conn.execute(
                sa.text("UPDATE users SET email=:value WHERE id=:uid"),
                {"value": new, "uid": uid},
            )
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.create_check_constraint("ck_users_role", "role IN ('user','admin')")
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.VARCHAR(length=255),
            type_=sa.String(length=512),
            existing_nullable=False,
        )


def downgrade():
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM users WHERE length(password_hash)>255")
    ):
        raise RuntimeError("Cannot shrink password storage without losing data.")
    with op.batch_alter_table("users", schema=None) as batch_op:
        batch_op.drop_constraint("ck_users_role", type_="check")
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=512),
            type_=sa.VARCHAR(length=255),
            existing_nullable=False,
        )
