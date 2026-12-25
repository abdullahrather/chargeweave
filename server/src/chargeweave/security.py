"""Password hashes, and the random tokens for sessions and email links."""

import asyncio
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# Argon2id settings from the OWASP password storage guide: 19 MiB, 2 passes, 1 thread.
_hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)

# Checked when an email address has no account, so that it takes as long as a wrong password.
_NO_ACCOUNT = _hasher.hash(secrets.token_urlsafe())


async def hash_password(password: str) -> str:
    # In a thread: hashing is slow on purpose and must not hold up other requests.
    return await asyncio.to_thread(_hasher.hash, password)


async def password_matches(password_hash: str | None, password: str) -> bool:
    """Whether the password is right. Without a hash it never is, but takes as long to say so."""

    def check() -> bool:
        try:
            _hasher.verify(password_hash or _NO_ACCOUNT, password)
        except VerifyMismatchError:
            return False
        return password_hash is not None

    return await asyncio.to_thread(check)


# So that people and scanners recognise a key that got out.
KEY_PREFIX = "cwk_"


# Of the token with which an identity provider says who the members are.
SCIM_PREFIX = "cws_"


def new_token(prefix: str = "") -> tuple[str, bytes]:
    """A random token to give out, and the hash to store in its place."""
    token = prefix + secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()
