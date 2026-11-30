import asyncio
import os

from dotenv import load_dotenv
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")


async def main():
    engine = create_async_engine(DATABASE_URL)

    async with engine.connect() as connection:
        result = await connection.execute(text("SELECT 1"))
        print("Database connection OK:", result.scalar())

    await engine.dispose()


asyncio.run(main())