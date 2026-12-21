# Modified from CaseCite by SmartProBono Counsel.
# Upstream copyright 2026 Thomas Unise. See LICENSE and NOTICE.md.
"""Email delivery service (SendGrid or TLS-protected SMTP).

Builds and sends transactional email. The SendGrid client performs synchronous
HTTP, so sends are dispatched via ``asyncio.to_thread`` to stay off the event
loop. Nothing in this module ever logs a reset token or a reset URL.
"""

from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl
from email.message import EmailMessage
from html import escape

from app.config import settings

logger = logging.getLogger(__name__)


def build_password_reset_html(reset_url: str) -> str:
    """Render the password-reset email body."""
    reset_url = escape(reset_url, quote=True)
    return f"""
                    <!DOCTYPE html>
                    <html>
                    <head>
                        <style>
                            body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                            .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                            .button {{ display: inline-block; padding: 12px 24px; background: #1a365d; color: white; text-decoration: none; border-radius: 6px; }}
                            .footer {{ margin-top: 30px; font-size: 12px; color: #666; }}
                        </style>
                    </head>
                    <body>
                        <div class="container">
                            <h1>Password Reset Request</h1>
                            <p>We received a request to reset your password. Click the button below to set a new password:</p>
                            <p><a href="{reset_url}" class="button">Reset Password</a></p>
                            <p>This link expires in 1 hour.</p>
                            <p>If you didn't request this, you can safely ignore this email.</p>
                            <div class="footer">
                                <p>&copy; {settings.app_display_name}. All rights reserved.</p>
                            </div>
                        </div>
                    </body>
                    </html>
                """


def _send_via_sendgrid(sendgrid_key: str, to_email: str, subject: str, html_content: str) -> None:
    """Blocking SendGrid send (call via ``asyncio.to_thread``)."""
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail

    message = Mail(
        from_email=settings.noreply_email,
        to_emails=to_email,
        subject=subject,
        html_content=html_content,
    )
    SendGridAPIClient(sendgrid_key).send(message)


def email_backend() -> str:
    backend = settings.email_backend
    if backend == "auto":
        return "sendgrid" if settings.sendgrid_api_key else "disabled"
    return backend


def email_enabled() -> bool:
    return email_backend() != "disabled"


def _send_via_smtp(to_email: str, subject: str, html_content: str) -> None:
    """Require certificate-verified TLS before authenticating or sending mail."""
    message = EmailMessage()
    message["From"] = settings.noreply_email
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content("Please view the HTML version of this message.")
    message.add_alternative(html_content, subtype="html")
    context = ssl.create_default_context()
    options = {
        "host": settings.smtp_host,
        "port": settings.smtp_port,
        "timeout": settings.smtp_timeout,
    }
    if settings.smtp_security == "tls":
        connection = smtplib.SMTP_SSL(**options, context=context)
    else:
        connection = smtplib.SMTP(**options)
    with connection as client:
        if settings.smtp_security == "starttls":
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        client.send_message(message)


async def send_transactional_email(to_email: str, subject: str, html_content: str) -> None:
    """Deliver off the event loop; caller handles delivery failure."""
    backend = email_backend()
    if backend == "smtp":
        await asyncio.to_thread(_send_via_smtp, to_email, subject, html_content)
    elif backend == "sendgrid" and settings.sendgrid_api_key:
        await asyncio.to_thread(
            _send_via_sendgrid, settings.sendgrid_api_key, to_email, subject, html_content
        )
    else:
        raise RuntimeError("Email delivery is not configured")


async def send_password_reset_email(to_email: str, reset_url: str) -> bool:
    """Return True on delivery; never expose recipients, URLs or provider errors."""
    if not email_enabled():
        logger.warning("Email not configured - cannot send password reset email")
        return False
    try:
        await send_transactional_email(
            to_email,
            f"Reset your {settings.app_display_name} password",
            build_password_reset_html(reset_url),
        )
        logger.info("Password reset email sent")
        return True
    except Exception as e:
        logger.error("Failed to send password reset email: %s", type(e).__name__)
        return False
