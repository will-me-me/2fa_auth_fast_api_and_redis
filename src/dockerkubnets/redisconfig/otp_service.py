import secrets
import hmac
import hashlib

from dockerkubnets.configurations.config import settings
from .redis import redis_client

OTP_EXPIRY = 300  # 5 minutes

VERIFY_OTP_SCRIPT = """
local stored = redis.call('GET', KEYS[1])

if not stored then
    return 0
end

local attempts = redis.call('INCR', KEYS[2])

if attempts == 1 then
    redis.call('EXPIRE', KEYS[2], 300)
end

if attempts > 5 then
    redis.call('DEL', KEYS[1])
    redis.call('DEL', KEYS[2])
    return -1
end

if stored == ARGV[1] then
    redis.call('DEL', KEYS[1])
    redis.call('DEL', KEYS[2])
    return 1
end

return 0
"""

def generate_otp():
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(email: str, otp: str):
    message = f"{email}:{otp}".encode()

    return hmac.new(
        settings.OTP_SECRET.encode(),
        message,
        hashlib.sha256
    ).hexdigest()


async def store_otp(email: str):

    otp = generate_otp()

    hashed_otp = hash_otp(email, otp)

    await redis_client.set(
        f"otp:{email}",
        hashed_otp,
        ex=OTP_EXPIRY
    )

    return otp

async def verify_otp(email: str, otp: str):

    submitted_hash = hash_otp(email, otp)

    result = await redis_client.eval(
        VERIFY_OTP_SCRIPT,
        2,
        f"otp:{email}",
        f"otp_attempts:{email}",
        submitted_hash
    )

    if result == 1:
        return True

    if result == -1:
        raise ValueError("Too many incorrect OTP attempts")

    return False