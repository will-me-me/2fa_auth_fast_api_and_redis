from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator
from typing_extensions import Self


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


