"""Tests for the dbGaP scoping inquiry.

The germline half of the attribution set needs an institution that can
verify employment, and dbGaP's own rules are what decide that: the
investigator has to be a permanent employee of their own institution, and
the request needs an Institutional Signing Official and an IT Director who
may not be the PI. An organisation of one appears to have nobody who can
fill those two roles. That is an inference from the rules, and these tests
make sure the repository keeps calling it an inference, and that the letter
asks the question instead of asserting the answer.

The text of the message is not reproduced in this repository: it is held in
a local copy outside the tracked files, and the repository records it by its
length and its SHA-256 digest. The tests pin what the record states and
compare it with the local copy when that copy is present.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

DOC = Path("docs/DBGAP-SCOPING-INQUIRY.md")
ROUTES = Path("docs/HOSTING-ROUTES.md")
README = Path("README.md")
ARTEFACT = Path("results/application_tracker/application_tracker.json")

BEGIN = "<!-- BEGIN DBGAP MESSAGE -->"
END = "<!-- END DBGAP MESSAGE -->"

#: Where the text of the message is held, outside the tracked files.
LOCAL_COPY = Path("data/_local_only/messages/DBGAP-SCOPING-INQUIRY-message.md")

#: The length and the digest of the message as it stood on the live form.
VERIFIED_LENGTH = 3392
VERIFIED_DIGEST = (
    "a700bd3132af7d53cef49b2328b7be829707edad1891edcef555a0b621417cb7"
)


@pytest.fixture(scope="module")
def doc() -> str:
    if not DOC.exists():
        pytest.skip("the dbGaP scoping inquiry has not been written")
    return DOC.read_text()


@pytest.fixture(scope="module")
def note(doc: str) -> str:
    """What the repository says about the message, between its markers."""
    return doc.split(BEGIN)[1].split(END)[0].strip()


@pytest.fixture(scope="module")
def flat(doc: str) -> str:
    return " ".join(doc.split())


def test_the_document_is_a_draft_and_says_so(doc: str) -> None:
    assert "draft, not sent" in doc
    assert "No request has been started" in doc
    assert "not part of the PLCO submission package" in doc


def test_the_note_says_the_text_is_not_in_this_repository(note: str) -> None:
    assert "not reproduced in this repository" in note
    assert "local copy outside the repository's tracked files" in note


def test_the_record_states_the_message_length_and_it_is_the_length(
    flat: str, note: str
) -> None:
    stated = re.search(r"Plain text, ([\d,]+) characters", flat)
    assert stated is not None
    recorded = re.search(r"Length ([\d,]+) characters", note)
    assert recorded is not None, note
    assert stated.group(1).replace(",", "") == str(VERIFIED_LENGTH)
    assert recorded.group(1).replace(",", "") == str(VERIFIED_LENGTH)


def test_the_local_copy_is_the_message_that_was_on_the_form() -> None:
    """The text itself, compared with what the record states.

    Skipped when the local copy is absent, which is the case in CI: the copy
    is gitignored, so the public tree can be tested without it.
    """
    if not LOCAL_COPY.exists():
        pytest.skip("the local copy of the message is not present")
    raw = LOCAL_COPY.read_text(encoding="utf-8")
    assert raw.count(BEGIN) == 1 and raw.count(END) == 1
    message = raw.split(BEGIN)[1].split(END)[0].strip()
    assert len(message) == VERIFIED_LENGTH
    assert hashlib.sha256(message.encode("utf-8")).hexdigest() == VERIFIED_DIGEST
    # Plain text, and nothing left unfilled.
    assert "**" not in message
    assert "](" not in message
    assert "[TO FILL:" not in message
    assert message.startswith("Dear dbGaP staff,")
    assert len(message) <= 10_000
    # A question about a rule is only answerable if the rule is quoted.
    for phrase in (
        "Extramural Investigators must be permanent employees of their "
        "institution",
        "PI has identified him/herself as the signing official or the IT "
        "director for the project",
        "the signing official's and IT director's emails must be from their "
        "organization",
        "institutional authority to legally bind the institution",
        "verification by the institution that the investigators are full time "
        "employees",
    ):
        assert phrase in message, phrase
    for number in ("1. ", "2. ", "3. "):
        assert f"\n{number}" in message, number
    assert "phs001286.v5.p2" in message
    # It asks, and it says that a no is an answer.
    assert (
        "that is a complete answer and it settles the question for me"
        in message
    )
    assert "I am not asking for an exception to any rule" in message
    assert "I am not filing a request" in message
    for forbidden in (
        "you have confirmed",
        "I have registered",
        "I have submitted",
        "you have approved",
    ):
        assert forbidden not in message, forbidden
    # The sign-off is a name and an e-mail address. The repository records
    # the address as a placeholder; the text carries the real one.
    lines = [line for line in message.splitlines() if line.strip()]
    assert lines[-2].strip() == "Royce Lam"
    assert "@" in lines[-1] and "REQUESTER EMAIL" not in lines[-1]


def test_the_route_is_recorded(flat: str) -> None:
    for phrase in (
        "https://dbgap.ncbi.nlm.nih.gov/classic/aa/wga.cgi?page=email",
        "dbgap-help@ncbi.nlm.nih.gov",
        "carries no bot check and no token",
        "fall 2026",
    ):
        assert phrase in flat, phrase


def test_the_fact_table_records_the_dbgap_rules() -> None:
    if not ARTEFACT.exists():
        pytest.skip("the application tracker artefact has not been generated")
    tracker = json.loads(ARTEFACT.read_text())
    facts = {row["Fact"]: row["Value"] for row in tracker["external_facts"]}
    rule = facts["dbGaP's own eligibility rule for an Authorized Access request"]
    assert "permanent employees of their institution" in rule
    personnel = facts["dbGaP's personnel errors on a data access request"]
    assert "signing official or the IT director" in personnel
    assert "must be from their organization" in personnel


def test_the_hosting_routes_keep_the_inference_an_inference() -> None:
    routes = " ".join(ROUTES.read_text().split())
    assert (
        "That is an inference from the rules and not a ruling" in routes
    )
    assert "DBGAP-SCOPING-INQUIRY.md" in routes


def test_the_readme_indexes_the_document() -> None:
    assert "[`docs/DBGAP-SCOPING-INQUIRY.md`](docs/DBGAP-SCOPING-INQUIRY.md)" in (
        README.read_text()
    )


def test_the_record_states_the_digest_of_the_message_on_the_form(
    flat: str, note: str
) -> None:
    """The text that was on the live form is pinned by its digest."""
    digests = re.findall(r"\b[0-9a-f]{64}\b", flat)
    assert len(digests) == 1, digests
    assert digests[0] == VERIFIED_DIGEST
    assert digests[0] in note


def test_the_record_states_that_nothing_has_been_sent(flat: str) -> None:
    pending = "The submission has not been made."
    sent = "The submission was made on "
    assert sum(1 for m in (pending, sent) if m in flat) == 1
    assert pending in flat
    assert "Nothing has been sent." in flat
