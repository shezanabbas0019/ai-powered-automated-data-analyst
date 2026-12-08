import os
import sqlite3
import uuid
import jwt

from pathlib import Path
from datetime import datetime, timedelta, timezone
from contextlib import closing

from dotenv import load_dotenv
from pwdlib import PasswordHash
from pydantic import BaseModel, EmailStr, Field, field_validator

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("JWT_SECRET")

if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError("Configure a secure JWT_SECRET in .env")

ALGORITHM = "HS256"
TOKEN_EXPIRY_MINUTES = 60

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("dummy-password")

security = HTTPBearer(auto_error=False)



class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):

        if not any(char.isupper() for char in value):
            raise ValueError("Password must contain an uppercase letter")

        if not any(char.islower() for char in value):
            raise ValueError("Password must contain a lowercase letter")

        if not any(char.isdigit() for char in value):
            raise ValueError("Password must contain a number")

        if not any(not char.isalnum() for char in value):
            raise ValueError("Password must contain a special character")

        return value



class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


def make_auth_router(database_path, limiter):

    router = APIRouter(
        prefix="/auth",
        tags=["Authentication"]
    )

    def connect():
        connection = sqlite3.connect(
            str(database_path),
            timeout=10
        )
        connection.row_factory = sqlite3.Row
        return connection

    # Create users table without deleting datasets.
    with closing(connect()) as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        connection.commit()


    def create_token(user_id):

        now = datetime.now(timezone.utc)

        return jwt.encode(
            {
                "sub": user_id,
                "iat": now,
                "exp": now + timedelta(
                    minutes=TOKEN_EXPIRY_MINUTES
                ),
                "iss": "automated-data-analyst",
                "aud": "automated-data-analyst-api"
            },
            SECRET_KEY,
            algorithm=ALGORITHM
        )


    def public_user(user):
        return {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"]
        }


    def get_current_user(
        credentials: HTTPAuthorizationCredentials = Depends(security)
    ):

        if not credentials:
            raise HTTPException(
                401, "Authentication required",
                headers={"WWW-Authenticate": "Bearer"}
            )

        try:

            payload = jwt.decode(
                credentials.credentials,
                SECRET_KEY,
                algorithms=[ALGORITHM],
                issuer="automated-data-analyst",
                audience="automated-data-analyst-api",
                options={"require": ["sub", "exp", "iat", "iss", "aud"]}
            )

            user_id = payload["sub"]

        except jwt.InvalidTokenError:

            raise HTTPException(
                401, "Invalid or expired token",
                headers={"WWW-Authenticate": "Bearer"}
            )

        with closing(connect()) as connection:

            user = connection.execute(
                "SELECT * FROM users WHERE id = ?",
                (user_id,)
            ).fetchone()

        if not user:
            raise HTTPException(401, "User not found")

        return public_user(user)



    # REGISTER
    @router.post("/register", status_code=201)
    @limiter.limit("3/minute")
    def register(request: Request, register_data: RegisterRequest):

        name = register_data.name.strip()
        email = register_data.email.lower().strip()

        if len(name) < 2:
            raise HTTPException(400, "Enter a valid name")

        user_id = str(uuid.uuid4())

        hashed = password_hash.hash(register_data.password)

        try:

            with closing(connect()) as connection:

                connection.execute("""
                    INSERT INTO users
                    (id, name, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    user_id,
                    name,
                    email,
                    hashed,
                    datetime.now(timezone.utc).isoformat()
                ))

                connection.commit()

        except sqlite3.IntegrityError:

            raise HTTPException(
                409, "Unable to register this email"
            )

        return {
            "access_token": create_token(user_id),
            "token_type": "bearer",
            "user": {
                "id": user_id,
                "name": name,
                "email": email
            }
        }



    # LOGIN
    @router.post("/login")
    @limiter.limit("5/minute")
    def login(request: Request, login_data: LoginRequest):

        email = login_data.email.lower().strip()

        with closing(connect()) as connection:

            user = connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        stored_hash = (
            user["password_hash"]
            if user else DUMMY_HASH
        )

        valid = password_hash.verify(
            login_data.password,
            stored_hash
        )

        if not user or not valid:
            raise HTTPException(
                401, "Invalid email or password"
            )

        return {
            "access_token": create_token(user["id"]),
            "token_type": "bearer",
            "user": public_user(user)
        }


    # CURRENT USER
    @router.get("/me")
    def me(user=Depends(get_current_user)):
        return user

    return router, get_current_user