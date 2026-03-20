# src/service/scheduler_service.py
"""
Scheduler service for processing timed notifications.

Runs as periodic jobs via APScheduler and handles:
    1. Pending confirmations (10 min after purchase)
    2. Pre-workshop reminders (2 days, 1 day, 3 hours, 15 min before)
    3. Pre-workshop call (5 min before)
    4. Post-workshop message (10 min after)
    5. Post-workshop follow-up with application form (1 day after)
"""

import logging
from datetime import datetime, timedelta
from typing import List, Tuple

from src.config import settings
from src.repository.models import PurchaseDocument, WorkshopDocument
from src.repository.db import retry_save
from src.service.whatsapp import WhatsAppService
from src.service.calling import CallingService
from src.templates.messages import MessageTemplates


# Reminder windows: (reminder_type, timedelta_before_workshop, channel)
# Negative timedelta means AFTER the workshop
REMINDER_WINDOWS: List[Tuple[str, timedelta, str]] = [
    ("2_days", timedelta(days=2), "whatsapp"),
    ("1_day", timedelta(days=1), "whatsapp"),
    ("3_hours", timedelta(hours=3), "whatsapp"),
    ("15_min", timedelta(minutes=15), "whatsapp"),
    ("5_min_call", timedelta(minutes=5), "call"),
    ("10_min_after", timedelta(minutes=-10), "whatsapp"),
]

# Post-workshop follow-up window
POST_WORKSHOP_FOLLOWUP_DELAY = timedelta(days=1)


