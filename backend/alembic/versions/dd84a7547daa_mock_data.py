"""mock data

Revision ID: dd84a7547daa
Revises: d7a20f1c3708
Create Date: 2026-02-27 14:51:23.083546

"""
from typing import Sequence, Union
import datetime

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text


# revision identifiers, used by Alembic.
revision: str = 'dd84a7547daa'
down_revision: Union[str, Sequence[str], None] = 'd7a20f1c3708'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Populate database with mock data."""
    users_table = sa.table(
        "users",
        sa.column("id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("email", sa.String),
        sa.column("is_verified_author", sa.Boolean),
        sa.column("registered_at", sa.DateTime(timezone=True)),
    )
    news_table = sa.table(
        "news",
        sa.column("id", sa.Integer),
        sa.column("title", sa.String),
        sa.column("content", sa.JSON),
        sa.column("author_id", sa.Integer),
        sa.column("published_at", sa.DateTime(timezone=True)),
    )
    
    op.bulk_insert(
        users_table,
        [
            {
                "name": "Verified Author",
                "email": "author@example.com",
                "is_verified_author": True,
                "registered_at": datetime.datetime.now(datetime.timezone.utc),
            },
            {
                "name": "Regular User",
                "email": "user@example.com",
                "is_verified_author": False,
                "registered_at": datetime.datetime.now(datetime.timezone.utc),
            },
        ],
    )
    conn = op.get_bind()
    result = conn.execute(text("SELECT id FROM users WHERE email = 'author@example.com'"))
    author_id = result.scalar()
    
    op.bulk_insert(
        news_table,
        [
            {
                "title": "FastAPI is Awesome!",
                "content": {"text": "Here is a detailed article about FastAPI."},
                "author_id": author_id,
                "published_at": datetime.datetime.now(datetime.timezone.utc),
            }
        ],
    )


def downgrade() -> None:
    """Clean up mock data."""
    op.execute("DELETE FROM news")
    op.execute("DELETE FROM users")