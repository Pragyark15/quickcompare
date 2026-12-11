from datetime import timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db, utcnow
from .models import User, Vendor

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except ValueError:  # bcrypt rejects passwords over 72 bytes
        return False


def create_token(user: User) -> str:
    expires = utcnow() + timedelta(minutes=settings.token_minutes)
    return jwt.encode({"sub": str(user.id), "exp": expires}, settings.secret_key, algorithm="HS256")


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(401, "Login required")
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        user = db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    if user is None:
        raise HTTPException(401, "User no longer exists")
    return user


def require_role(role: str):
    def dependency(user: User = Depends(current_user)) -> User:
        # The role is read from the database, never trusted from the client.
        if user.role != role:
            raise HTTPException(403, f"{role.title()} access required")
        return user

    return dependency


require_customer = require_role("customer")
require_admin = require_role("admin")


def require_vendor(user: User = Depends(require_role("vendor"))) -> Vendor:
    return user.vendor


def require_approved_vendor(vendor: Vendor = Depends(require_vendor)) -> Vendor:
    if vendor.status != "approved":
        raise HTTPException(403, f"Vendor account is {vendor.status}; admin approval is required")
    return vendor
