from __future__ import annotations

import os

from sqlalchemy.orm import Session as DBSession
from loguru import logger

from apps.api.app.auth.models import User
from apps.api.app.auth.utils import hash_password

SEEDER_USERNAME: str = os.environ.get("SURVEILLANCE_SEED_USERNAME", "admin")
SEEDER_EMAIL: str = os.environ.get("SURVEILLANCE_SEED_EMAIL", "admin@system.com")
SEEDER_PASSWORD: str = os.environ.get("SURVEILLANCE_SEED_PASSWORD", "admin123456")
SEEDER_FULL_NAME: str = os.environ.get("SURVEILLANCE_SEED_FULL_NAME", "مدير النظام")


def seed_admin_user(db: DBSession) -> None:
    """Create a default admin user if no admin exists in the database."""
    admin_exists = (
        db.query(User)
        .filter(User.role == "admin")
        .first()
    )
    if admin_exists:
        logger.debug("Admin user already exists, skipping seeder.")
        return

    # Check if the seeder username or email is already taken by a non-admin
    existing = db.query(User).filter(
        (User.username == SEEDER_USERNAME) | (User.email == SEEDER_EMAIL)
    ).first()
    if existing:
        logger.warning(
            "Seeder username/email already taken by user '{}' (role={}), skipping.",
            existing.username,
            existing.role,
        )
        return

    user = User(
        username=SEEDER_USERNAME,
        email=SEEDER_EMAIL,
        password_hash=hash_password(SEEDER_PASSWORD),
        full_name=SEEDER_FULL_NAME,
        role="admin",
        is_active=True,
    )
    db.add(user)
    db.commit()
    logger.info(
        "✅ Seeded default admin: username='{}' email='{}' (change password after first login)",
        SEEDER_USERNAME,
        SEEDER_EMAIL,
    )
