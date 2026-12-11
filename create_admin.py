import os

from app import create_app
from app.extensions import db
from app.models import User


app = create_app()

with app.app_context():

    username = os.getenv("ADMIN_USERNAME")
    password = os.getenv("ADMIN_PASSWORD")

    if not username or not password:
        raise RuntimeError(
            "ADMIN_USERNAME and ADMIN_PASSWORD must be set."
        )

    existing_user = User.query.filter_by(
        username=username
    ).first()

    if existing_user:

        print("Admin user already exists:", existing_user.username)
    else:

        user = User(
            username=username,
            role="admin"
        )

        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        print("Admin user created successfully.")