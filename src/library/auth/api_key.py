"""The API key format and its hash (d-7985ee-36a9c9).

A key is `mpc_` plus `secrets.token_urlsafe(32)`: 32 random bytes (256 bits) as 43 base64url characters, no
padding. Only the SHA-256 of the whole key is stored, under a unique index: for a 256-bit secret a slow hash adds
nothing (NIST SP 800-63B §5.1.2.2), and equality on the hash is what finds the key on every request. The hash
depends on nothing but the key, so rotating SESSION_SECRET leaves every key valid (secrets-survive-rotation).
"""
import hashlib
import re
import secrets

KEY_PREFIX = "mpc_"
SECRET_BYTES = 32
# token_urlsafe(32) is 43 characters: 32 bytes in base64url without its one `=` of padding (measured).
SECRET_LENGTH = 43
KEY_LENGTH = len(KEY_PREFIX) + SECRET_LENGTH
# Characters of the secret shown after the prefix to tell keys apart in a list: 6 of 43, so 222 bits stay hidden.
VISIBLE_SECRET = 6

_WELL_FORMED = re.compile(rf"{KEY_PREFIX}[A-Za-z0-9_-]{{{SECRET_LENGTH}}}")


def generate_key() -> str:
    """A new key. Its secret exists only in the answer of the request that created it."""
    return KEY_PREFIX + secrets.token_urlsafe(SECRET_BYTES)


def is_well_formed(key: str) -> bool:
    """Whether `key` has the shape of a key: checked before any lookup, so garbage never reaches the base."""
    return _WELL_FORMED.fullmatch(key) is not None


def key_hash(key: str) -> str:
    """The stored form of a key: SHA-256 of the whole key, prefix included, in hex."""
    return hashlib.sha256(key.encode()).hexdigest()


def visible_prefix(key: str) -> str:
    """What the list shows of a key: the prefix and the first characters of its secret."""
    return key[:len(KEY_PREFIX) + VISIBLE_SECRET]
