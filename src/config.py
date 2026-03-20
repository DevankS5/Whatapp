# src/config.py
"""
Centralized configuration for the Workshop WhatsApp Funnel application.

All environment variables are loaded here with sensible defaults.
External integration credentials (WhatsApp, Calling API, MongoDB) are
required for production operation.
"""

import os

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables.

    Arguments:
        All fields map to environment variables with defaults where appropriate.
    """

    # MongoDB
    MONGODB_URI: str = os.getenv(
        "MONGODB_URI", "mongodb://localhost:27017/workshop_funnel"
    )
    MONGODB_DB_NAME: str = os.getenv("MONGODB_DB_NAME", "workshop_funnel")

    # WhatsApp Business API
    WHATSAPP_API_URL: str = os.getenv(
        "WHATSAPP_API_URL", "https://graph.facebook.com/v21.0"
    )
    WHATSAPP_PHONE_NUMBER_ID: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    WHATSAPP_ACCESS_TOKEN: str = os.getenv("WHATSAPP_ACCESS_TOKEN", "")

    # Calling Service
    CALLING_API_URL: str = os.getenv(
        "CALLING_API_URL", "https://api.bland.ai/v1/calls"
    )
    CALLING_API_KEY: str = os.getenv("CALLING_API_KEY", "")
    CALLING_FROM_NUMBER: str = os.getenv("CALLING_FROM_NUMBER", "")

    # Workshop defaults
    WORKSHOP_GROUP_LINK: str = os.getenv(
        "WORKSHOP_GROUP_LINK", "https://chat.whatsapp.com/default"
    )
    APPLICATION_FORM_URL: str = os.getenv(
        "APPLICATION_FORM_URL", "https://forms.google.com/default"
    )
    PRE_CALL_PAGE_URL: str = os.getenv(
        "PRE_CALL_PAGE_URL", "https://your-domain.com/pre-call"
    )

    # Scheduler
    SCHEDULER_CHECK_INTERVAL_MINUTES: int = int(
        os.getenv("SCHEDULER_CHECK_INTERVAL_MINUTES", "1")
    )

    # Confirmation delay after purchase
    CONFIRMATION_DELAY_MINUTES: int = int(
        os.getenv("CONFIRMATION_DELAY_MINUTES", "10")
    )

    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    # Admin credentials
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "admin")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()