"""Tests for CDAS message H.

Message H asks the half of the question that message G does not: not what
a sponsored affiliation is worth on the approved-users list, but whether an
organisation the requester registered himself counts as an institution at
all. The answer decides whether the one route that needs nobody's permission
is open, so the message has to name the arrangement, rest on a record CDAS
publishes, and claim nothing that has not happened.

The text of the message is not reproduced in this repository: it is held in
a local copy outside the tracked files, and the repository records it by its
length and its SHA-256 digest. The tests pin what the record states and
compare it with the local copy when that copy is present.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest

INQUIRY = Path("docs/plco-cdas-submission-package/07-scoping-inquiry.md")

BEGIN = "<!-- BEGIN MESSAGE H -->"
END = "<!-- END MESSAGE H -->"

#: Where the text of the messages is held, outside the tracked files.
LOCAL_COPY = Path("data/_local_only/messages/07-scoping-inquiry-messages.md")

#: The length and the digest of the draft as it stands.
VERIFIED_LENGTH = 3625
VERIFIED_DIGEST = (
    "b5a4e226d6ad27790f6dfa153aa2e15b5c6eb8b9d1ab82ddcf74888956509ee0"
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
    """Section 12, flattened, so that a line break cannot hide a phrase."""
    tail = inquiry.split("## 12. Message H", 1)[1]
    return " ".join(re.split(r"\n## ", tail, maxsplit=1)[0].split())


def _stated_length(note: str) -> int:
    recorded = re.search(r"Length ([\d,]+) characters", note)
    assert recorded is not None, note
    return int(recorded.group(1).replace(",", ""))


def test_the_note_says_the_text_is_not_in_this_repository(note: str) -> None:
    assert "not reproduced in this repository" in note
    assert "local copy outside the repository's tracked files" in note
    assert 0 < _stated_length(note) <= 10_000


def test_the_record_states_the_message_length_and_it_is_the_length(
    section: str, note: str
) -> None:
    stated = re.search(r"\*\*Characters:\*\*\s*([\d,]+)", section)
    assert stated is not None
    assert stated.group(1).replace(",", "") == str(VERIFIED_LENGTH)
    assert _stated_length(note) == VERIFIED_LENGTH
    digests = re.findall(r"\b[0-9a-f]{64}\b", section)
    assert digests == [VERIFIED_DIGEST], digests


def test_the_local_copy_is_the_message_the_record_describes() -> None:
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
    assert "**" not in message
    assert "[TO FILL:" not in message
    # A question that names the arrangement can be answered yes or no.
    for phrase in (
        "NLST-43",
        "Deborah Goldwasser",
        "Statistical Consultant",
        "a personal address at gmail.com",
        "must complete all the required registrations as though "
        "they are an organization",
        "approved-users list",
        "a permanent employee of your institution",
    ):
        assert phrase in message, phrase
    for number in ("1. ", "2. ", "3. "):
        assert f"\n{number}" in message, number
    for forbidden in (
        "you have confirmed",
        "you have already accepted",
        "I have registered",
        "I have submitted",
    ):
        assert forbidden not in message, forbidden
    # And it does not ask CDAS to change what it has already said.
    assert "I am not asking you to change any of them" in message
    # The record needs the precedent's address; the message does not
    # republish it.
    assert "deborah.l.goldwasser@gmail.com" not in message


def test_the_record_carries_the_precedent_address(section: str, note: str) -> None:
    """The record needs it; the message does not need to republish it."""
    assert "deborah.l.goldwasser@gmail.com" in section
    assert "deborah.l.goldwasser@gmail.com" not in note


def test_the_message_is_drafted_and_not_sent(section: str) -> None:
    assert "Status: drafted, not sent" in section
    assert "drafted, not sent" in section


def test_the_sending_record_says_the_three_drafts_are_not_sent(
    inquiry: str,
) -> None:
    flat = " ".join(inquiry.split())
    assert (
        "Three more messages are drafted, and none of them has been sent"
        in flat
    )
    for message_name in ("Message F", "message G", "message H"):
        assert message_name in flat, message_name
