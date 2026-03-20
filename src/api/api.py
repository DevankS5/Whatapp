# src/api/api.py
"""
Public API routes for the Workshop WhatsApp Funnel.

Thin route layer that delegates to the WorkshopHandler for
all business logic. Handles purchase webhook, status lookup,
and health check endpoints.
"""

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette import status

from src.service.handler import WorkshopHandler
from src.service.logger import logger


class APIRouters:
    """
    Public-facing API route definitions.

    Arguments:
        handler: WorkshopHandler instance with all business logic
    """

    def __init__(self, handler: WorkshopHandler):
        self.handler = handler
        self.router = APIRouter(prefix="/api", tags=["workshop"])
        self._register_routes()
        logger.info("Public API routes registered")

    def _register_routes(self):
        """Register all public route handlers."""

        @self.router.get("/health")
        async def health_check():
            """
            Health check endpoint for monitoring.

            Returns:
                JSONResponse: Status and timestamp
            """
            from datetime import datetime

            return JSONResponse(
                content={
                    "status": "healthy",
                    "service": "workshop-whatsapp-funnel",
                    "timestamp": datetime.utcnow().isoformat(),
                },
                status_code=status.HTTP_200_OK,
            )

        @self.router.post("/purchase/webhook")
        async def purchase_webhook(request: Request):
            """
            Webhook endpoint for receiving purchase confirmations.

            This is called by the payment gateway (or manually) when
            a user completes a purchase. The payload is verified against
            the MongoDB workshop records.

            Expected JSON body:
                {
                    "user_name": "John Doe",
                    "user_phone": "+919876543210",
                    "user_email": "john@example.com",
                    "workshop_id": "workshop_001",
                    "payment_id": "pay_abc123",
                    "payment_status": "captured",
                    "amount": 999.0,
                    "currency": "INR"
                }

            Returns:
                JSONResponse: Registration result with purchase_id
            """
            try:
                event = await request.json()
            except Exception as e:
                logger.error(f"Failed to parse webhook JSON body: {str(e)}")
                return JSONResponse(
                    content={"error": "Invalid JSON body"},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Validate required fields before passing to handler
            if not event.get("user_name") or not event.get("user_phone"):
                logger.error(
                    "Webhook missing required fields: 'user_name' and 'user_phone'"
                )
                return JSONResponse(
                    content={
                        "error": "Missing required fields: 'user_name' and 'user_phone'"
                    },
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not event.get("workshop_id"):
                logger.error("Webhook missing required field: 'workshop_id'")
                return JSONResponse(
                    content={"error": "Missing required field: 'workshop_id'"},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            result = await self.handler.verify_and_register_purchase(event)

            if "error" in result:
                return JSONResponse(
                    content=result,
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            return JSONResponse(
                content=result,
                status_code=status.HTTP_201_CREATED,
            )

        @self.router.get("/purchase/status/{user_phone}")
        async def get_purchase_status(user_phone: str):
            """
            Look up notification status for a given phone number.

            Arguments:
                user_phone: Phone number with country code (path param)

            Returns:
                JSONResponse: Purchase and notification status
            """
            result = await self.handler.get_purchase_status(user_phone)

            if "error" in result:
                return JSONResponse(
                    content=result,
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            if result.get("status") == "not_found":
                return JSONResponse(
                    content=result,
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            return JSONResponse(
                content=result,
                status_code=status.HTTP_200_OK,
            )