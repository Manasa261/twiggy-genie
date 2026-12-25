import hashlib, os, secrets
from typing import Literal
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import JSON
from sqlalchemy.orm import Mapped, mapped_column
from db import Base, engine, Session

router = APIRouter()

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password: Mapped[str]
    diet: Mapped[str]
    allergens: Mapped[list] = mapped_column(JSON)
    city: Mapped[str]
    address: Mapped[str]
    budget: Mapped[int]

class Token(Base):
    __tablename__ = "tokens"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int]

Base.metadata.create_all(engine)

class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = []
    city: str
    address: str = ""
    budget: int = Field(500, gt=0)

class Login(BaseModel):
    email: str
    password: str = Field(min_length=6)

class Signup(Login, Profile):
    pass

def hash_password(password, salt=None):
    salt = salt or os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + ":" + key.hex()

def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()

def new_token(s, user_id):
    token = secrets.token_urlsafe(32)
    s.add(Token(token_hash=sha(token), user_id=user_id))
    return token

def create_user(s, email, password, profile: Profile):
    data = profile.model_dump(include=set(Profile.model_fields))
    data["allergens"] = [a.strip().lower() for a in data["allergens"]]
    user = User(email=email, password=hash_password(password), **data)
    s.add(user)
    s.flush()
    return user

def current_user(s, authorization):
    token = authorization.removeprefix("Bearer ").strip()
    row = s.get(Token, sha(token))
    if not row:
        raise HTTPException(401, "Invalid token")
    return s.get(User, row.user_id)

@router.post("/signup")
def signup(body: Signup):
    email = body.email.strip().lower()
    with Session.begin() as s:
        if s.query(User).filter_by(email=email).first():
            raise HTTPException(409, "Email already registered")
        user = create_user(s, email, body.password, body)
        return {"token": new_token(s, user.id)}

@router.post("/login")
def login(body: Login):
    with Session.begin() as s:
        user = s.query(User).filter_by(email=body.email.strip().lower()).first()
        if user:
            salt = bytes.fromhex(user.password.split(":")[0])
            if secrets.compare_digest(user.password, hash_password(body.password, salt)):
                return {"token": new_token(s, user.id)}
        raise HTTPException(401, "Wrong email or password")

@router.get("/me")
def me(authorization: str = Header("")):
    with Session() as s:
        u = current_user(s, authorization)
        return {"email": u.email, "diet": u.diet, "allergens": u.allergens,
                "city": u.city, "address": u.address, "budget": u.budget}

@router.post("/api/eval/token")
def eval_token(body: Profile):
    with Session.begin() as s:
        email = f"eval-{secrets.token_hex(8)}@test.local"
        user = create_user(s, email, secrets.token_urlsafe(16), body)
        return {"token": new_token(s, user.id)}