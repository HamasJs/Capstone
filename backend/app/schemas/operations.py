from enum import StrEnum
from typing import Literal

from pydantic import BaseModel


class ActionStatus(StrEnum):
    PENDING = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTED = "executed"


class ReminderDraft(BaseModel):
    customer_id: int | None = None
    customer_name: str = "Recipient"
    recipient: str
    channel: str = "email"
    invoice_number: str | None = None
    amount: float | None = None
    due_date: str | None = None
    subject: str
    body: str


class ApprovalRequest(BaseModel):
    action_id: str
    action_type: str = "send_invoice_reminders"
    status: ActionStatus = ActionStatus.PENDING
    summary: str
    drafts: list[ReminderDraft]


class ActionDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    drafts: list[ReminderDraft] | None = None


class ActionDecisionResponse(BaseModel):
    action_id: str
    status: ActionStatus
    message: str
    queued_messages: int = 0


class OutboxItem(BaseModel):
    id: int
    action_id: str
    recipient: str
    subject: str
    status: str
