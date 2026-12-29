"""remember the day of month for repeating reminders

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("reminders", sa.Column("repeat_day", sa.SmallInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("reminders", "repeat_day")
