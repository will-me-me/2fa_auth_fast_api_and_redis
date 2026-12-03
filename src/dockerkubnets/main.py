from contextlib import asynccontextmanager
from fastapi import FastAPI
from dockerkubnets.db import close_mongodb, connect_mongodb
from dockerkubnets.redisconfig.redis import redis_client
from fastapi.middleware.cors import CORSMiddleware
from dockerkubnets.user.routes import router as user_router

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(user_router)








    