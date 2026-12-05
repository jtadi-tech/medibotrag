"""Role-to-collection grant associations for RBAC.

Revision ID: 20241205_0004
Revises: 20241205_0003
Create Date: 2025-12-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20241205_0004"
down_revision: Union[str, Sequence[str], None] = "20241205_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "role_collection_grants",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("collection", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "role",
            "collection",
            name="uq_role_collection_grants_role_collection",
        ),
    )
    op.create_index(
        "ix_role_collection_grants_role",
        "role_collection_grants",
        ["role"],
        unique=False,
    )
    op.create_index(
        "ix_role_collection_grants_collection",
        "role_collection_grants",
        ["collection"],
        unique=False,
    )

    # Seed defaults in application layer via ensure_default_grants after upgrade.


def downgrade() -> None:
    op.drop_index("ix_role_collection_grants_collection", table_name="role_collection_grants")
    op.drop_index("ix_role_collection_grants_role", table_name="role_collection_grants")
    op.drop_table("role_collection_grants")