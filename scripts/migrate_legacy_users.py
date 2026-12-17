"""Optional: import users from the ORIGINAL MySQL database (table `users`: username, password[SHA-256]).

Their unsalted SHA-256 hashes are copied as-is and transparently upgraded to bcrypt the first time each
user logs in. Chat history was never stored by the old app, so only accounts are migrated.

Usage:
    pip install PyMySQL
    LEGACY_DATABASE_URL="mysql+pymysql://root:PASSWORD@localhost:3306/mental_health_chatbot" python scripts/migrate_legacy_users.py
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import create_engine, select, text  # noqa: E402

from companion import create_app  # noqa: E402
from companion.extensions import get_session  # noqa: E402
from companion.models import User  # noqa: E402

url = os.getenv("LEGACY_DATABASE_URL")
if not url:
    sys.exit("Set LEGACY_DATABASE_URL (see docstring).")

app = create_app()
with app.app_context(), create_engine(url).connect() as legacy:
    db = get_session()
    added = skipped = 0
    for username, pw_hash in legacy.execute(text("SELECT username, password FROM users")):
        if db.scalar(select(User).where(User.username == username)):
            skipped += 1
            continue
        db.add(User(username=username[:50], password=pw_hash))
        added += 1
    db.commit()
    print(f"Imported {added} users, skipped {skipped} existing.")
