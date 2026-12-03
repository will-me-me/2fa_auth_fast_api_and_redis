from fastapi import APIRouter, HTTPException, status

from dockerkubnets.user.models import OTPVerify, UserCreateDTO, UserLoginDTO, UserResponseDTO
from dockerkubnets.user.services import create_user_in_db, otp_loging, user_login


router = APIRouter(
    prefix="/api/v1",
    tags=["User Operations"],
    responses={404: {"description": "Not found"}},
)




# Endpoint using both DTOs
@router.post("/users/", response_model=UserResponseDTO)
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
    
@router.post("/login/")
async def login_user(user_in: UserLoginDTO):
    user_in_db = await user_login(user_in)
    if user_in_db:
        return user_in_db
    else:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password."
        )
    
@router.post("/verify-otp/")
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
    