class SchedulerService:
    """
    Service that processes timed notification jobs.

    Called periodically by APScheduler to check for pending
    confirmations, reminders, and follow-ups.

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
        self.logger.info("SchedulerService initialized")

    async def process_pending_confirmations(self) -> None:
        """
        Process purchases that haven't received their confirmation message yet.

        Logic:
            - Find all verified purchases where confirmation_sent is False
            - Check if at least CONFIRMATION_DELAY_MINUTES have passed since purchase
            - Send confirmation message with group link
            - Update the purchase record
        """
        self.logger.debug("Running pending confirmations check...")

        now = datetime.utcnow()
        confirmation_cutoff = now - timedelta(
            minutes=settings.CONFIRMATION_DELAY_MINUTES
        )

        try:
            # Step 1: Find unconfirmed purchases past the delay window
            pending_purchases = await PurchaseDocument.find(
                PurchaseDocument.is_verified == True,
                PurchaseDocument.confirmation_sent == False,
                PurchaseDocument.purchased_at <= confirmation_cutoff,
            ).to_list()
        except Exception as e:
            self.logger.error(
                f"Error querying pending confirmations: {str(e)}"
            )
            return

        if not pending_purchases:
            self.logger.debug("No pending confirmations to process")
            return

        self.logger.info(
            f"Found {len(pending_purchases)} pending confirmations to process"
        )

        for purchase in pending_purchases:
            # Step 2: Load the workshop for this purchase
            try:
                workshop = await WorkshopDocument.find_one(
                    WorkshopDocument.workshop_id == purchase.workshop_id,
                )
            except Exception as e:
                self.logger.error(
                    f"Error loading workshop {purchase.workshop_id}: {str(e)}"
                )
                continue

            if not workshop:
                self.logger.warning(
                    f"Workshop {purchase.workshop_id} not found for purchase "
                    f"{str(purchase.id)}. Skipping confirmation."
                )
                continue

            # Step 3: Build and send the confirmation message
            group_link = workshop.group_link or settings.WORKSHOP_GROUP_LINK
            message_body = MessageTemplates.get_confirmation_message(
                user_name=purchase.user_name,
                workshop_title=workshop.title,
                workshop_datetime=workshop.workshop_datetime,
                group_link=group_link,
            )

            result = await self.whatsapp_service.send_text_message(
                phone_number=purchase.user_phone,
                message_body=message_body,
            )

            # Step 4: Log and update
            if result.get("status") == "sent":
                purchase.confirmation_sent = True
                purchase.confirmation_sent_at = datetime.utcnow()
                try:
                    await retry_save(purchase, logger=self.logger)
                    self.logger.info(
                        f"Confirmation sent to {purchase.user_phone} for "
                        f"workshop '{workshop.title}'"
                    )
                except Exception as e:
                    self.logger.error(
                        f"Failed to update purchase after confirmation: {str(e)}"
                    )
            else:
                self.logger.error(
                    f"Failed to send confirmation to {purchase.user_phone}: "
                    f"{result.get('error', 'Unknown error')}"
                )

    async def process_workshop_reminders(self) -> None:
        """
        Process pre-workshop reminders and the 10-min-after-workshop message.

        For each active workshop, checks all registered purchases against
        each reminder window. Sends WhatsApp messages or places calls
        as appropriate.

        Reminder schedule:
            - 2 days before workshop: WhatsApp message
            - 1 day before workshop: WhatsApp message
            - 3 hours before workshop: WhatsApp message
            - 15 minutes before workshop: WhatsApp message
            - 5 minutes before workshop: Voice call
            - 10 minutes after workshop starts: WhatsApp message
        """
        self.logger.debug("Running workshop reminders check...")

        now = datetime.utcnow()

        # Step 1: Load all active workshops
        try:
            active_workshops = await WorkshopDocument.find(
                WorkshopDocument.is_active == True,
            ).to_list()
        except Exception as e:
            self.logger.error(
                f"Error querying active workshops: {str(e)}"
            )
            return

        if not active_workshops:
            self.logger.debug("No active workshops found")
            return

        for workshop in active_workshops:
            workshop_dt = workshop.workshop_datetime

            # Step 2: For each reminder window, check if we're in the send window
            for reminder_type, time_delta, channel in REMINDER_WINDOWS:

                if time_delta.total_seconds() >= 0:
                    # Pre-workshop reminder: send window opens when we're
                    # within the time_delta of the workshop and closes at workshop time
                    trigger_time = workshop_dt - time_delta
                    # Allow a 5-minute window for the scheduler to pick it up
                    window_start = trigger_time - timedelta(minutes=2)
                    window_end = trigger_time + timedelta(minutes=3)
                else:
                    # Post-workshop (10 min after): trigger is after workshop start
                    trigger_time = workshop_dt + abs(time_delta)
                    window_start = trigger_time - timedelta(minutes=2)
                    window_end = trigger_time + timedelta(minutes=3)

                # Check if current time is within the send window
                if not (window_start <= now <= window_end):
                    continue

                self.logger.info(
                    f"Reminder window active: '{reminder_type}' for "
                    f"workshop '{workshop.title}'"
                )

                # Step 3: Get all confirmed purchases for this workshop
                # that haven't received this reminder yet
                try:
                    purchases = await PurchaseDocument.find(
                        PurchaseDocument.workshop_id == workshop.workshop_id,
                        PurchaseDocument.is_verified == True,
                        PurchaseDocument.confirmation_sent == True,
                    ).to_list()
                except Exception as e:
                    self.logger.error(
                        f"Error querying purchases for workshop "
                        f"{workshop.workshop_id}: {str(e)}"
                    )
                    continue

                for purchase in purchases:
                    # Skip if this reminder was already sent
                    if reminder_type in purchase.reminders_sent:
                        continue

                    if channel == "whatsapp":
                        # Step 4a: Send WhatsApp reminder
                        group_link = workshop.group_link or settings.WORKSHOP_GROUP_LINK
                        message_body = MessageTemplates.get_reminder_message(
                            user_name=purchase.user_name,
                            workshop_title=workshop.title,
                            workshop_datetime=workshop.workshop_datetime,
                            reminder_type=reminder_type,
                            group_link=group_link,
                        )

                        result = await self.whatsapp_service.send_text_message(
                            phone_number=purchase.user_phone,
                            message_body=message_body,
                        )

                    elif channel == "call":
                        # Step 4b: Place reminder call
                        result = await self.calling_service.place_reminder_call(
                            phone_number=purchase.user_phone,
                            user_name=purchase.user_name,
                            workshop_title=workshop.title,
                        )

                    else:
                        self.logger.warning(
                            f"Unknown channel '{channel}' for reminder "
                            f"'{reminder_type}'. Skipping."
                        )
                        continue

                    # Step 5: Update purchase record
                    if result.get("status") == "sent":
                        if reminder_type not in purchase.reminders_sent:
                            purchase.reminders_sent.append(reminder_type)
                        try:
                            await retry_save(purchase, logger=self.logger)
                            self.logger.info(
                                f"Reminder '{reminder_type}' sent to "
                                f"{purchase.user_phone}"
                            )
                        except Exception as e:
                            self.logger.error(
                                f"Failed to update purchase reminders_sent: "
                                f"{str(e)}"
                            )
                    else:
                        self.logger.error(
                            f"Failed to send '{reminder_type}' reminder to "
                            f"{purchase.user_phone}: "
                            f"{result.get('error', 'Unknown error')}"
                        )

    async def process_post_workshop_followups(self) -> None:
        """
        Process post-workshop follow-up messages sent 1 day after the workshop.

        Sends a message containing the application form URL and the
        pre-call objection-handling page link.
        """
        self.logger.debug("Running post-workshop follow-ups check...")

        now = datetime.utcnow()

        # Step 1: Find workshops that ended more than 1 day ago
        try:
            active_workshops = await WorkshopDocument.find(
                WorkshopDocument.is_active == True,
            ).to_list()
        except Exception as e:
            self.logger.error(
                f"Error querying workshops for follow-ups: {str(e)}"
            )
            return

        for workshop in active_workshops:
            # Calculate when the workshop ended
            workshop_end_time = workshop.workshop_datetime + timedelta(
                minutes=workshop.duration_minutes
            )
            followup_trigger_time = workshop_end_time + POST_WORKSHOP_FOLLOWUP_DELAY

            # Check if we're in the follow-up window (within 30 min of trigger)
            window_start = followup_trigger_time - timedelta(minutes=5)
            window_end = followup_trigger_time + timedelta(minutes=30)

            if not (window_start <= now <= window_end):
                continue

            self.logger.info(
                f"Post-workshop follow-up window active for '{workshop.title}'"
            )

            # Step 2: Get all confirmed purchases that haven't had follow-up
            try:
                purchases = await PurchaseDocument.find(
                    PurchaseDocument.workshop_id == workshop.workshop_id,
                    PurchaseDocument.is_verified == True,
                    PurchaseDocument.post_workshop_sent == False,
                ).to_list()
            except Exception as e:
                self.logger.error(
                    f"Error querying purchases for follow-up: {str(e)}"
                )
                continue

            for purchase in purchases:
                # Step 3: Build and send the follow-up message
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

                result = await self.whatsapp_service.send_text_message(
                    phone_number=purchase.user_phone,
                    message_body=message_body,
                )

                # Step 4: Update purchase record
                if result.get("status") == "sent":
                    purchase.post_workshop_sent = True
                    purchase.pre_call_page_sent = True
                    try:
                        await retry_save(purchase, logger=self.logger)
                        self.logger.info(
                            f"Post-workshop follow-up sent to "
                            f"{purchase.user_phone}"
                        )
                    except Exception as e:
                        self.logger.error(
                            f"Failed to update purchase for follow-up: "
                            f"{str(e)}"
                        )
                else:
                    self.logger.error(
                        f"Failed to send post-workshop follow-up to "
                        f"{purchase.user_phone}: "
                        f"{result.get('error', 'Unknown error')}"
                    )