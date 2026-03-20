# src/templates/messages.py
"""
WhatsApp message templates for the workshop funnel.

All message templates are centralized here for easy editing
and consistency across the notification lifecycle.
"""

from datetime import datetime


class MessageTemplates:
    """
    Static methods that generate formatted message strings
    for each stage of the workshop notification lifecycle.
    """

    @staticmethod
    def get_confirmation_message(
        user_name: str,
        workshop_title: str,
        workshop_datetime: datetime,
        group_link: str,
    ) -> str:
        """
        Generate the confirmation message sent 10 minutes after purchase.

        Arguments:
            user_name: Participant's name
            workshop_title: Title of the workshop
            workshop_datetime: Scheduled workshop start time
            group_link: WhatsApp group invite link

        Returns:
            str: Formatted confirmation message
        """
        formatted_date = workshop_datetime.strftime("%A, %B %d, %Y")
        formatted_time = workshop_datetime.strftime("%I:%M %p")

        return (
            f"🎉 *Congratulations {user_name}!*\n"
            f"\n"
            f"Your spot in *{workshop_title}* is confirmed! ✅\n"
            f"\n"
            f"📅 *Date:* {formatted_date}\n"
            f"🕐 *Time:* {formatted_time} UTC\n"
            f"\n"
            f"👇 *Join the WhatsApp group now* to stay updated and connect "
            f"with other participants:\n"
            f"\n"
            f"🔗 {group_link}\n"
            f"\n"
            f"Please join the group immediately so you don't miss any "
            f"important updates before the workshop.\n"
            f"\n"
            f"See you there! 🚀"
        )

    @staticmethod
    def get_reminder_message(
        user_name: str,
        workshop_title: str,
        workshop_datetime: datetime,
        reminder_type: str,
        group_link: str,
    ) -> str:
        """
        Generate a reminder message based on the time window.

        Arguments:
            user_name: Participant's name
            workshop_title: Title of the workshop
            workshop_datetime: Scheduled workshop start time
            reminder_type: Type of reminder (2_days, 1_day, 3_hours, 15_min, 10_min_after)
            group_link: WhatsApp group invite link

        Returns:
            str: Formatted reminder message
        """
        formatted_date = workshop_datetime.strftime("%A, %B %d, %Y")
        formatted_time = workshop_datetime.strftime("%I:%M %p")

        if reminder_type == "2_days":
            return (
                f"👋 Hey {user_name}!\n"
                f"\n"
                f"Quick reminder — *{workshop_title}* is happening in *2 days*! 📅\n"
                f"\n"
                f"📅 *Date:* {formatted_date}\n"
                f"🕐 *Time:* {formatted_time} UTC\n"
                f"\n"
                f"Make sure you've joined the WhatsApp group:\n"
                f"🔗 {group_link}\n"
                f"\n"
                f"Start preparing any questions you'd like to ask! 💡"
            )

        elif reminder_type == "1_day":
            return (
                f"⏰ Hey {user_name}!\n"
                f"\n"
                f"*{workshop_title}* is *TOMORROW*! 🔥\n"
                f"\n"
                f"📅 *Date:* {formatted_date}\n"
                f"🕐 *Time:* {formatted_time} UTC\n"
                f"\n"
                f"✅ Clear your schedule\n"
                f"✅ Find a quiet spot\n"
                f"✅ Keep a notebook ready\n"
                f"\n"
                f"Group link: 🔗 {group_link}\n"
                f"\n"
                f"Can't wait to see you! 🙌"
            )

        elif reminder_type == "3_hours":
            return (
                f"🚀 Hey {user_name}!\n"
                f"\n"
                f"*{workshop_title}* starts in just *3 HOURS*! ⏳\n"
                f"\n"
                f"🕐 *Time:* {formatted_time} UTC\n"
                f"\n"
                f"Get ready! Make sure you're in the group:\n"
                f"🔗 {group_link}\n"
                f"\n"
                f"See you very soon! 💪"
            )

        elif reminder_type == "15_min":
            return (
                f"⚡ {user_name}, we're starting in *15 MINUTES*!\n"
                f"\n"
                f"*{workshop_title}* is about to begin! 🎯\n"
                f"\n"
                f"Join now 👇\n"
                f"🔗 {group_link}\n"
                f"\n"
                f"Don't be late! 🏃‍♂️"
            )

        elif reminder_type == "10_min_after":
            return (
                f"🔴 Hey {user_name}, *{workshop_title}* has STARTED! 🔴\n"
                f"\n"
                f"We're *LIVE* right now! Join immediately:\n"
                f"🔗 {group_link}\n"
                f"\n"
                f"Don't miss out on the valuable content being shared! 📚"
            )

        else:
            # Fallback generic reminder
            return (
                f"📢 Hey {user_name}!\n"
                f"\n"
                f"Reminder for *{workshop_title}*\n"
                f"📅 {formatted_date} at {formatted_time} UTC\n"
                f"\n"
                f"🔗 {group_link}"
            )

    @staticmethod
    def get_post_workshop_message(
        user_name: str,
        workshop_title: str,
        application_form_url: str,
        pre_call_page_url: str,
    ) -> str:
        """
        Generate the post-workshop follow-up message with application form
        and pre-call page link (1 day after workshop).

        Arguments:
            user_name: Participant's name
            workshop_title: Title of the workshop
            application_form_url: URL for the application/enrollment form
            pre_call_page_url: URL for the pre-call objection-handling page

        Returns:
            str: Formatted post-workshop message
        """
        return (
            f"👋 Hey {user_name}!\n"
            f"\n"
            f"Thank you so much for attending *{workshop_title}*! 🙏\n"
            f"\n"
            f"We hope you found it valuable and got some amazing insights. "
            f"Now it's time to take the *next step*! 🚀\n"
            f"\n"
            f"📋 *Fill out the application form* to move forward:\n"
            f"🔗 {application_form_url}\n"
            f"\n"
            f"Before your strategy call, please visit this page where we've "
            f"addressed common questions and what to expect:\n"
            f"📞 *Pre-Call Page:* {pre_call_page_url}\n"
            f"\n"
            f"This will help you get the most out of our conversation and "
            f"make sure all your concerns are addressed beforehand.\n"
            f"\n"
            f"Looking forward to helping you achieve your goals! 💪\n"
            f"\n"
            f"If you have any questions, just reply to this message."
        )