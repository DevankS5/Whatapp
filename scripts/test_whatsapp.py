# scripts/test_whatsapp.py
"""
Test script to verify WhatsApp API connectivity.

Usage:
    python scripts/test_whatsapp.py
"""

import asyncio
import logging

from src.service.whatsapp import WhatsAppService


async def main():
    """Send a test WhatsApp message."""
    logger = logging.getLogger("test_whatsapp")
    logger.setLevel(logging.DEBUG)
    handler = logging.StreamHandler()
    logger.addHandler(handler)

    service = WhatsAppService(logger=logger)

    # Replace with your test phone number
    test_phone = "+919876543210"
    test_message = (
        "🧪 *Test Message*\n\n"
        "This is a test from the Workshop WhatsApp Funnel system.\n"
        "If you received this, the API is working correctly! ✅"
    )

    print(f"Sending test message to {test_phone}...")
    result = await service.send_text_message(
        phone_number=test_phone,
        message_body=test_message,
    )

    print(f"Result: {result}")


if __name__ == "__main__":
    asyncio.run(main())