from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException,status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from pwdlib import PasswordHash
from dockerkubnets.db import close_mongodb, connect_mongodb, users_collection
from typing_extensions import Self
from dockerkubnets.redisconfig.otp_service import VERIFY_OTP_SCRIPT, hash_otp, store_otp
from dockerkubnets.redisconfig.redis import redis_client
from dockerkubnets.auth.jwt_handler import  create_token

password_hash = PasswordHash.recommended()

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Startup
    print("Application starting...")
    await connect_mongodb()
    await redis_client.ping()

    print("Redis connected successfully!")

    yield

    # Shutdown
    print("Application shutting down...")

    await redis_client.aclose()
    await close_mongodb()



app = FastAPI(
    title="User Authentication API (2fa)",
    description="API for user registration, login, and OTP verification.",
    version="1.0.0",
    lifespan=lifespan
)

# 1. Request DTO (Input for creating a user)

class UserBaseDTO(BaseModel):
    username: str
    email: EmailStr

class UserCreateDTO(UserBaseDTO):
    password: str  # Accepted on input, never returned
    confirm_password: str  # Accepted on input, never returned


    @model_validator(mode='after')
    def passwords_match(self)-> Self:
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self
    
    @model_validator(mode='after')
    def password_strength(self) -> Self:
        if len(self.password) < 8:
            raise ValueError("Password must be at least 8 characters long.")
        if not any(char.isdigit() for char in self.password):
            raise ValueError("Password must contain at least one digit.")
        if not any(char.isupper() for char in self.password):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(char.islower() for char in self.password):
            raise ValueError("Password must contain at least one lowercase letter.")
        return self
    
    @model_validator(mode='after')
    def special_character_check(self) -> Self:
        special_characters = "!@#$%^&*()-_=+[]{}|;:'\",.<>?/`~"
        if not any(char in special_characters for char in self.password):
            raise ValueError("Password must contain at least one special character.")
        return self
    
    @model_validator(mode='after')
    def validate(self) -> Self:
        self.password_strength()
        self.special_character_check()
        return self
    
    
    

class userInDBDTO(UserBaseDTO):
    hashed_password: str  # Stored in DB, never returned
    is_active: bool  # Stored in DB, never returned

class UserLoginDTO(BaseModel):
    email: EmailStr
    password: str

    model_config = ConfigDict(
        from_attributes=True
    )

class OTPRequest(BaseModel):
    email: EmailStr


class OTPVerify(BaseModel):
    email: EmailStr
    otp: str = Field(pattern=r"^\d{6}$")

    



# 2. Response DTO (Output sent back to the client)
class UserResponseDTO(BaseModel):
    id: str  # Assuming MongoDB ObjectId is converted to string
    username: str
    email: EmailStr

    # Allows Pydantic to read data directly from ORM objects (e.g., SQLAlchemy)
    model_config = ConfigDict(from_attributes=True)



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

# Endpoint using both DTOs
@app.post("/users/", response_model=UserResponseDTO)
async def create_user(user_in: UserCreateDTO):
    try:
        user_in_db = await create_user_in_db(user_in)
        if user_in_db:
            
            return UserResponseDTO(
                id=str(user_in_db['_id']),
                username=user_in_db['username'],
                email=user_in_db['email']
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User creation failed."
        )
    
    except ValueError as e:
        return {"error": str(e)}
    
@app.post("/login/")
async def login_user(user_in: UserLoginDTO):
    user_in_db = await user_login(user_in)
    if user_in_db:
        return user_in_db
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )
    
@app.post("/verify-otp/")
async def verify_otp(otp_in: OTPVerify):
    try:
        result = await otp_loging(otp_in)
        return result
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
    

@app.on_event("shutdown")
async def shutdown():
    await redis_client.aclose()
    