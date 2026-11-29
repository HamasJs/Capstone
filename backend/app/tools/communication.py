import base64
import hashlib
import json
from email.message import EmailMessage

import httpx
from langsmith import traceable

from app.core.config import Settings, get_settings
from app.db.models import AuditEvent, OutboxMessage, PendingAction
from app.db.session import session_scope
from app.schemas.operations import ReminderDraft


class CommunicationConfigurationError(RuntimeError):
    pass


class CommunicationProviderError(RuntimeError):
    pass


def payload_digest(drafts: list[ReminderDraft]) -> str:
    serialized = json.dumps(
        [draft.model_dump(mode="json") for draft in drafts], sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(serialized.encode()).hexdigest()


def deliver_message(draft: ReminderDraft, settings: Settings) -> str:
    if settings.communication_mode == "mock":
        return "queued"
    if settings.communication_mode != "live":
        raise CommunicationConfigurationError("COMMUNICATION_MODE must be mock or live")
    channel = draft.channel.lower()
    if channel == "email":
        return send_gmail(draft, settings)
    if channel == "slack":
        return send_slack(draft, settings)
    if channel == "whatsapp":
        return send_whatsapp(draft, settings)
    raise CommunicationConfigurationError(f"Unsupported communication channel: {draft.channel}")


def send_gmail(draft: ReminderDraft, settings: Settings) -> str:
    if not settings.gmail_access_token:
        raise CommunicationConfigurationError("GMAIL_ACCESS_TOKEN is required for live email")
    message = EmailMessage()
    message["To"] = draft.recipient
    message["Subject"] = draft.subject
    message.set_content(draft.body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode().rstrip("=")
    response = httpx.post(
        f"https://gmail.googleapis.com/gmail/v1/users/{settings.gmail_sender}/messages/send",
        headers={"Authorization": f"Bearer {settings.gmail_access_token}"},
        json={"raw": raw},
        timeout=15,
    )
    if response.is_error:
        raise CommunicationProviderError(f"Gmail delivery failed with HTTP {response.status_code}")
    return "sent"


def send_slack(draft: ReminderDraft, settings: Settings) -> str:
    if not settings.slack_bot_token:
        raise CommunicationConfigurationError("SLACK_BOT_TOKEN is required for live Slack")
    response = httpx.post(
        "https://slack.com/api/chat.postMessage",
        headers={"Authorization": f"Bearer {settings.slack_bot_token}"},
        json={"channel": draft.recipient, "text": f"*{draft.subject}*\n{draft.body}"},
        timeout=15,
    )
    payload = (
        response.json()
        if response.headers.get("content-type", "").startswith("application/json")
        else {}
    )
    if response.is_error or not payload.get("ok"):
        raise CommunicationProviderError("Slack delivery failed")
    return "sent"


def send_whatsapp(draft: ReminderDraft, settings: Settings) -> str:
    if not settings.whatsapp_access_token or not settings.whatsapp_phone_number_id:
        raise CommunicationConfigurationError(
            "WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID are required"
        )
    response = httpx.post(
        f"https://graph.facebook.com/v23.0/{settings.whatsapp_phone_number_id}/messages",
        headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
        json={
            "messaging_product": "whatsapp",
            "to": draft.recipient,
            "type": "text",
            "text": {"body": f"{draft.subject}\n\n{draft.body}"},
        },
        timeout=15,
    )
    if response.is_error:
        raise CommunicationProviderError(
            f"WhatsApp delivery failed with HTTP {response.status_code}"
        )
    return "sent"


@traceable(name="tool.communication.execute_approved", run_type="tool")
def queue_messages(action_id: str, drafts: list[ReminderDraft]) -> int:
    """Execute an approved, immutable payload using mock or configured live providers."""
    settings = get_settings()
    with session_scope() as session:
        action = session.get(PendingAction, action_id)
        if action is None:
            raise ValueError("Pending action does not exist")
        if action.status != "pending_approval":
            raise ValueError(f"Action has already been {action.status}")
        digest = payload_digest(drafts)
        outbox = []
        for draft in drafts:
            delivery_status = deliver_message(draft, settings)
            outbox.append(
                OutboxMessage(
                    action_id=action_id,
                    recipient=draft.recipient,
                    channel=draft.channel,
                    subject=draft.subject,
                    body=draft.body,
                    status=delivery_status,
                )
            )
        session.add_all(outbox)
        action.status = "executed"
        action.payload = {
            "drafts": [draft.model_dump(mode="json") for draft in drafts],
            "sha256": digest,
            "communication_mode": settings.communication_mode,
        }
        session.add(
            AuditEvent(
                action_id=action_id,
                event_type="action_executed",
                detail={
                    "delivered_messages": len(drafts),
                    "payload_sha256": digest,
                    "communication_mode": settings.communication_mode,
                },
            )
        )
    return len(drafts)


def queue_mock_messages(action_id: str, drafts: list[ReminderDraft]) -> int:
    """Backwards-compatible alias; behavior follows COMMUNICATION_MODE."""
    return queue_messages(action_id, drafts)


def reject_action(action_id: str) -> None:
    with session_scope() as session:
        action = session.get(PendingAction, action_id)
        if action is None:
            raise ValueError("Pending action does not exist")
        if action.status != "pending_approval":
            raise ValueError(f"Action has already been {action.status}")
        action.status = "rejected"
        session.add(AuditEvent(action_id=action_id, event_type="action_rejected", detail={}))
