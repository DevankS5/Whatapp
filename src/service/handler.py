# src/service/handler.py
"""
Workshop handler - the core business logic layer.

Delegates to WhatsApp and Calling services for delivery.
Handles purchase verification, confirmation dispatch, and
manual trigger endpoints.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

from src.config import settings
from src.repository.models import (
    PurchaseDocument,
    WorkshopDocument,
    NotificationLogDocument,
)
from src.repository.db import retry_save
from src.service.whatsapp import WhatsAppService
from src.service.calling import CallingService
from src.templates.messages import MessageTemplates


class WorkshopHandler:
    """
    Central handler for all workshop funnel operations.

    Manages the full lifecycle: purchase verification -> confirmation ->
    reminders -> post-workshop follow-up.

    Arguments:
        logger: Logger instance for operational logging
        whatsapp_service: WhatsApp delivery service
        calling_service: Voice calling delivery service
    """

    def __init__(
        self,
        logger: logging.Logger,
        whatsapp_service: WhatsAppService,
        calling_service: CallingService,
    ):
        self.logger = logger
        self.whatsapp_service = whatsapp_service
        self.calling_service = calling_service
        self.logger.info("WorkshopHandler initialized with all service dependencies")

    async def verify_and_register_purchase(self, event: Dict) -> Dict:
        """
        Verify a purchase from the funnel and register it in the database.

        This is called when a payment webhook or manual confirmation arrives.
        The purchase is verified against the MongoDB records, and if valid,
        a confirmation message is scheduled.

        Arguments:
            event: Dict containing purchase details:
                - user_name (str): Full name of purchaser
                - user_phone (str): WhatsApp phone number with country code
                - user_email (str, optional): Email address
                - workshop_id (str): ID of the workshop purchased
                - payment_id (str): External payment transaction ID
                - payment_status (str): Status from payment gateway
                - amount (float): Payment amount
                - currency (str, optional): Currency code

        Returns:
            dict: Registration result with purchase_id or error
        """
        self.logger.info(f"Processing purchase registration for event: {event}")

        # Step 1: Validate required fields
        user_name = event.get("user_name", "")
        user_phone = event.get("user_phone", "")
        workshop_id = event.get("workshop_id", "")
        payment_id = event.get("payment_id", "")

        if not user_name or not user_phone or not workshop_id:
            self.logger.error(
                "Invalid purchase event - 'user_name', 'user_phone', and "
                "'workshop_id' are required"
            )
            return {"error": "Invalid purchase data - missing required fields"}

        # Step 2: Verify the workshop exists and is active
        self.logger.info(f"Verifying workshop_id: {workshop_id}")
        try:
            workshop = await WorkshopDocument.find_one(
                WorkshopDocument.workshop_id == workshop_id,
                WorkshopDocument.is_active == True,
            )
        except Exception as e:
            self.logger.error(
                f"Error querying workshop {workshop_id} from database: {str(e)}"
            )
            return {"error": "Internal server error"}

        if not workshop:
            self.logger.error(
                f"Workshop not found or inactive: {workshop_id}"
            )
            return {"error": f"Workshop '{workshop_id}' not found or inactive"}

        # Step 3: Check for duplicate purchase
        try:
            existing_purchase = await PurchaseDocument.find_one(
                PurchaseDocument.user_phone == user_phone,
                PurchaseDocument.workshop_id == workshop_id,
            )
        except Exception as e:
            self.logger.error(
                f"Error checking for duplicate purchase: {str(e)}"
            )
            return {"error": "Internal server error"}

        if existing_purchase:
            self.logger.warning(
                f"Duplicate purchase detected for phone {user_phone} "
                f"and workshop {workshop_id}. Returning existing record."
            )
            return {
                "status": "already_registered",
                "purchase_id": str(existing_purchase.id),
                "message": "This phone number is already registered for this workshop",
            }

        # Step 4: Create and save the purchase document
        self.logger.info(
            f"Creating purchase record for {user_name} ({user_phone}) "
            f"-> workshop {workshop_id}"
        )

        purchase = PurchaseDocument(
            user_name=user_name,
            user_phone=user_phone,
            user_email=event.get("user_email", ""),
            workshop_id=workshop_id,
            payment_id=payment_id,
            payment_status=event.get("payment_status", "captured"),
            amount=event.get("amount", 0.0),
            currency=event.get("currency", "INR"),
            purchased_at=datetime.utcnow(),
            is_verified=True,
            confirmation_sent=False,
            reminders_sent=[],
            post_workshop_sent=False,
            pre_call_page_sent=False,
            metadata=event.get("metadata", {}),
        )

        try:
            await retry_save(purchase, logger=self.logger)
            self.logger.info(
                f"Purchase record saved successfully. ID: {str(purchase.id)}"
            )
        except Exception as e:
            self.logger.error(
                f"Failed to save purchase record for {user_phone}: {str(e)}"
            )
            return {"error": "Failed to save purchase record"}

        return {
            "status": "registered",
            "purchase_id": str(purchase.id),
            "message": (
                f"Purchase registered successfully. Confirmation message "
                f"will be sent in {settings.CONFIRMATION_DELAY_MINUTES} minutes."
            ),
            "workshop_title": workshop.title,
            "workshop_datetime": workshop.workshop_datetime.isoformat(),
        }

    async def send_confirmation_message(
        self,
        purchase: PurchaseDocument,
        workshop: WorkshopDocument,
    ) -> Dict:
        """
        Send the confirmation WhatsApp message with group link button.

        This is triggered ~10 minutes after purchase verification.

        Arguments:
            purchase: The verified purchase document
            workshop: The workshop document with group link and details

        Returns:
            dict: Send result with status and message_id
        """
        self.logger.info(
            f"Sending confirmation message to {purchase.user_phone} "
            f"for workshop '{workshop.title}'"
        )

        # Step 1: Build the confirmation message
        group_link = workshop.group_link or settings.WORKSHOP_GROUP_LINK
        message_body = MessageTemplates.get_confirmation_message(
            user_name=purchase.user_name,
            workshop_title=workshop.title,
            workshop_datetime=workshop.workshop_datetime,
            group_link=group_link,
        )

        # Step 2: Send via WhatsApp
        result = await self.whatsapp_service.send_text_message(
            phone_number=purchase.user_phone,
            message_body=message_body,
        )

        # Step 3: Log the notification
        notification_log = NotificationLogDocument(
            purchase_id=str(purchase.id),
            user_phone=purchase.user_phone,
            notification_type="confirmation",
            channel="whatsapp",
            status=result.get("status", "unknown"),
            message_content=message_body,
            external_message_id=result.get("message_id", ""),
            sent_at=datetime.utcnow(),
            error_detail=str(result.get("error", "")) if result.get("status") == "failed" else "",
        )

        try:
            await retry_save(notification_log, logger=self.logger)
        except Exception as e:
            self.logger.error(
                f"Failed to save notification log for confirmation: {str(e)}"
            )

        # Step 4: Update the purchase record
        if result.get("status") == "sent":
            purchase.confirmation_sent = True
            purchase.confirmation_sent_at = datetime.utcnow()
            try:
                await retry_save(purchase, logger=self.logger)
                self.logger.info(
                    f"Confirmation sent and purchase record updated for {purchase.user_phone}"
                )
            except Exception as e:
                self.logger.error(
                    f"Failed to update purchase record after confirmation: {str(e)}"
                )

        return result

    async def send_reminder_message(
        self,
        purchase: PurchaseDocument,
        workshop: WorkshopDocument,
        reminder_type: str,
    ) -> Dict:
        """
        Send a reminder WhatsApp message for an upcoming workshop.

        Arguments:
            purchase: The purchase document for the participant
            workshop: The workshop document with event details
            reminder_type: Identifier for the reminder window
                (e.g., "2_days", "1_day", "3_hours", "15_min", "10_min_after")

        Returns:
            dict: Send result with status
        """
        self.logger.info(
            f"Sending '{reminder_type}' reminder to {purchase.user_phone} "
            f"for workshop '{workshop.title}'"
        )

        # Step 1: Build the appropriate reminder message
        group_link = workshop.group_link or settings.WORKSHOP_GROUP_LINK
        message_body = MessageTemplates.get_reminder_message(
            user_name=purchase.user_name,
            workshop_title=workshop.title,
            workshop_datetime=workshop.workshop_datetime,
            reminder_type=reminder_type,
            group_link=group_link,
        )

        # Step 2: Send via WhatsApp
        result = await self.whatsapp_service.send_text_message(
            phone_number=purchase.user_phone,
            message_body=message_body,
        )

        # Step 3: Log the notification
        notification_log = NotificationLogDocument(
            purchase_id=str(purchase.id),
            user_phone=purchase.user_phone,
            notification_type=f"reminder_{reminder_type}",
            channel="whatsapp",
            status=result.get("status", "unknown"),
            message_content=message_body,
            external_message_id=result.get("message_id", ""),
            sent_at=datetime.utcnow(),
            error_detail=str(result.get("error", "")) if result.get("status") == "failed" else "",
        )

        try:
            await retry_save(notification_log, logger=self.logger)
        except Exception as e:
            self.logger.error(
                f"Failed to save notification log for reminder: {str(e)}"
            )

        # Step 4: Mark this reminder as sent on the purchase record
        if result.get("status") == "sent":
            if reminder_type not in purchase.reminders_sent:
                purchase.reminders_sent.append(reminder_type)
            try:
                await retry_save(purchase, logger=self.logger)
            except Exception as e:
                self.logger.error(
                    f"Failed to update purchase reminders_sent: {str(e)}"
                )

        return result

    async def send_reminder_call(
        self,
        purchase: PurchaseDocument,
        workshop: WorkshopDocument,
    ) -> Dict:
        """
        Place a reminder voice call 5 minutes before the workshop.

        Arguments:
            purchase: The purchase document for the participant
            workshop: The workshop document with event details

        Returns:
            dict: Call result with status and call_id
        """
        self.logger.info(
            f"Placing 5-min reminder call to {purchase.user_phone} "
            f"for workshop '{workshop.title}'"
        )

        # Step 1: Place the call
        result = await self.calling_service.place_reminder_call(
            phone_number=purchase.user_phone,
            user_name=purchase.user_name,
            workshop_title=workshop.title,
        )

        # Step 2: Log the notification
        notification_log = NotificationLogDocument(
            purchase_id=str(purchase.id),
            user_phone=purchase.user_phone,
            notification_type="call_5_min",
            channel="call",
            status=result.get("status", "unknown"),
            message_content=f"5-min reminder call for '{workshop.title}'",
            external_message_id=result.get("call_id", ""),
            sent_at=datetime.utcnow(),
            error_detail=str(result.get("error", "")) if result.get("status") == "failed" else "",
        )

        try:
            await retry_save(notification_log, logger=self.logger)
        except Exception as e:
            self.logger.error(
                f"Failed to save notification log for reminder call: {str(e)}"
            )

        # Step 3: Mark call reminder as sent
        if result.get("status") == "sent":
            if "5_min_call" not in purchase.reminders_sent:
                purchase.reminders_sent.append("5_min_call")
            try:
                await retry_save(purchase, logger=self.logger)
            except Exception as e:
                self.logger.error(
                    f"Failed to update purchase reminders_sent for call: {str(e)}"
                )

        return result

    async def send_post_workshop_message(
        self,
        purchase: PurchaseDocument,
        workshop: WorkshopDocument,
    ) -> Dict:
        """
        Send the post-workshop follow-up message containing the application form.

        This is sent 1 day after the workshop ends.

        Arguments:
            purchase: The purchase document for the participant
            workshop: The workshop document

        Returns:
            dict: Send result with status
        """
        self.logger.info(
            f"Sending post-workshop follow-up to {purchase.user_phone} "
            f"for workshop '{workshop.title}'"
        )

        # Step 1: Build the post-workshop message
        application_form_url = (
            workshop.application_form_url or settings.APPLICATION_FORM_URL
        )
        pre_call_page_url = (
            workshop.pre_call_page_url or settings.PRE_CALL_PAGE_URL
        )
        message_body = MessageTemplates.get_post_workshop_message(
            user_name=purchase.user_name,
            workshop_title=workshop.title,
            application_form_url=application_form_url,
            pre_call_page_url=pre_call_page_url,
        )

        # Step 2: Send via WhatsApp
        result = await self.whatsapp_service.send_text_message(
            phone_number=purchase.user_phone,
            message_body=message_body,
        )

        # Step 3: Log the notification
        notification_log = NotificationLogDocument(
            purchase_id=str(purchase.id),
            user_phone=purchase.user_phone,
            notification_type="post_workshop",
            channel="whatsapp",
            status=result.get("status", "unknown"),
            message_content=message_body,
            external_message_id=result.get("message_id", ""),
            sent_at=datetime.utcnow(),
            error_detail=str(result.get("error", "")) if result.get("status") == "failed" else "",
        )

        try:
            await retry_save(notification_log, logger=self.logger)
        except Exception as e:
            self.logger.error(
                f"Failed to save notification log for post-workshop: {str(e)}"
            )

        # Step 4: Update purchase record
        if result.get("status") == "sent":
            purchase.post_workshop_sent = True
            purchase.pre_call_page_sent = True
            try:
                await retry_save(purchase, logger=self.logger)
            except Exception as e:
                self.logger.error(
                    f"Failed to update purchase for post-workshop: {str(e)}"
                )

        return result

    async def get_purchase_status(self, user_phone: str) -> Dict:
        """
        Retrieve the current notification status for a given phone number.

        Arguments:
            user_phone: The phone number to look up

        Returns:
            dict: Purchase and notification status or error
        """
        self.logger.info(f"Looking up purchase status for {user_phone}")

        try:
            purchases = await PurchaseDocument.find(
                PurchaseDocument.user_phone == user_phone,
            ).to_list()
        except Exception as e:
            self.logger.error(
                f"Error querying purchases for {user_phone}: {str(e)}"
            )
            return {"error": "Internal server error"}

        if not purchases:
            return {"status": "not_found", "message": "No purchases found for this phone number"}

        purchases_data = []
        for p in purchases:
            purchases_data.append({
                "purchase_id": str(p.id),
                "workshop_id": p.workshop_id,
                "user_name": p.user_name,
                "purchased_at": p.purchased_at.isoformat(),
                "is_verified": p.is_verified,
                "confirmation_sent": p.confirmation_sent,
                "reminders_sent": p.reminders_sent,
                "post_workshop_sent": p.post_workshop_sent,
                "pre_call_page_sent": p.pre_call_page_sent,
            })

        return {
            "status": "found",
            "purchases": purchases_data,
        }