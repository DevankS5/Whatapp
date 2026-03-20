# scripts/seed_workshop.py
"""
Seed script to create a sample workshop in the database.

Usage:
    python scripts/seed_workshop.py
"""

import asyncio
from datetime import datetime, timedelta

from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from src.config import settings
from src.repository.models import PurchaseDocument, WorkshopDocument, NotificationLogDocument


async def main():
    """Create a sample workshop for testing."""
    print("Connecting to MongoDB...")
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    await init_beanie(
        database=client[settings.MONGODB_DB_NAME],
        document_models=[PurchaseDocument, WorkshopDocument, NotificationLogDocument],
    )
    print("Connected to MongoDB")

    # Create a workshop scheduled 3 days from now
    workshop_datetime = datetime.utcnow() + timedelta(days=3)

    workshop = WorkshopDocument(
        workshop_id="workshop_001",
        title="Mastering High-Ticket Sales Funnels",
        description="Learn the exact framework to build funnels that convert at 10x",
        workshop_datetime=workshop_datetime,
        duration_minutes=120,
        group_link=settings.WORKSHOP_GROUP_LINK,
        application_form_url=settings.APPLICATION_FORM_URL,
        pre_call_page_url=settings.PRE_CALL_PAGE_URL,
        is_active=True,
        created_at=datetime.utcnow(),
    )

    # Check if already exists
    existing = await WorkshopDocument.find_one(
        WorkshopDocument.workshop_id == "workshop_001",
    )

    if existing:
        print(f"Workshop 'workshop_001' already exists. Updating...")
        existing.workshop_datetime = workshop_datetime
        existing.is_active = True
        await existing.save()
        print(f"Workshop updated. Scheduled for: {workshop_datetime.isoformat()}")
    else:
        await workshop.save()
        print(f"Workshop created: {workshop.workshop_id} - {workshop.title}")
        print(f"Scheduled for: {workshop_datetime.isoformat()}")

    client.close()
    print("Done!")


if __name__ == "__main__":
    asyncio.run(main())