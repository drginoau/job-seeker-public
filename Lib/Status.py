"""Single status enum used by the tracker, pending list, logs, and all skills."""

from __future__ import annotations

from enum import Enum


class Status(str, Enum):
    FOUND = "Found"
    DISCUSS = "Discuss"
    PICKED = "Picked"
    DRAFTING = "Drafting"
    DRAFTS_READY = "Drafts Ready"
    APPROVED = "Approved"
    FILLING = "Filling"
    READY_TO_SUBMIT = "Ready to Submit"
    DRAFT_SAVED = "Draft Saved"
    APPLIED = "Applied"
    OUTREACH_DRAFTED = "Outreach Drafted"
    CONTACTED = "Contacted"
    REPLIED = "Replied"
    REJECTED = "Rejected"
    SKIPPED = "Skipped"

    @classmethod
    def parse(cls, value: str | Status) -> Status:
        if isinstance(value, cls):
            return value
        text = str(value).strip()
        for item in cls:
            if item.value.lower() == text.lower() or item.name.lower() == text.lower():
                return item
        raise ValueError(f"Unknown status: {value!r}. Use one of: {', '.join(STATUSES)}")


STATUSES = tuple(item.value for item in Status)

# Mid-flow statuses: yellow fill in the Status column.
IN_PROGRESS = frozenset(
    {
        Status.FOUND,
        Status.DISCUSS,
        Status.PICKED,
        Status.DRAFTING,
        Status.DRAFTS_READY,
        Status.APPROVED,
        Status.FILLING,
        Status.READY_TO_SUBMIT,
        Status.DRAFT_SAVED,
        Status.OUTREACH_DRAFTED,
    }
)

# Completed-success statuses: green fill, same as Yes.
SUCCESS = frozenset({Status.APPLIED, Status.CONTACTED, Status.REPLIED})

# Closed-no statuses: pink fill, same as No.
CLOSED_NO = frozenset({Status.REJECTED, Status.SKIPPED})

# Tracker Applied = Yes once the user has submitted (or later outreach stages).
APPLIED_OR_LATER = frozenset(
    {
        Status.APPLIED,
        Status.OUTREACH_DRAFTED,
        Status.CONTACTED,
        Status.REPLIED,
    }
)

# Allowed forward moves. Backward or sideways moves are not blocked in code
# (the user may correct a mistake) but the assistant should follow this path.
TRANSITIONS: dict[Status, frozenset[Status]] = {
    Status.FOUND: frozenset({Status.DISCUSS, Status.PICKED, Status.REJECTED, Status.SKIPPED}),
    Status.DISCUSS: frozenset({Status.PICKED, Status.REJECTED, Status.SKIPPED, Status.FOUND}),
    Status.PICKED: frozenset({Status.DRAFTING, Status.REJECTED, Status.SKIPPED}),
    Status.DRAFTING: frozenset({Status.DRAFTS_READY, Status.PICKED}),
    Status.DRAFTS_READY: frozenset({Status.APPROVED, Status.DRAFTING}),
    Status.APPROVED: frozenset({Status.FILLING, Status.DRAFTING}),
    Status.FILLING: frozenset({Status.READY_TO_SUBMIT, Status.DRAFT_SAVED}),
    Status.READY_TO_SUBMIT: frozenset({Status.APPLIED, Status.FILLING}),
    Status.DRAFT_SAVED: frozenset({Status.APPLIED, Status.FILLING}),
    Status.APPLIED: frozenset({Status.OUTREACH_DRAFTED, Status.SKIPPED}),
    Status.OUTREACH_DRAFTED: frozenset({Status.CONTACTED, Status.SKIPPED}),
    Status.CONTACTED: frozenset({Status.REPLIED, Status.CONTACTED}),
    Status.REPLIED: frozenset({Status.REPLIED}),
    Status.REJECTED: frozenset({Status.FOUND, Status.DISCUSS, Status.PICKED}),
    Status.SKIPPED: frozenset({Status.FOUND, Status.DISCUSS, Status.PICKED}),
}


def is_applied_or_later(status: Status) -> bool:
    return status in APPLIED_OR_LATER


def is_rejected(status: Status) -> bool:
    return status in CLOSED_NO
