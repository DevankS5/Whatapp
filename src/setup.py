# src/setup.py
"""
Application lifecycle setup.

Handles initialization of the database, scheduler, services, and route wiring.
Components depend on startup state (DB connection, scheduler), so route
wiring is delayed until dependencies are ready.
"""

import asyncio
import logging

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from beanie import init_beanie
from motor.motor_asyncio import AsyncIOMotorClient
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.config import settings
from src.repository.models import PurchaseDocument, WorkshopDocument, NotificationLogDocument
from src.service.logger import logger
from src.service.handler import WorkshopHandler
from src.service.whatsapp import WhatsAppService
from src.service.calling import CallingService
from src.service.scheduler_service import SchedulerService
from src.api.api import APIRouters
from src.api.admin_api import AdminAPIRouters


class AppState:
    """
    Centralized application state managing all services and their lifecycle.

    Handles:
        - MongoDB connection and Beanie ODM initialization
        - WhatsApp and Calling service instantiation
        - Scheduler setup for periodic reminder checks
        - Handler wiring for API routes
    """

    def __init__(self):
        self.logger = logger
        self.db_client = None
        self.scheduler = None
        self.whatsapp_service = None
        self.calling_service = None
        self.scheduler_service = None
        self.handler = None

    async def initialize(self):
        """
        Initialize all application components in dependency order.

        Steps:
            1. Connect to MongoDB and initialize Beanie document models
            2. Instantiate WhatsApp and Calling services
            3. Create the WorkshopHandler with injected dependencies
            4. Configure and start the APScheduler for reminder jobs
        """

        # Step 1: Initialize MongoDB connection and Beanie ODM
        self.logger.info("Connecting to MongoDB...")
        self.db_client = AsyncIOMotorClient(settings.MONGODB_URI)
        await init_beanie(
            database=self.db_client[settings.MONGODB_DB_NAME],
            document_models=[
                PurchaseDocument,
                WorkshopDocument,
                NotificationLogDocument,
            ],
        )
        self.logger.info("MongoDB connection established and Beanie initialized")

        # Step 2: Instantiate external integration services
        self.logger.info("Initializing WhatsApp service...")
        self.whatsapp_service = WhatsAppService(logger=self.logger)
        self.logger.info("WhatsApp service initialized")

        self.logger.info("Initializing Calling service...")
        self.calling_service = CallingService(logger=self.logger)
        self.logger.info("Calling service initialized")

        # Step 3: Create the handler with all service dependencies
        self.logger.info("Creating WorkshopHandler...")
        self.handler = WorkshopHandler(
            logger=self.logger,
            whatsapp_service=self.whatsapp_service,
            calling_service=self.calling_service,
        )
        self.logger.info("WorkshopHandler created successfully")

        # Step 4: Configure and start the scheduler for reminder processing
        self.logger.info("Configuring APScheduler...")
        self.scheduler_service = SchedulerService(
            logger=self.logger,
            whatsapp_service=self.whatsapp_service,
            calling_service=self.calling_service,
        )

        self.scheduler = AsyncIOScheduler()

        # Job: Process pending confirmation messages (10 min after purchase)
        self.scheduler.add_job(
            self.scheduler_service.process_pending_confirmations,
            'interval',
            minutes=settings.SCHEDULER_CHECK_INTERVAL_MINUTES,
            id='pending_confirmations_job',
            name='Process pending purchase confirmations',
        )

        # Job: Process pre-workshop reminders (2d, 1d, 3h, 15m, 5m-call, 10m-after)
        self.scheduler.add_job(
            self.scheduler_service.process_workshop_reminders,
            'interval',
            minutes=settings.SCHEDULER_CHECK_INTERVAL_MINUTES,
            id='workshop_reminders_job',
            name='Process workshop reminder messages and calls',
        )

        # Job: Process post-workshop follow-ups (1 day after)
        self.scheduler.add_job(
            self.scheduler_service.process_post_workshop_followups,
            'interval',
            minutes=settings.SCHEDULER_CHECK_INTERVAL_MINUTES,
            id='post_workshop_followups_job',
            name='Process post-workshop follow-up messages',
        )

        self.scheduler.start()
        self.logger.info("APScheduler started with all jobs registered")

    async def shutdown(self):
        """Gracefully shut down scheduler and database connections."""
        self.logger.info("Shutting down application...")

        if self.scheduler:
            self.scheduler.shutdown(wait=False)
            self.logger.info("Scheduler shut down")

        if self.db_client:
            self.db_client.close()
            self.logger.info("MongoDB connection closed")

        self.logger.info("Application shutdown complete")


app_state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan handler for startup and shutdown events.
    """
    await app_state.initialize()

    # Wire up API routes after all dependencies are ready
    router = APIRouters(handler=app_state.handler)
    app.include_router(router.router)

    admin_router = AdminAPIRouters()
    app.include_router(admin_router.router)

    yield

    await app_state.shutdown()


# Create the FastAPI application
app = FastAPI(
    title="Workshop WhatsApp Funnel",
    description="Automated WhatsApp messaging and calling for workshop funnels",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS middleware - MUST be added before routes
# Allow all origins for development, but should specify exact origins in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for admin dashboard
app.mount("/static", StaticFiles(directory="static"), name="static")