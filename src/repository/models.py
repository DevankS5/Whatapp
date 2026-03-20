# src/repository/models.py
"""
Beanie document models for the Workshop WhatsApp Funnel.

Three core documents:
    - PurchaseDocument: Records of user purchases from the funnel payment gateway
    - WorkshopDocument: Workshop event definitions with scheduling info
    - NotificationLogDocument: Audit trail of all sent messages and calls
"""

from datetime import datetime
from typing import Optional, Dict, List

from beanie import Document
from pydantic import Field


class PurchaseDocument(Document):
    """
    Represents a verified purchase record from the workshop funnel.

    This document is created when payment confirmation data arrives
    (e.g., via webhook or manual entry) and is the source of truth
    for whether a user has paid.

    Fields:
        user_name: Full name of the purchaser
        user_phone: WhatsApp-compatible phone number (with country code, e.g., +919876543210)
        user_email: Email address of the purchaser
        workshop_id: Reference to the WorkshopDocument this purchase is for
        payment_id: External payment gateway transaction ID
        payment_status: Status from payment gateway (e.g., "captured", "authorized")
        amount: Payment amount in smallest currency unit or decimal
        currency: Currency code (e.g., "INR", "USD")
        purchased_at: Timestamp when the payment was confirmed
        is_verified: Whether this purchase has been verified against the payment gateway
        confirmation_sent: Whether the 10-min-after-purchase confirmation was sent
        confirmation_sent_at: Timestamp when confirmation message was dispatched
        reminders_sent: List of reminder types already sent (e.g., ["2_days", "1_day"])
        post_workshop_sent: Whether the post-workshop follow-up was sent
        pre_call_page_sent: Whether the pre-call objection-handling page was sent
        metadata: Any additional data from the payment gateway or funnel
    """

    user_name: str = Field(..., description="Full name of the purchaser")
    user_phone: str = Field(
        ..., description="WhatsApp phone number with country code"
    )
    user_email: str = Field(default="", description="Email address")
    workshop_id: str = Field(
        ..., description="ID of the workshop this purchase is for"
    )
    payment_id: str = Field(
        default="", description="External payment transaction ID"
    )
    payment_status: str = Field(
        default="captured", description="Payment status from gateway"
    )
    amount: float = Field(default=0.0, description="Payment amount")
    currency: str = Field(default="INR", description="Currency code")
    purchased_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When the payment was confirmed",
    )
    is_verified: bool = Field(
        default=False,
        description="Whether purchase is verified against payment gateway",
    )
    confirmation_sent: bool = Field(
        default=False,
        description="Whether confirmation WhatsApp message was sent",
    )
    confirmation_sent_at: Optional[datetime] = Field(
        default=None,
        description="When the confirmation message was dispatched",
    )
    reminders_sent: List[str] = Field(
        default_factory=list,
        description="List of reminder types already sent",
    )
    post_workshop_sent: bool = Field(
        default=False,
        description="Whether post-workshop follow-up was sent",
    )
    pre_call_page_sent: bool = Field(
        default=False,
        description="Whether pre-call objection page was sent",
    )
    metadata: Dict[str, str] = Field(
        default_factory=dict,
        description="Additional data from payment gateway or funnel",
    )

    class Settings:
        name = "purchases"


class WorkshopDocument(Document):
    """
    Represents a workshop event with scheduling information.

    Fields:
        workshop_id: Unique identifier for the workshop
        title: Display title of the workshop
        description: Brief description of the workshop content
        workshop_datetime: Scheduled start time of the workshop (UTC)
        duration_minutes: Expected duration of the workshop in minutes
        group_link: WhatsApp group invite link for this workshop
        application_form_url: URL for the post-workshop application form
        pre_call_page_url: URL for the pre-call objection-handling page
        is_active: Whether this workshop is currently active
        created_at: When this workshop record was created
    """

    workshop_id: str = Field(
        ..., description="Unique identifier for the workshop"
    )
    title: str = Field(..., description="Display title of the workshop")
    description: str = Field(
        default="", description="Brief description of the workshop"
    )
    workshop_datetime: datetime = Field(
        ..., description="Scheduled start time (UTC)"
    )
    duration_minutes: int = Field(
        default=120, description="Duration in minutes"
    )
    group_link: str = Field(
        default="", description="WhatsApp group invite link"
    )
    application_form_url: str = Field(
        default="", description="Post-workshop application form URL"
    )
    pre_call_page_url: str = Field(
        default="", description="Pre-call objection-handling page URL"
    )
    is_active: bool = Field(
        default=True, description="Whether this workshop is active"
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Record creation timestamp",
    )

    class Settings:
        name = "workshops"


class NotificationLogDocument(Document):
    """
    Audit log for every notification sent (WhatsApp message or phone call).

    Fields:
        purchase_id: Reference to the PurchaseDocument
        user_phone: Phone number the notification was sent to
        notification_type: Type identifier (e.g., "confirmation", "reminder_2_days", "call_5_min")
        channel: Delivery channel ("whatsapp" or "call")
        status: Delivery status ("sent", "failed", "delivered", "read")
        message_content: The actual message body or call script summary
        external_message_id: ID returned by the WhatsApp/Calling API
        sent_at: Timestamp when the notification was dispatched
        error_detail: Error message if the notification failed
    """

    purchase_id: str = Field(
        ..., description="Reference to the purchase record"
    )
    user_phone: str = Field(
        ..., description="Phone number notified"
    )
    notification_type: str = Field(
        ..., description="Type identifier for the notification"
    )
    channel: str = Field(
        default="whatsapp", description="Delivery channel"
    )
    status: str = Field(
        default="sent", description="Delivery status"
    )
    message_content: str = Field(
        default="", description="Message body or call script summary"
    )
    external_message_id: str = Field(
        default="", description="ID from WhatsApp/Calling API"
    )
    sent_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="When notification was dispatched",
    )
    error_detail: str = Field(
        default="", description="Error message if failed"
    )

    class Settings:
        name = "notification_logs"