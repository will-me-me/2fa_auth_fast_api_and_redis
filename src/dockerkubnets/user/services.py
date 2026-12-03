from fastapi import FastAPI, HTTPException,status
from pwdlib import PasswordHash
from dockerkubnets.db import  users_collection
from dockerkubnets.redisconfig.otp_service import VERIFY_OTP_SCRIPT, hash_otp, store_otp
from dockerkubnets.redisconfig.redis import redis_client
from dockerkubnets.auth.jwt_handler import  create_token
from dockerkubnets.user.models import OTPRequest, OTPVerify, UserCreateDTO, UserLoginDTO, userInDBDTO

password_hash = PasswordHash.recommended()
async def send_otp_email(email: str, otp: str):

    print(f"Sending OTP {otp} to {email}")

    # Integrate an email provider here.
    # Examples: Resend, SendGrid or Amazon SES.



def hash_password(password: str) -> str:
    """Hash the password using pwdlib."""
    return password_hash.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify the password against the hashed version."""
    return password_hash.verify(plain_password, hashed_password)

async def create_user_in_db(user_create_dto: UserCreateDTO) -> userInDBDTO:
    user = await users_collection.find_one({"email": user_create_dto.email})
    print(f"Checking if user exists with email: {user_create_dto.email}, Found: {user}")
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered."
        )
    
    user_hashed_password = hash_password(user_create_dto.password)
    user_in_db = userInDBDTO(
        username=user_create_dto.username,
        email=user_create_dto.email,
        hashed_password=user_hashed_password,
        is_active=True
    )

    # Insert into the database
    user_in_db_dict = user_in_db.model_dump()  # Convert to dict for insertion
    result = await users_collection.insert_one(user_in_db_dict)
    user_in_db_dict['_id'] = result.inserted_id  # Add the inserted ID to the dict

    return user_in_db_dict  # Return the dict with the inserted ID


async def user_exists(email: str) -> bool:
    """Check if a user with the given email exists in the database."""
    user = await users_collection.find_one({"email": email})
    return user is not None

async def get_user_by_email(email: str) -> userInDBDTO | None:
    """Retrieve a user by email from the database."""
    user = await users_collection.find_one({"email": email})
    # print(f"here is the user: {userInDBDTO(**user)}")
    if user:
        return userInDBDTO(**user)
    return None

async def request_otp(data: OTPRequest):
    email = data.email.lower()
    rate_key = f"otp_requests:{email}"
    requests = await redis_client.incr(rate_key)

    if requests == 1:
        await redis_client.expire(rate_key, 600)

    if requests > 3:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many OTP requests. Try again later."
        )

    otp = await store_otp(email)

    await send_otp_email(email, otp)

    return {
        "message": "OTP sent successfully",
        "expires_in": 300
    }


async def user_login(user_credentials: UserLoginDTO):
    """Authenticate user using email and password."""

    user = await get_user_by_email(user_credentials.email)

    if user and verify_password(
        user_credentials.password,
        user.hashed_password
    ):
        return await request_otp(
            OTPRequest(email=user_credentials.email)
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid email or password."
    )

async def otp_loging(otp_data: OTPVerify) -> dict:
    """Verify OTP and authenticate the user."""

    email = otp_data.email.lower()

    attempt_key = f"otp_attempts:{email}"
    otp_key = f"otp:{email}"

    submitted_hash = hash_otp(email, otp_data.otp)

    result = await redis_client.eval(
        VERIFY_OTP_SCRIPT,
        2,
        otp_key,
        attempt_key,
        submitted_hash
    )

    if result == -1:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many invalid OTP attempts. Please request a new OTP."
        )

    if result == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired or is invalid."
        )

    # OTP successfully verified and deleted.

    user = await get_user_by_email(email)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )

    access_token = create_token({"sub": email})

    user_dict = user.model_dump()

    user_dict.pop("hashed_password", None)

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_dict
    }