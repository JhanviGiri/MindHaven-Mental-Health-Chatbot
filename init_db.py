"""Create all database tables. Safe to run repeatedly.  Usage: python init_db.py"""
from companion import create_app
from companion.extensions import create_all

app = create_app()
with app.app_context():
    create_all()
    print("Database initialised:", app.config["DATABASE_URL"].split("@")[-1])
