# main.py
"""
Entry point for the Workshop WhatsApp Funnel application.

This application verifies workshop purchases against MongoDB,
then orchestrates WhatsApp messages, reminder calls, and post-workshop
follow-ups on a scheduled basis.
"""

import uvicorn

from src.config import settings


if __name__ == "__main__":
    uvicorn.run(
        "src.setup:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
    )