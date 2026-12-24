"""Foundation baseline migration (alembic_version initialization).

Revision ID: 0001_foundation_baseline
Revises: None
Create Date: 2026-12-12
"""

from collections.abc import Sequence

revision: str = "0001_foundation_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Establish baseline Alembic tracking before domain tables in Phase 3+."""
    pass


def downgrade() -> None:
    """Revert baseline revision."""
    pass
