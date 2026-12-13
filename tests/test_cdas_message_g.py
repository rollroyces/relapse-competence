"""Tests for the verified state of CDAS message G.

Message G was filled into the live CDAS contact form on 2026-11-15 and
every field was read back out of the page rather than assumed. The text that
was on the form is not reproduced in this repository: it is held in a local
copy outside the tracked files, and the repository records it by its length
and its SHA-256 digest. These tests pin what the record states and compare
it with the local copy when that copy is present, so that the record cannot
drift into describing a message other than the one that was on the form.
They also refuse to let the record drift into claiming a submission that
has not happened.

When the message is actually sent, the state literal in the document
changes from "The submission has not been made." to "The submission was
made on <date>", the length and the digest stay the same, and the check
below moves with it. That is the only change this file expects.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

INQUIRY = Path("docs/plco-cdas-submission-package/07-scoping-inquiry.md")

BEGIN = "<!-- BEGIN MESSAGE G -->"
END = "<!-- END MESSAGE G -->"

#: Where the text of the messages is held, outside the tracked files.
LOCAL_COPY = Path("data/_local_only/messages/07-scoping-inquiry-messages.md")

#: The length and the digest of the message as it stood in the live form on
#: 2026-11-15.
VERIFIED_LENGTH = 2233
VERIFIED_DIGEST = (
    "d67fc9d3705910bea224ef4d50da71746473e3a75531328edb41526132ec25a1"
)


@pytest.fixture(scope="module")
def inquiry() -> str:
    if not INQUIRY.exists():
        pytest.skip("the scoping inquiry has not been written")
    return INQUIRY.read_text()


@pytest.fixture(scope="module")
def note(inquiry: str) -> str:
    """What the repository says about the message, between its markers."""
    return inquiry.split(BEGIN)[1].split(END)[0].strip()


@pytest.fixture(scope="module")
def section(inquiry: str) -> str:
    """Section 11, flattened, so that a line break cannot hide a phrase."""
    rest = inquiry.split("## 11. Message G", 1)[1]
    end = rest.find("\n## ")
    return " ".join((rest if end == -1 else rest[:end]).split())


def test_the_record_states_the_digest_of_the_message(section: str, note: str) -> None:
    """The record states one digest, and it is the one the note states."""
    digests = re.findall(r"\b[0-9a-f]{64}\b", section)
    assert len(digests) == 1, digests
    assert digests[0] == VERIFIED_DIGEST
    assert digests[0] in note


def test_the_note_says_the_text_is_not_in_this_repository(note: str) -> None:
    assert "not reproduced in this repository" in note
    assert "local copy outside the repository's tracked files" in note


def test_the_record_states_the_length_of_the_message(section: str, note: str) -> None:
    """The length the record states is the length the note states."""
    stated = re.search(r"Length ([\d,]+) characters", note)
    assert stated is not None, note
    assert stated.group(1).replace(",", "") == str(VERIFIED_LENGTH)
    recorded = re.search(r"\*\*Characters:\*\*\s*([\d,]+)", section)
    assert recorded is not None, section
    assert recorded.group(1).replace(",", "") == str(VERIFIED_LENGTH)


def test_the_record_states_the_submission_state_exactly_once(section: str) -> None:
    pending = "The submission has not been made."
    sent = "The submission was made on "
    assert sum(1 for m in (pending, sent) if m in section) == 1
    assert pending in section
    assert "Nothing has been submitted" in section


def test_the_verified_fields_are_recorded(section: str) -> None:
    """The fields, as they were read back off the live page."""
    for phrase in (
        "[REQUESTER EMAIL]",
        "Subject `PLCO`",
        "Topic `Data Access/Availability`",
        "`id_name`",
        "`id_phone`",
        "2026-11-15",
    ):
        assert phrase in section, phrase


def test_the_local_copy_is_the_message_that_was_verified() -> None:
    """The text itself, compared with what the record states.

    Skipped when the local copy is absent, which is the case in CI: the copy
    is gitignored, so the public tree can be tested without it.
    """
    if not LOCAL_COPY.exists():
        pytest.skip("the local copy of the messages is not present")
    raw = LOCAL_COPY.read_text(encoding="utf-8")
    assert raw.count(BEGIN) == 1 and raw.count(END) == 1
    message = raw.split(BEGIN)[1].split(END)[0].strip()
    assert len(message) == VERIFIED_LENGTH
    assert hashlib.sha256(message.encode("utf-8")).hexdigest() == VERIFIED_DIGEST
    # The questions the message puts to CDAS.
    assert message.startswith("Dear CDAS team,")
    for phrase in (
        "approved-users list",
        "current appointment",
        "former student of the institution",
        "601.42",
        "Covered Visitors",
        "sponsored affiliation",
        "creates no HR appointment",
        "Would a researcher holding a sponsored affiliation",
    ):
        assert phrase in message, phrase
    # It asks questions; it does not report answers, or a submission.
    for forbidden in (
        "you have confirmed",
        "you have already accepted",
        "I have submitted",
        "I submitted",
        "the form has been submitted",
    ):
        assert forbidden not in message, forbidden
    # The sign-off is a name and an e-mail address. The repository records
    # the address as a placeholder; the text carries the real one.
    lines = [line for line in message.splitlines() if line.strip()]
    assert lines[-2].strip() == "Royce Lam"
    assert "@" in lines[-1] and "REQUESTER EMAIL" not in lines[-1]
