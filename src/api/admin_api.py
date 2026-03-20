# src/api/admin_api.py
"""
Admin API routes for managing workshops and viewing notification logs.

Authentication is checked explicitly per endpoint (no shared middleware)
for transparency and localized security checks.
"""

import logging
import secrets
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette import status

from src.config import settings
from src.repository.models import (
    PurchaseDocument,
    WorkshopDocument,
    NotificationLogDocument,
)
from src.repository.db import retry_save
from src.service.logger import logger


security = HTTPBasic()


class AdminAuth:
    """Simple admin credential verification."""

    @staticmethod
    def verify_credentials(credentials: HTTPBasicCredentials) -> bool:
        """
        Verify admin credentials against configured values.

        Arguments:
            credentials: HTTP Basic auth credentials

        Returns:
            bool: True if credentials match
        """
        correct_username = secrets.compare_digest(
            credentials.username, settings.ADMIN_USERNAME
        )
        correct_password = secrets.compare_digest(
            credentials.password, settings.ADMIN_PASSWORD
        )
        return correct_username and correct_password


class AdminAPIRouters:
    """
    Admin route definitions for workshop and notification management.

    Each endpoint performs its own authentication check explicitly.
    """

    def __init__(self):
        self.router = APIRouter(prefix="/admin", tags=["admin"])
        self._register_routes()
        logger.info("Admin API routes registered")

    def _register_routes(self):
        """Register all admin route handlers."""

        @self.router.post("/workshops")
        async def create_workshop(
            request: Request,
            credentials: HTTPBasicCredentials = Depends(security),
        ):
            """
            Create a new workshop event.

            Expected JSON body:
                {
                    "workshop_id": "workshop_001",
                    "title": "Mastering Sales Funnels",
                    "description": "Learn to build high-converting funnels",
                    "workshop_datetime": "2025-01-15T10:00:00Z",
                    "duration_minutes": 120,
                    "group_link": "https://chat.whatsapp.com/abc123",
                    "application_form_url": "https://forms.google.com/form1",
                    "pre_call_page_url": "https://domain.com/pre-call"
                }

            Returns:
                JSONResponse: Created workshop details
            """
            # Explicit auth check per endpoint
            if not AdminAuth.verify_credentials(credentials):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                    headers={"WWW-Authenticate": "Basic"},
                )

            try:
                data = await request.json()
            except Exception as e:
                logger.error(f"Failed to parse workshop JSON: {str(e)}")
                return JSONResponse(
                    content={"error": "Invalid JSON body"},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not data.get("workshop_id") or not data.get("title"):
                return JSONResponse(
                    content={
                        "error": "Missing required fields: 'workshop_id' and 'title'"
                    },
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if not data.get("workshop_datetime"):
                return JSONResponse(
                    content={"error": "Missing required field: 'workshop_datetime'"},
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Check for duplicate workshop_id
            try:
                existing = await WorkshopDocument.find_one(
                    WorkshopDocument.workshop_id == data["workshop_id"],
                )
                if existing:
                    return JSONResponse(
                        content={
                            "error": f"Workshop '{data['workshop_id']}' already exists"
                        },
                        status_code=status.HTTP_409_CONFLICT,
                    )
            except Exception as e:
                logger.error(f"Error checking workshop existence: {str(e)}")

            # Parse the datetime
            try:
                workshop_dt = datetime.fromisoformat(
                    data["workshop_datetime"].replace("Z", "+00:00")
                )
            except Exception as e:
                logger.error(
                    f"Invalid workshop_datetime format: {str(e)}"
                )
                return JSONResponse(
                    content={
                        "error": "Invalid datetime format. Use ISO 8601 (e.g., 2025-01-15T10:00:00Z)"
                    },
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            workshop = WorkshopDocument(
                workshop_id=data["workshop_id"],
                title=data["title"],
                description=data.get("description", ""),
                workshop_datetime=workshop_dt,
                duration_minutes=data.get("duration_minutes", 120),
                group_link=data.get("group_link", settings.WORKSHOP_GROUP_LINK),
                application_form_url=data.get(
                    "application_form_url", settings.APPLICATION_FORM_URL
                ),
                pre_call_page_url=data.get(
                    "pre_call_page_url", settings.PRE_CALL_PAGE_URL
                ),
                is_active=True,
                created_at=datetime.utcnow(),
            )

            try:
                await retry_save(workshop, logger=logger)
                logger.info(
                    f"Workshop created: {workshop.workshop_id} - {workshop.title}"
                )
            except Exception as e:
                logger.error(f"Failed to save workshop: {str(e)}")
                return JSONResponse(
                    content={"error": "Failed to save workshop"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return JSONResponse(
                content={
                    "status": "created",
                    "workshop_id": workshop.workshop_id,
                    "title": workshop.title,
                    "workshop_datetime": workshop.workshop_datetime.isoformat(),
                },
                status_code=status.HTTP_201_CREATED,
            )

        @self.router.get("/workshops")
        async def list_workshops(
            credentials: HTTPBasicCredentials = Depends(security),
        ):
            """
            List all workshops.

            Returns:
                JSONResponse: List of workshop records
            """
            if not AdminAuth.verify_credentials(credentials):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                    headers={"WWW-Authenticate": "Basic"},
                )

            try:
                workshops = await WorkshopDocument.find_all().to_list()
            except Exception as e:
                logger.error(f"Error fetching workshops: {str(e)}")
                return JSONResponse(
                    content={"error": "Internal server error"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            workshops_data = []
            for w in workshops:
                workshops_data.append({
                    "workshop_id": w.workshop_id,
                    "title": w.title,
                    "description": w.description,
                    "workshop_datetime": w.workshop_datetime.isoformat(),
                    "duration_minutes": w.duration_minutes,
                    "group_link": w.group_link,
                    "is_active": w.is_active,
                    "created_at": w.created_at.isoformat(),
                })

            return JSONResponse(
                content={
                    "workshops": workshops_data,
                    "total": len(workshops_data),
                },
                status_code=status.HTTP_200_OK,
            )

        @self.router.get("/purchases")
        async def list_purchases(
            workshop_id: Optional[str] = None,
            skip: int = 0,
            limit: int = 50,
            credentials: HTTPBasicCredentials = Depends(security),
        ):
            """
            List purchase records, optionally filtered by workshop_id.

            Arguments:
                workshop_id: Optional filter by workshop
                skip: Pagination offset
                limit: Pagination limit

            Returns:
                JSONResponse: List of purchase records
            """
            if not AdminAuth.verify_credentials(credentials):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                    headers={"WWW-Authenticate": "Basic"},
                )

            try:
                query = PurchaseDocument.find()
                if workshop_id:
                    query = PurchaseDocument.find(
                        PurchaseDocument.workshop_id == workshop_id,
                    )

                total = await query.count()
                purchases = await query.skip(skip).limit(limit).to_list()
            except Exception as e:
                logger.error(f"Error fetching purchases: {str(e)}")
                return JSONResponse(
                    content={"error": "Internal server error"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            purchases_data = []
            for p in purchases:
                purchases_data.append({
                    "purchase_id": str(p.id),
                    "user_name": p.user_name,
                    "user_phone": p.user_phone,
                    "user_email": p.user_email,
                    "workshop_id": p.workshop_id,
                    "payment_id": p.payment_id,
                    "payment_status": p.payment_status,
                    "amount": p.amount,
                    "purchased_at": p.purchased_at.isoformat(),
                    "is_verified": p.is_verified,
                    "confirmation_sent": p.confirmation_sent,
                    "reminders_sent": p.reminders_sent,
                    "post_workshop_sent": p.post_workshop_sent,
                    "pre_call_page_sent": p.pre_call_page_sent,
                })

            return JSONResponse(
                content={
                    "purchases": purchases_data,
                    "total": total,
                    "skip": skip,
                    "limit": limit,
                },
                status_code=status.HTTP_200_OK,
            )

        @self.router.get("/notifications")
        async def list_notifications(
            user_phone: Optional[str] = None,
            notification_type: Optional[str] = None,
            skip: int = 0,
            limit: int = 100,
            credentials: HTTPBasicCredentials = Depends(security),
        ):
            """
            List notification log records with optional filters.

            Arguments:
                user_phone: Optional filter by phone number
                notification_type: Optional filter by type
                skip: Pagination offset
                limit: Pagination limit

            Returns:
                JSONResponse: List of notification log records
            """
            if not AdminAuth.verify_credentials(credentials):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                    headers={"WWW-Authenticate": "Basic"},
                )

            try:
                filters = {}
                if user_phone:
                    filters["user_phone"] = user_phone
                if notification_type:
                    filters["notification_type"] = notification_type

                if filters:
                    query = NotificationLogDocument.find(filters)
                else:
                    query = NotificationLogDocument.find_all()

                total = await query.count()
                notifications = await query.skip(skip).limit(limit).to_list()
            except Exception as e:
                logger.error(f"Error fetching notifications: {str(e)}")
                return JSONResponse(
                    content={"error": "Internal server error"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            notifications_data = []
            for n in notifications:
                notifications_data.append({
                    "notification_id": str(n.id),
                    "purchase_id": n.purchase_id,
                    "user_phone": n.user_phone,
                    "notification_type": n.notification_type,
                    "channel": n.channel,
                    "status": n.status,
                    "message_content": n.message_content[:200],
                    "external_message_id": n.external_message_id,
                    "sent_at": n.sent_at.isoformat(),
                    "error_detail": n.error_detail,
                })

            return JSONResponse(
                content={
                    "notifications": notifications_data,
                    "total": total,
                    "skip": skip,
                    "limit": limit,
                },
                status_code=status.HTTP_200_OK,
            )

        @self.router.put("/workshops/{workshop_id}/deactivate")
        async def deactivate_workshop(
            workshop_id: str,
            credentials: HTTPBasicCredentials = Depends(security),
        ):
            """
            Deactivate a workshop (soft delete).

            Arguments:
                workshop_id: The workshop to deactivate

            Returns:
                JSONResponse: Updated workshop status
            """
            if not AdminAuth.verify_credentials(credentials):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid credentials",
                    headers={"WWW-Authenticate": "Basic"},
                )

            try:
                workshop = await WorkshopDocument.find_one(
                    WorkshopDocument.workshop_id == workshop_id,
                )
            except Exception as e:
                logger.error(f"Error finding workshop {workshop_id}: {str(e)}")
                return JSONResponse(
                    content={"error": "Internal server error"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            if not workshop:
                return JSONResponse(
                    content={"error": f"Workshop '{workshop_id}' not found"},
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            workshop.is_active = False
            try:
                await retry_save(workshop, logger=logger)
                logger.info(f"Workshop deactivated: {workshop_id}")
            except Exception as e:
                logger.error(
                    f"Failed to deactivate workshop {workshop_id}: {str(e)}"
                )
                return JSONResponse(
                    content={"error": "Failed to deactivate workshop"},
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return JSONResponse(
                content={
                    "status": "deactivated",
                    "workshop_id": workshop_id,
                },
                status_code=status.HTTP_200_OK,
            )