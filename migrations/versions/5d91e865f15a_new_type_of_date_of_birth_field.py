"""New type of date_of_birth field

Revision ID: 5d91e865f15a
Revises: 6da57da20c3d
Create Date: 2026-10-14 16:22:19.194529

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5d91e865f15a'
down_revision: Union[str, Sequence[str], None] = '6da57da20c3d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Сначала нормализуем данные: пустые строки и невалидные значения -> NULL
    op.execute("""
        UPDATE biographies
        SET date_of_birth = NULL
        WHERE date_of_birth IS NOT NULL
          AND date_of_birth !~ '^\\d{4}-\\d{2}-\\d{2}$'
    """)

    op.alter_column(
        'biographies',
        'date_of_birth',
        existing_type=sa.VARCHAR(length=250),
        type_=sa.Date(),
        existing_nullable=True,
        postgresql_using='date_of_birth::date',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column(
        'biographies',
        'date_of_birth',
        existing_type=sa.Date(),
        type_=sa.VARCHAR(length=250),
        existing_nullable=True,
        postgresql_using='date_of_birth::text',
    )