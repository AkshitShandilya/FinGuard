"""Login, password hashing and JWT checks. The role is never taken from the client:
it is looked up in the database for the user named in a signed token."""
import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from collections import defaultdict

import jwt
from fastapi import Depends, Header, HTTPException

import db

SECRET = os.environ.get("FINGUARD_SECRET", "dev-only-change-me")
DEMO_PASSWORD = os.environ.get("FINGUARD_DEMO_PASSWORD", "finguard-demo")
TOKEN_HOURS, ITERATIONS = 8, 200_000
MAX_FAILS, WINDOW = 5, 60  # 5 wrong passwords per username per minute
FAILS: dict[str, list[float]] = defaultdict(list)
REGS: dict[str, list[float]] = defaultdict(list)
REG_MAX, REG_WINDOW = 10, 3600  # 10 sign-ups per hour per address
USERNAME = re.compile(r"^[a-z0-9._]{3,32}$")

if SECRET == "dev-only-change-me":
    logging.warning("FINGUARD_SECRET is not set. Using an insecure development key. Set it before deploying.")


def hash_password(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return salt, digest


def verify_password(password: str, salt: str, expected: str) -> bool:
    return hmac.compare_digest(hash_password(password, salt)[1], expected)


def authenticate(username: str, password: str) -> dict:
    now = time.time()
    FAILS[username] = [t for t in FAILS[username] if now - t < WINDOW]
    if len(FAILS[username]) >= MAX_FAILS:
        raise HTTPException(429, "Too many failed attempts. Try again in a minute.")
    user = db.get_user(username)
    # Hash even for unknown users so response time does not reveal which usernames exist.
    ok = verify_password(password, user["salt"], user["pw_hash"]) if user else (hash_password(password) and False)
    if not ok:
        FAILS[username].append(now)
        raise HTTPException(401, "Wrong username or password")
    return user


def make_token(user: dict) -> str:
    return jwt.encode({"sub": user["username"], "exp": int(time.time()) + TOKEN_HOURS * 3600}, SECRET, algorithm="HS256")


def current_user(authorization: str | None = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in required")
    try:
        data = jwt.decode(authorization[7:], SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired or invalid. Sign in again.")
    user = db.get_user(data.get("sub", ""))
    if user is None:
        raise HTTPException(401, "Account no longer exists")
    return user


def require(*roles: str):
    def dep(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "This role is not allowed to do that")
        return user
    return dep


def check_register_rate(source: str) -> None:
    now = time.time()
    REGS[source] = [t for t in REGS[source] if now - t < REG_WINDOW]
    if len(REGS[source]) >= REG_MAX:
        raise HTTPException(429, "Too many sign-ups from this address. Try again later.")
    REGS[source].append(now)


def validate_new_user(username: str, name: str, password: str):
    username, name = username.strip().lower(), " ".join(name.split())
    if not USERNAME.match(username):
        raise HTTPException(422, "Username must be 3 to 32 characters: lowercase letters, digits, dots or underscores.")
    if not 2 <= len(name) <= 60:
        raise HTTPException(422, "Name must be 2 to 60 characters.")
    if not 8 <= len(password) <= 128:
        raise HTTPException(422, "Password must be 8 to 128 characters.")
    return username, name