import asyncio

from sqlmodel import SQLModel

from app.database import engine
from app.models import Portfolio, PortfolioPosition


async def init_db():
    async with engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.create_all)


asyncio.run(init_db())

print("Database tables created")