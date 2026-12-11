"""Create the first administrator (needed when demo data is off).

    python -m app.create_admin you@example.com "Your Name"
The password is asked for, or read from ADMIN_PASSWORD.
"""
import os
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from .database import Base, SessionLocal, engine
from .models import User
from .schemas import RegisterIn
from .security import hash_password


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        sys.exit(__doc__)
    password = os.getenv("ADMIN_PASSWORD") or getpass("Password (8+ characters): ")
    try:
        data = RegisterIn(email=argv[0], name=argv[1], password=password)
    except ValidationError as error:
        sys.exit("; ".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors()))
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        email = data.email.lower()
        if db.scalar(select(User).where(User.email == email)):
            sys.exit("That email already exists")
        db.add(User(email=email, name=data.name, password_hash=hash_password(password), role="admin"))
        db.commit()
    print("Admin created:", email)


if __name__ == "__main__":
    main()
