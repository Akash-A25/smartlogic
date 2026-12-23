"""Email notifications for SmartLogix account events."""

import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Literal

from dotenv import load_dotenv


load_dotenv()


class EmailDeliveryError(RuntimeError):
    """Raised when account notification email cannot be delivered."""


def send_account_created_email(
    email: str,
    name: str,
    role: Literal["customer", "admin"],
) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    sender = os.getenv("SMTP_FROM", "").strip()
    if not host or not sender:
        raise EmailDeliveryError(
            "Email notifications are not configured. Set SMTP_HOST and SMTP_FROM."
        )

    try:
        port = int(os.getenv("SMTP_PORT", "587"))
        timeout = float(os.getenv("SMTP_TIMEOUT_SECONDS", "15"))
    except ValueError as error:
        raise EmailDeliveryError("SMTP_PORT and SMTP_TIMEOUT_SECONDS must be numeric.") from error

    use_ssl = os.getenv("SMTP_USE_SSL", "false").strip().lower() in {"1", "true", "yes"}
    use_tls = os.getenv("SMTP_USE_TLS", "true").strip().lower() in {"1", "true", "yes"}
    if use_ssl and use_tls:
        raise EmailDeliveryError("Enable either SMTP_USE_SSL or SMTP_USE_TLS, not both.")

    message = EmailMessage()
    message["Subject"] = "Your SmartLogix account is ready"
    message["From"] = sender
    message["To"] = email.strip()
    destination = "customer product page" if role == "customer" else "admin dashboard"
    message.set_content(
        f"Hello {name},\n\n"
        f"Your SmartLogix {role} account has been created successfully. "
        f"Sign in to access your {destination}.\n\n"
        "For your security, this email does not contain your password."
    )

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(
                host,
                port,
                timeout=timeout,
                context=ssl.create_default_context(),
            ) as server:
                _send_message(server, message)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as server:
                if use_tls:
                    server.starttls(context=ssl.create_default_context())
                _send_message(server, message)
    except (OSError, smtplib.SMTPException) as error:
        raise EmailDeliveryError(f"Could not deliver the account email: {error}") from error


def _send_message(server, message: EmailMessage) -> None:
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    if username:
        if not password:
            raise EmailDeliveryError("SMTP_PASSWORD is required when SMTP_USERNAME is set.")
        server.login(username, password)
    server.send_message(message)
