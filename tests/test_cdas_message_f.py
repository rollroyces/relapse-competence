"""Tests for message F, the draft to CDAS about the PAR route's mechanics.

Message F is not a reply and it is not sent. It is a draft that asks four
questions the published instructions do not answer, two of which decide
whether the PAR route is available on the programme's own timeline. It has to
stay honest about being unsent, and the length it claims has to be the
length of the text it claims to describe.

The text of the draft is not reproduced in this repository: it is held in a
local copy outside the tracked files, and the repository records it by its
length and its SHA-256 digest. The tests pin what the record states and
compare it with the local copy when that copy is present.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

INQUIRY = Path("docs/plco-cdas-submission-package/07-scoping-inquiry.md")
ARTEFACT = Path("results/application_tracker/application_tracker.json")

#: Where the text of the messages is held, outside the tracked files.
LOCAL_COPY = Path("data/_local_only/messages/07-scoping-inquiry-messages.md")


def _note(inquiry: str, tag: str) -> str:
    """What the repository says about a message, between its markers."""
    begin = f"<!-- BEGIN MESSAGE {tag} -->"
    end = f"<!-- END MESSAGE {tag} -->"
    assert begin in inquiry and end in inquiry
    return inquiry.split(begin)[1].split(end)[0].strip()


def _stated_length(note: str) -> int:
    recorded = re.search(r"Length ([\d,]+) characters", note)
    assert recorded is not None, note
    return int(recorded.group(1).replace(",", ""))


@pytest.fixture(scope="module")
def inquiry() -> str:
    return INQUIRY.read_text()


@pytest.fixture(scope="module")
def note(inquiry: str) -> str:
    return _note(inquiry, "F")


@pytest.fixture(scope="module")
def g_note(inquiry: str) -> str:
    return _note(inquiry, "G")


def test_the_draft_is_delimited_and_its_note_is_within_the_limit(note: str) -> None:
    assert "not reproduced in this repository" in note
    assert "local copy outside the repository's tracked files" in note
    assert 0 < _stated_length(note) <= 10_000


def test_the_stated_length_is_the_length_the_note_records(
    inquiry: str, note: str
) -> None:
    stated = re.search(r"\*\*Characters:\*\*\s*([\d,]+)", inquiry)
    assert stated is not None
    assert stated.group(1).replace(",", "") == str(_stated_length(note))


def test_the_draft_commits_to_nothing(inquiry: str) -> None:
    assert "drafted, not sent" in inquiry


def test_the_tracker_records_the_draft_as_unsent() -> None:
    if not ARTEFACT.exists():
        pytest.skip("the application tracker artefact has not been generated")
    tracker = json.loads(ARTEFACT.read_text())
    steps = [
        row
        for row in tracker["steps"]
        if row["Application"] == "PLCO-PAR" and "message F" in row["Step"]
    ]
    assert len(steps) == 1
    assert "drafted, not sent" in steps[0]["Status"]
    assert not steps[0]["Status"].startswith("done")


def test_message_g_is_drafted_and_its_note_is_recorded(
    inquiry: str, g_note: str
) -> None:
    """Message G asks what "part of the institution" requires, and is unsent."""
    assert "Message G" in inquiry
    assert "drafted, not sent" in inquiry
    assert "not reproduced in this repository" in g_note
    assert 0 < _stated_length(g_note) <= 10_000


def test_the_state_of_message_g_is_bound_to_its_text(
    inquiry: str, g_note: str
) -> None:
    rest = inquiry.split("## 11. Message G", 1)[1]
    end = rest.find("\n## ")
    section = rest if end == -1 else rest[:end]
    stated = re.search(r"\*\*Characters:\*\*\s*([\d,]+)", section)
    assert stated is not None
    assert stated.group(1).replace(",", "") == str(_stated_length(g_note))


def test_the_tracker_records_the_g_step() -> None:
    if not ARTEFACT.exists():
        pytest.skip("the application tracker artefact has not been generated")
    tracker = json.loads(ARTEFACT.read_text())
    steps = [
        row
        for row in tracker["steps"]
        if row["Application"] == "PLCO-DATA" and "message G" in row["Step"]
    ]
    assert len(steps) == 1
    assert "drafted, not sent" in steps[0]["Status"]


def test_the_local_copies_are_the_drafts_the_record_describes(
    note: str, g_note: str
) -> None:
    """The drafts themselves, compared with what the record states.

    Skipped when the local copy is absent, which is the case in CI: the copy
    is gitignored, so the public tree can be tested without it.
    """
    if not LOCAL_COPY.exists():
        pytest.skip("the local copy of the messages is not present")
    raw = LOCAL_COPY.read_text(encoding="utf-8")
    draft = _note(raw, "F")
    assert len(draft) == _stated_length(note)
    assert "**" not in draft
    assert "[TO FILL:" not in draft
    assert "I am not filing either application yet" in draft
    for number in ("1.", "2.", "3.", "4."):
        assert f"\n{number} " in draft, number
    assert "Request Form for Specimen Verification" in draft
    assert "October 8, 2027" in draft
    assert "December 8, 2026" in draft
    message_g = _note(raw, "G")
    assert len(message_g) == _stated_length(g_note)
    assert "**" not in message_g
    assert "[TO FILL:" not in message_g
    assert "approved-users list" in message_g
    assert "current appointment" in message_g
