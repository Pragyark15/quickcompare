from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, Vendor
from ..schemas import LoginIn, RegisterIn, user_out
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email is already registered")
    if data.role == "vendor" and db.scalar(
        select(Vendor).where(func.lower(Vendor.store_name) == data.store_name.lower())
    ):
        raise HTTPException(409, "Store name is already taken")
    if len(data.password.encode()) > 72:
        raise HTTPException(422, "Password is too long")
    user = User(email=email, name=data.name, password_hash=hash_password(data.password), role=data.role)
    if data.role == "vendor":
        user.vendor = Vendor(store_name=data.store_name)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email or store name is already registered")
    return {"token": create_token(user), "user": user_out(user)}


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(user), "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return user_out(user)
