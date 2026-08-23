"""
Email Agent - MCP Server
=========================
Exposes one tool over the Model Context Protocol (MCP):
  - send_email : sends an email via SMTP with the given subject/body

Reads SMTP credentials from environment variables (see .env.example):
  SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD

Run standalone (stdio transport) with:
    python servers/email_agent.py

Normally launched as a subprocess by the orchestrator
(orchestrator/coordinator.py).
"""

import os
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("email-agent")


@mcp.tool()
def send_email(to_email: str, subject: str, body: str) -> str:
    """
    Send an email using SMTP credentials configured via environment variables.

    Args:
        to_email: recipient email address
        subject: email subject line
        body: plain-text (or simple HTML) email body

    Returns:
        JSON string indicating whether the email was sent successfully.
    """
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_user or not smtp_password:
        return json.dumps({
            "status": "error",
            "message": "SMTP_USER / SMTP_PASSWORD not set. Configure your .env file.",
        })

    msg = MIMEMultipart("alternative")
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "html" if "<html" in body.lower() else "plain"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, [to_email], msg.as_string())
        return json.dumps({"status": "sent", "to": to_email, "subject": subject})
    except Exception as e:
        return json.dumps({"status": "error", "message": str(e)})


if __name__ == "__main__":
    mcp.run(transport="stdio")
