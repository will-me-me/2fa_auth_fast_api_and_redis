import os
from dockerkubnets.configurations.config import settings
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URL = settings.mongo_url or os.getenv("MONGO_URL", "mongodb://localhost:27017")

client = AsyncIOMotorClient(MONGO_URL)

db = client["userDockerDB"]

users_collection = db["users"]


async def connect_mongodb():
    await client.admin.command("ping")
    print("MongoDB connected successfully!")


async def close_mongodb():
    client.close()
    print("MongoDB connection closed.")