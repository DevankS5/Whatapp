# src/service/whatsapp.py
"""
WhatsApp Business API integration service.

Handles sending text messages and interactive messages (with buttons)
via the Meta Cloud API. All external calls are wrapped in try/except
with contextual logging for operational observability.
"""

import logging
from typing import Optional, Dict, List

import httpx

from src.config import settings


class WhatsAppService:
    """
    Service for sending WhatsApp messages via Meta Cloud API.

    Dependencies are passed in the constructor for explicit wiring.

    Arguments:
        logger: Logger instance for operational logging
    """

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.api_url = (
            f"{settings.WHATSAPP_API_URL}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        )
        self.headers = {
            "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        }
        self.logger.info("WhatsAppService constructed with API endpoint configured")

    async def send_text_message(
        self,
        phone_number: str,
        message_body: str,
    ) -> Dict:
        """
        Send a plain text WhatsApp message to a phone number.

        Arguments:
            phone_number: Recipient phone number with country code (no + prefix for API)
            message_body: The text content to send

        Returns:
            dict: API response containing message ID and status, or error details
        """
        # Strip leading '+' if present - Meta API expects digits only
        clean_phone = phone_number.lstrip("+")

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "text",
            "text": {
                "preview_url": True,
                "body": message_body,
            },
        }

        self.logger.info(
            f"Sending text message to {clean_phone}: "
            f"{message_body[:80]}..."
        )

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=self.headers,
                )
                response_data = response.json()

            if response.status_code == 200:
                message_id = (
                    response_data.get("messages", [{}])[0].get("id", "unknown")
                )
                self.logger.info(
                    f"Text message sent successfully to {clean_phone}. "
                    f"Message ID: {message_id}"
                )
                return {
                    "status": "sent",
                    "message_id": message_id,
                    "response": response_data,
                }
            else:
                self.logger.error(
                    f"WhatsApp API returned status {response.status_code} "
                    f"for {clean_phone}: {response_data}"
                )
                return {
                    "status": "failed",
                    "error": response_data,
                    "status_code": response.status_code,
                }

        except Exception as e:
            self.logger.error(
                f"Exception sending text message to {clean_phone}: {str(e)}"
            )
            return {
                "status": "failed",
                "error": str(e),
            }

    async def send_interactive_button_message(
        self,
        phone_number: str,
        body_text: str,
        buttons: List[Dict[str, str]],
        header_text: Optional[str] = None,
        footer_text: Optional[str] = None,
    ) -> Dict:
        """
        Send an interactive message with action buttons on WhatsApp.

        Arguments:
            phone_number: Recipient phone number with country code
            body_text: Main message body text
            buttons: List of button dicts, each with 'id' and 'title' keys
            header_text: Optional header text above the body
            footer_text: Optional footer text below the body

        Returns:
            dict: API response with message ID and status, or error details
        """
        clean_phone = phone_number.lstrip("+")

        # Build button rows - WhatsApp allows max 3 buttons
        button_rows = []
        for btn in buttons[:3]:
            button_rows.append({
                "type": "reply",
                "reply": {
                    "id": btn.get("id", "btn_default"),
                    "title": btn.get("title", "Click")[:20],  # Max 20 chars
                },
            })

        interactive_payload = {
            "type": "button",
            "body": {
                "text": body_text,
            },
            "action": {
                "buttons": button_rows,
            },
        }

        if header_text:
            interactive_payload["header"] = {
                "type": "text",
                "text": header_text,
            }

        if footer_text:
            interactive_payload["footer"] = {
                "text": footer_text,
            }

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "interactive",
            "interactive": interactive_payload,
        }

        self.logger.info(
            f"Sending interactive button message to {clean_phone}"
        )

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=self.headers,
                )
                response_data = response.json()

            if response.status_code == 200:
                message_id = (
                    response_data.get("messages", [{}])[0].get("id", "unknown")
                )
                self.logger.info(
                    f"Interactive message sent successfully to {clean_phone}. "
                    f"Message ID: {message_id}"
                )
                return {
                    "status": "sent",
                    "message_id": message_id,
                    "response": response_data,
                }
            else:
                self.logger.error(
                    f"WhatsApp API returned status {response.status_code} "
                    f"for interactive message to {clean_phone}: {response_data}"
                )
                return {
                    "status": "failed",
                    "error": response_data,
                    "status_code": response.status_code,
                }

        except Exception as e:
            self.logger.error(
                f"Exception sending interactive message to {clean_phone}: {str(e)}"
            )
            return {
                "status": "failed",
                "error": str(e),
            }

    async def send_template_message(
        self,
        phone_number: str,
        template_name: str,
        language_code: str = "en",
        components: Optional[List[Dict]] = None,
    ) -> Dict:
        """
        Send a pre-approved WhatsApp template message.

        Arguments:
            phone_number: Recipient phone number with country code
            template_name: Name of the approved template
            language_code: Language code for the template (default: "en")
            components: Optional list of template components with parameters

        Returns:
            dict: API response with message ID and status, or error details
        """
        clean_phone = phone_number.lstrip("+")

        template_payload = {
            "name": template_name,
            "language": {
                "code": language_code,
            },
        }

        if components:
            template_payload["components"] = components

        payload = {
            "messaging_product": "whatsapp",
            "to": clean_phone,
            "type": "template",
            "template": template_payload,
        }

        self.logger.info(
            f"Sending template message '{template_name}' to {clean_phone}"
        )

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=self.headers,
                )
                response_data = response.json()

            if response.status_code == 200:
                message_id = (
                    response_data.get("messages", [{}])[0].get("id", "unknown")
                )
                self.logger.info(
                    f"Template message sent successfully to {clean_phone}. "
                    f"Message ID: {message_id}"
                )
                return {
                    "status": "sent",
                    "message_id": message_id,
                    "response": response_data,
                }
            else:
                self.logger.error(
                    f"WhatsApp API returned status {response.status_code} "
                    f"for template message to {clean_phone}: {response_data}"
                )
                return {
                    "status": "failed",
                    "error": response_data,
                    "status_code": response.status_code,
                }

        except Exception as e:
            self.logger.error(
                f"Exception sending template message to {clean_phone}: {str(e)}"
            )
            return {
                "status": "failed",
                "error": str(e),
            }