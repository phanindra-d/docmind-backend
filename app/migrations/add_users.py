"""
Migration: Add users table and user_id foreign keys.

Run with: python -m app.migrations.add_users
"""

from sqlalchemy import text
from app.models import engine


def upgrade():
    """Add users table and update existing tables."""
    with engine.connect() as conn:
        # Create users table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS users (
                id UUID PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP NOT NULL
            );
        """))

        # Add index
        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);"))

        # Add user_id to chats (if not exists)
        conn.execute(text("""
            ALTER TABLE chats
            ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id) ON DELETE CASCADE;
        """))

        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_chats_user_id ON chats(user_id);"))

        # Add user_id to documents
        conn.execute(text("""
            ALTER TABLE documents
            ADD COLUMN IF NOT EXISTS user_id UUID REFERENCES users(id) ON DELETE CASCADE;
        """))

        conn.execute(text("CREATE INDEX IF NOT EXISTS idx_documents_user_id ON documents(user_id);"))

        conn.commit()
        print("[OK] Migration complete: users table created, user_id foreign keys added")


def downgrade():
    """Rollback migration."""
    with engine.connect() as conn:
        conn.execute(text("ALTER TABLE chats DROP COLUMN IF EXISTS user_id;"))
        conn.execute(text("ALTER TABLE documents DROP COLUMN IF EXISTS user_id;"))
        conn.execute(text("DROP TABLE IF EXISTS users CASCADE;"))
        conn.commit()
        print("[OK] Rollback complete")


if __name__ == "__main__":
    upgrade()
