# scripts/verify_purchase.py
"""
Script to manually register/verify a purchase for testing.

Usage:
    python scripts/verify_purchase.py
"""

import asyncio
from datetime import datetime

from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie

from src.config import settings
from src.repository.models import PurchaseDocument, WorkshopDocument, NotificationLogDocument


async def main():
    """Register a test purchase."""
    print("Connecting to MongoDB...")
    client = AsyncIOMotorClient(settings.MONGODB_URI)
    await init_beanie(
        database=client[settings.MONGODB_DB_NAME],
        document_models=[PurchaseDocument, WorkshopDocument, NotificationLogDocument],
    )
    print("Connected to MongoDB")

    # Test purchase data
    purchase = PurchaseDocument(
        user_name="Test User",
        user_phone="+919876543210",
        user_email="test@example.com",
        workshop_id="workshop_001",
        payment_id="pay_test_001",
        payment_status="captured",
        amount=999.0,
        currency="INR",
        purchased_at=datetime.utcnow(),
        is_verified=True,
        confirmation_sent=False,
        reminders_sent=[],
        post_workshop_sent=False,
        pre_call_page_sent=False,
    )

    # Check for existing
    existing = await PurchaseDocument.find_one(
        PurchaseDocument.user_phone == "+919876543210",
        PurchaseDocument.workshop_id == "workshop_001",
    )

    if existing:
        print(f"Purchase already exists for this phone+workshop. ID: {str(existing.id)}")
        print(f"  confirmation_sent: {existing.confirmation_sent}")
        print(f"  reminders_sent: {existing.reminders_sent}")
        print(f"  post_workshop_sent: {existing.post_workshop_sent}")
    else:
        await purchase.save()
        print(f"Test purchase created. ID: {str(purchase.id)}")
        print(f"Confirmation will be sent in {settings.CONFIRMATION_DELAY_MINUTES} minutes")

    client.close()
    print("Done!")


if __name__ == "__main__":
    asyncio.run(main())