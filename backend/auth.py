import sqlite3
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

router = APIRouter(prefix="/api/auth", tags=["Accounts"])
hasher = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
dummy_hash = hasher.hash("unused-placeholder")
bearer = HTTPBearer(auto_error=False)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Registration(Credentials):
    name: str | None = Field(default=None, max_length=80)

    @field_validator("name")
    @classmethod
    def validate_name(cls, name):
        if name is not None and not name.strip():
            raise ValueError("Enter a name")
        return name.strip() if name else None


def public(user):
    return {key: user[key] for key in ("id", "email", "name", "role")}


def session(request, user):
    state = request.app.state
    claims = {"sub": str(user["id"]), "exp": state.clock() + timedelta(hours=1)}
    return {
        "access_token": jwt.encode(claims, state.secret, algorithm="HS256"),
        "token_type": "bearer",
        "user": public(user),
    }


def current_user(request: Request, token: HTTPAuthorizationCredentials | None = Depends(bearer)):
    state = request.app.state
    error = HTTPException(401, "Please sign in again", headers={"WWW-Authenticate": "Bearer"})
    if not token:
        raise error
    try:
        # Check expiry against the same injectable UTC clock used by the booking rules.
        claims = jwt.decode(
            token.credentials,
            state.secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"], "verify_exp": False},
        )
        if claims["exp"] <= state.clock().timestamp():
            raise error
    except jwt.InvalidTokenError:
        raise error from None
    with state.db.connection() as db:
        row = db.execute("SELECT * FROM users WHERE id=?", (claims["sub"],)).fetchone()
        if row is None:
            raise error
        return public(row)


def admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


@router.post("/register", status_code=201)
def register(body: Registration, request: Request):
    email = body.email.lower()
    encoded = hasher.hash(body.password)
    with request.app.state.db.connection(write=True) as db:
        try:
            created = db.execute(
                "INSERT INTO users(email,name,password_hash) VALUES (?,?,?)",
                (email, body.name or email.split("@")[0], encoded),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "This email is already registered") from None
        return session(
            request, db.execute("SELECT * FROM users WHERE id=?", (created.lastrowid,)).fetchone()
        )


@router.post("/login")
def login(body: Credentials, request: Request):
    with request.app.state.db.connection() as db:
        row = db.execute("SELECT * FROM users WHERE email=?", (body.email.lower(),)).fetchone()
    try:
        hasher.verify(row["password_hash"] if row else dummy_hash, body.password)
    except VerifyMismatchError:
        row = None
    if row is None:
        raise HTTPException(401, "Incorrect email or password")
    return session(request, row)


@router.get("/me")
def me(user=Depends(current_user)):
    return user
