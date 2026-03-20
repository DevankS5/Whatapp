# src/service/calling.py
"""
Calling service integration for voice reminder calls.

Integrates with an external calling API (e.g., Bland.ai, Twilio, Vapi)
to place automated reminder calls 5 minutes before the workshop.
All external calls are wrapped defensively with try/except.
"""

import logging
from typing import Dict, Optional

import httpx

from src.config import settings


class CallingService:
    """
    Service for placing automated voice calls via an external calling API.

    Arguments:
        logger: Logger instance for operational logging
    """

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.api_url = settings.CALLING_API_URL
        self.api_key = settings.CALLING_API_KEY
        self.from_number = settings.CALLING_FROM_NUMBER
        self.logger.info("CallingService constructed with API endpoint configured")

    async def place_reminder_call(
        self,
        phone_number: str,
        user_name: str,
        workshop_title: str,
        call_script: Optional[str] = None,
    ) -> Dict:
        """
        Place an automated reminder call to a workshop participant.

        Arguments:
            phone_number: Recipient phone number with country code
            user_name: Name of the participant for personalization
            workshop_title: Title of the workshop for context
            call_script: Optional custom script; defaults to a standard reminder

        Returns:
            dict: Call status with external call ID or error details
        """
        if not call_script:
            call_script = (
                f"Hello {user_name}! This is a friendly reminder that the "
                f"workshop '{workshop_title}' is starting in just 5 minutes. "
                f"Please join using the WhatsApp group link that was shared "
                f"with you earlier. We look forward to seeing you there!"
            )

        clean_phone = phone_number.lstrip("+")

        # Payload for Bland.ai-style API - adapt to your provider
        payload = {
            "phone_number": f"+{clean_phone}",
            "from": self.from_number,
            "task": call_script,
            "voice": "maya",
            "reduce_latency": True,
            "wait_for_greeting": True,
            "max_duration": 2,  # Max 2 minutes
        }

        headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json",
        }

        self.logger.info(
            f"Placing reminder call to {clean_phone} for workshop '{workshop_title}'"
        )

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(
                    self.api_url,
                    json=payload,
                    headers=headers,
                )
                response_data = response.json()

            if response.status_code in (200, 201):
                call_id = response_data.get("call_id", response_data.get("id", "unknown"))
                self.logger.info(
                    f"Reminder call placed successfully to {clean_phone}. "
                    f"Call ID: {call_id}"
                )
                return {
                    "status": "sent",
                    "call_id": call_id,
                    "response": response_data,
                }
            else:
                self.logger.error(
                    f"Calling API returned status {response.status_code} "
                    f"for {clean_phone}: {response_data}"
                )
                return {
                    "status": "failed",
                    "error": response_data,
                    "status_code": response.status_code,
                }

        except Exception as e:
            self.logger.error(
                f"Exception placing reminder call to {clean_phone}: {str(e)}"
            )
            return {
                "status": "failed",
                "error": str(e),
            }