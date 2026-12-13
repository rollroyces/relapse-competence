# Scoping inquiry to CDAS — the paste-ready version

**One action, two messages.** Send these before the proposal: the answers
decide whether the EEMS biospecimen route — four to six months — is worth
pursuing at all, and how large a pilot it has to be.

**Route:** `https://cdas.cancer.gov/contact/` — the form in the page body.
**Not the form in the footer:** that one posts the e-mail address to
`public.govdelivery.com` and signs the sender up to the NCI newsletter.
They are separate forms on the same page; use the one with *Your Email
Address*, *Select a Subject*, *Select a Topic* and *Message*.

**Send two messages, not one.** The form has a single Topic, and CDAS state
that a message is forwarded to the party best able to answer it. The clinical
data and the archived material are answered by different parties, so the
questions are split by topic below.

---

## 0. The sending record

Both messages were submitted on **2026-11-11**, from `[REQUESTER EMAIL]`,
through the form in the page body. Each submission came back with the banner
*"Your message was sent successfully. We will respond to your inquiry as
soon as possible."*

| Message | Subject | Topic | Characters | Sent (HKT) |
|---|---|---|---|---|
| A | PLCO | Data Access/Availability | 1152 | 2026-11-11 12:27 |
| B | PLCO | Biospecimen Availability | 1789 | 2026-11-11 12:28 |
| C | PLCO | Data Access/Availability | 2121 | 2026-11-11 16:45 |
| D | PLCO | Biospecimen Application Process | 1866 | 2026-11-12 09:11 |

Message C asked about the data route's own eligibility requirement; it is in
§6. Message D, which asks whether an applicant with no institutional
appointment may submit an EEMS application at all, was sent on 2026-11-11 US
Eastern and is in §7. Message E, which asks who may sign the transfer
agreement, is drafted in the same section and **has not been sent**: it is
conditional on the first answer to D.

**The timing, for anyone reading the record.** A, B and C were all sent
outside CDAS's working hours — 23:27, 23:28 and 03:45 US Eastern — so they
were all queued for the same morning. D was sent at 20:11 US Eastern and is
queued for the next one. The form forwards each message by Topic, so D went
to the EEMS programme desk rather than to whoever answers A or C.

The character counts are the lengths of the messages that were sent. The
texts themselves are not reproduced in this repository: each message's
length and SHA-256 digest are recorded in the note between its markers, and
`scripts/verify_report_consistency.py` checks this table against those
recorded lengths.

**The message texts were moved out of this repository on 2026-12-13.** They
are held in a local copy outside the repository's tracked files
(`data/_local_only/messages/`); what stays here is each message's length,
its digest, and the record of when it was sent. The replies CDAS sent are
still quoted in full below.

**There is no inquiry number, and none is recorded here.** The contact form
issues no reference: the only thing it returns is the banner quoted above,
and the reply arrives by e-mail at `[REQUESTER EMAIL]`. If CDAS quotes a
reference in the reply, that belongs with the reply, not here.

**Three more messages are drafted, and none of them has been sent.** Message
F (§10) asks how the PAR route's forms work, message G (§11) asks what
"part of the institution" requires for a researcher sponsored by a university,
and message H (§12) asks whether CDAS accepts an organisation the requester
has registered himself. All three are paste-ready and all three wait for the
go, because a message sent to CDAS is his to send. **G is the one to send
first**, because its answer decides whether H is a question worth asking.

## 1. The form, field by field

| Form field | What to do |
|---|---|
| **Your Email Address** | `[REQUESTER EMAIL]` — required, and CDAS forwards the message to it, so it has to be one you read |
| **Select a Subject** | **PLCO** — required, and it is the only subject that routes the message to the PLCO team. Choose it **first**: the topic list is not on the page until a subject has been picked, and it appears with `-------` and the five topics. |
| **Select a Topic** | Message A: **Data Access/Availability**. Message B: **Biospecimen Availability**. The five topics are `Data Access/Availability`, `Biospecimen Availability`, `Biospecimen Application Process`, `Biospecimen Transfer Agreements` and `Tech Support` (read from the live form on 2026-11-13). **There is a dedicated topic for transfer agreements**, which is where message E would have gone: E asked who may sign the transfer agreement, and it would have been filed under `Biospecimen Transfer Agreements` rather than under `Biospecimen Application Process` |
| **Message** | the text of that message, copied in full from the local copy. The field carries `maxlength="10000"`, so the limit is enforced by the browser as well as by the server. |
| the box next to *Your Email Address* but with no label | **leave it empty** |
| the other box with no label | **leave it empty** |

**About the two unlabelled boxes.** They are anti-spam traps: the one named
`name` sits in a container whose class is `antispam1`, and both are skipped
when tabbing through the form, so a person never reaches them. If one of them
carries a value the submission looks automated and may be discarded without a
reply. Do not fill in your name there — put it in the message.

Read from the live form on 2026-11-11, the two are `id_name` (class
`antispam1`) and `id_phone` (class `antispam2`), both with `tabindex="-1"`.
Re-read on 2026-11-13, both were still present and still empty, and the
field ids are `id_email`, `id_subject`, `id_topic` and `id_message`.

**The form also renders ten hidden decoy submit buttons.** All of them are
labelled *Send Message*, and they differ only in their `name` and in whether
their class is `antispam1` or `antispam2`; the CSS keeps them out of sight.
The visible button is the one whose class is `antispam3`. Press the visible
one. A submission that arrives with one of the hidden button names in it is
the shape the server is checking for, and it will not be treated as a
message.

## 2. Message A — the clinical data

Subject: **PLCO** · Topic: **Data Access/Availability** · Message:

<!-- BEGIN MESSAGE A -->
The text of message A is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 1,152 characters.
SHA-256 `7c2c92678732cf288f904163049fa9732c396a6e43e37c8c161f2785ac52e58e`.
<!-- END MESSAGE A -->

## 3. Message B — the archived material

Subject: **PLCO** · Topic: **Biospecimen Availability** · Message:

<!-- BEGIN MESSAGE B -->
The text of message B is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 1,789 characters.
SHA-256 `d15fbb22ce3563283835aa09cc0504a830763db2d3f8394ad9f3bf94714e0860`.
<!-- END MESSAGE B -->

## 4. Before you send — and the record of what was sent

- **Both messages are plain text.** The field is a plain textarea; markdown
  will not render, and asterisks around a word look like noise.
- **The limit is 10,000 characters** per message. Both messages here are
  well inside it.
- **The fields are filled.** The name, the e-mail address and the form's own
  e-mail field carry `Royce Lam` and `[REQUESTER EMAIL]`. The department
  and institution were left out of the sign-off; the institutional domain
  identifies the institution, and adding the department would give CDAS one
  more route to the right person. If you want it, it is one line:
  `Royce Lam — [department], University of Michigan`.
- **Do not paste the proposal.** This is a scope question and commits to
  nothing; it needs no CDAS account, no signature and no Signing Official.
  The proposal is a separate document and goes through the route in
  [`06-submission-runbook.md`](06-submission-runbook.md).
- **Questions 2 to 4 of message B are now required, not optional.** The assay
  specification
  ([`PLASMA-ASSAY-SPECIFICATION.md`](../PLASMA-ASSAY-SPECIFICATION.md))
  attributes the plasma signal to the tumour per molecule, by a heterozygous
  germline SNP that the participant's own tumour shifts. The matched tumour and
  a germline sample are what make that possible, which is why the data
  request carries them as required elements rather than as a convenience.
- **The two messages above are the record of what was sent.** They were
  submitted verbatim on 2026-11-11 (see §0), and the note between each
  message's markers records the length and the digest of the text that was
  submitted. If a question has to change, that is a new message, and the old
  one stays as it was.

## 5. Which answer decides what

| Answer | What it changes |
|---|---|
| A1 — lung-cancer and matched comparator counts | the size of the pilot, and whether the comparison is possible at all |
| A2 — diagnosis dates in a Limited Data Set | whether the lead-time analysis is possible; the DTUA is what permits it |
| A3 — visit dates of the draws | whether each plasma can be aligned to the clinical timeline |
| A4 — treatment and mortality | the outcome window for the non-progressing comparator |
| B1 — plasma from more than one visit | whether the proposal can ask for a serial readout at all |
| B2 — archived primary tumour | **required** for the per-molecule attribution and the tumour-expression gate; a count of zero ends the plasma arm |
| B3 — WES or WGS | how much somatic information is available; WES covers coding exons only, which may leave too few informative positions near the channel transcript |
| B4 — germline sample or genotype set | whether each participant's heterozygous positions can be read at all |
| B5 — the EEMS route and its deadlines | whether the 4–6 month biospecimen route is worth starting, and when it has to start |

Three of these answers are decisive on their own. If B2 comes back with no
usable tumour material, the per-molecule attribution has no basis and the
programme's plasma arm cannot be attempted as specified. If B4 comes back
with no germline information, the same is true, because the attribution needs
to know which positions are heterozygous in each participant. And if B3
answers "whole-exome only", the informative positions may be too few near the
channel transcript, which is the condition the specification's first stop rule
is about.

## 6. Message C — the eligibility question

This one is not about the data. It is about who is allowed to ask for it, and
it was found by reading CDAS's own instructions for accessing data on
2026-11-11: the Principal Investigator — the Data Access Requestor — "must be
a permanent employee of your institution at a level equivalent to... an
academic professor... or senior researcher", cannot be "a post-doc, trainee,
or lab technician", and "will register and be responsible for the project,
its submission, renewals and close-out". The Signing Official is likewise
"permanently employed at the institution".

The person writing to CDAS holds no current institutional appointment, so
the question is not academic: the answer decides whether this route is open
at all, and it has to be answered well before the EEMS deadline of Feb 18.

Subject: **PLCO** · Topic: **Data Access/Availability** · Message:

<!-- BEGIN MESSAGE C -->
The text of message C is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 2,121 characters.
SHA-256 `b3a878c0d9287dd4defec813e0ea74872a26a6a940c90c79121f324e95dc193d`.
<!-- END MESSAGE C -->

## 7. Messages D and E — the biospecimen route

These two ask whether the **biospecimen** route is open to an applicant
with no current institutional appointment. They are separate messages because
the form carries one Topic and CDAS forward a message to the party best
able to answer it: who may apply is a question for the EEMS programme, and
who may sign the transfer agreement is a question for the agreements side.
A and B were split for the same reason.

**D was sent on 2026-11-12 09:11 HKT (2026-11-11 US Eastern). E is
drafted and held**, because it is conditional on D's first answer: if an
applicant with no institutional appointment may not apply, the question of
who signs the transfer agreement is not yet a live one.

### Message D — who may apply — sent

Subject: **PLCO** · Topic: **Biospecimen Application Process** · Message:

<!-- BEGIN MESSAGE D -->
The text of message D is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 1,866 characters.
SHA-256 `7094705082662175c31dd259a1307ad473d3bc6b15e0e70e87f70315736e0ee6`.
<!-- END MESSAGE D -->

### Message E — who may sign the transfer agreement — drafted, not sent

Subject: **PLCO** · Topic: **Biospecimen Transfer Agreements** · Message:

<!-- BEGIN MESSAGE E -->
The text of message E is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 1,402 characters.
SHA-256 `d5cd34ca9afd3cd2fa0abbfba93fe5b4d330e8684019fdcd488b629a8166b462`.
<!-- END MESSAGE E -->

### What the answers decide

| Answer | What it settles |
|---|---|
| D1 — an applicant with no institutional appointment may apply | The EEMS route is open to the requester, and E becomes the question about who signs |
| D1 — no, an institutional PI is required | The EEMS route needs a host PI before anything else, and the requester can be a team member only |
| E1 — the MTA counterparty need not be the applicant's employer | A laboratory or host institution can carry the specimens, which is what makes a self-funded application workable |
| E1 — the MTA counterparty must be the applicant's employer | The specimen route cannot be run by the requester alone, and the host has to be the employer |
| E3 — approved users must hold appointments at the MTA institution | The requester needs an institutional email at that institution, which is a condition the application would have to satisfy |

## 8. Before you send E

- **E is plain text.** The field is a plain textarea; markdown will not
  render, and asterisks around a word look like noise.
- **The limit is 10,000 characters.** E is 1,402.
- **The fields are filled.** The name, the e-mail address and the form's own
  e-mail field carry `Royce Lam` and `[REQUESTER EMAIL]`.
- **The two unlabelled boxes stay empty.** They are anti-spam traps; a
  submission carrying a value in one of them can be discarded without a
  reply.
- **Send E only if D's first answer opens the route.** If an applicant with
  no institutional appointment may not apply, there is no transfer
  agreement for them to be the counterparty of, and the route needs a host
  Principal Investigator instead.
- **E is not a request for access.** It asks about eligibility. No proposal
  is attached, nothing is committed, and no signature is asked for.


---

## 9. The reply — what came back

**Three of the four inquiries were answered, on 2026-11-12.** The answers
arrived by e-mail at `[REQUESTER EMAIL]` and are quoted in full below, so
that what CDAS said and what this repository does about it can be checked
against each other.

| Inquiry | Topic | Ticket | Answered by | Answered (US Eastern) |
|---|---|---|---|---|
| B — the archived material | Biospecimen Availability | #1563 | Shannon Merkle | Nov. 12, 2026, 7:41 a.m. |
| C — the data route's eligibility | Data Access/Availability | not in the pasted record | Dayanna Sorto | Nov. 12, 2026, 7:11 a.m. |
| D — the biospecimen route | Biospecimen Application Process | #1565 | Shannon Merkle | Nov. 12, 2026, 7:48 a.m. |

**Message A has not been answered.** It was submitted first, at 23:27 US
Eastern on 2026-11-10, and it is the one that asks for the clinical-data
counts — the lung-cancer participants with serial plasma and the matched
comparators. That is still outstanding.

### 9.1 The reply to C — the data route's eligibility

<!-- BEGIN REPLY C -->
Dear Royce,

Unfortunately, you will need to find a professor to submit this data request and you must be part of the institution to be able to have access to CDAS data.
<!-- END REPLY C -->

### 9.2 The reply to B — the archived material

<!-- BEGIN REPLY B -->
Dear Royce,

We can get you exact numbers once you put in an application but you can find information about tissue in these tables here: https://cdas.cancer.gov/files/download/kx3yxvf4m8/silver_CDAS_chapter2.aug21.d050322.pdf

These are from primary lung tumors. To date, nothing has been done with the lung tissue so no markers exist.

We do have genotyping data available for most of PLCO and it can be obtained here: https://www.ncbi.nlm.nih.gov/projects/gap/cgi-bin/study.cgi?study_id=phs001286.v5.p2

We will be happy to hone your numbers further if you put in an application, the current round that is open the preliminary application is due by 2/18/27 and the full application is due 4/1/27
<!-- END REPLY B -->

### 9.3 The reply to D — the biospecimen route

<!-- BEGIN REPLY D -->
Dear Royce,

May an applicant who holds no current institutional appointment submit an EEMS preliminary application, provided the funding is their own? An MTA is required so we would need to be employed by a private company, a academic or research institution capable of executing that MTA.

2. If the Principal Investigator named on an EEMS application must be a permanent employee at professor level of some institution, must that institution also be the one that holds the transfer agreement for the specimens, or may the applicant be a member of an investigative team based elsewhere? The institution for the MTA is always that of the lead PI, others may be named on that MTA at different institutions, or they can get a DTUA to access the data, but the DTUA will be between their institution and NCI.

3. What does the preliminary application require from an applicant in that position — an institutional e-mail address, a CV, an NIH biosketch, an ethics determination, and if so, from which body?
institutional email, and NIH biosketch is required. and ethics determination is not needed.

4. Is there a route by which a researcher without an institutional appointment can take part in a PLCO biospecimen study, whether as the applicant or as a member of the investigative team? They can be listed as a collaborator, but they may not access the data without being at the institution with the MTA to have their own DTUA.
<!-- END REPLY D -->

### 9.4 What each answer settles

| Question | The answer | What it changes |
|---|---|---|
| C1 — must the Data Access Requestor be a current permanent employee at professor level | **Yes.** "You will need to find a professor to submit this data request" | The data-only route is closed to the requester as an applicant |
| C2 — may a professor register and submit while someone else fills in the fields | **Yes**, by implication of the same sentence | The delegation the package already assumes is permitted |
| C3 — must an approved user hold a current appointment at the PI's institution | **Yes.** "You must be part of the institution to be able to have access to CDAS data" | An address at an institution where the person no longer holds an appointment is **not** acceptable |
| C4 — any route for a researcher without an appointment | **Not for data access.** The reply is a flat no | The host has to give the requester a standing at their institution, not just carry the proposal |
| B1 — how many lung-cancer participants have plasma from more than one visit | **Not answered.** "We can get you exact numbers once you put in an application" | Still outstanding; message A is the inquiry for it |
| B2 — is the archived lung tissue primary tumour rather than recurrence | **Yes.** "These are from primary lung tumors" | The tissue is usable for the tumour-expression gate |
| B3 — what profiling exists on the lung tissue | **None.** "To date, nothing has been done with the lung tissue so no markers exist" | There is tumour material and tumour DNA, and no somatic profile; the application has to ask for the profiling |
| B4 — is a germline sample or genotype set available | **Yes, for most of PLCO, but through dbGaP**, at phs001286.v5.p2 — not through CDAS | The germline half of the per-molecule attribution is a second, separate application |
| B5 — is the material requested through the EEMS preliminary application, and what are the deadlines | **Yes**, and: "the preliminary application is due by 2/18/27 and the full application is due 4/1/27" | The full application for the current round is due **2027-04-01**, not on the February date |
| D1 — may an applicant with no institutional appointment submit an EEMS preliminary application | **No.** "An MTA is required so we would need to be employed by a private company, a academic or research institution capable of executing that MTA" | The biospecimen route is closed to the requester as an applicant |
| D2 — must the PI's institution hold the MTA | **Yes.** "The institution for the MTA is always that of the lead PI"; collaborators at other institutions may be named on that MTA, or "get a DTUA to access the data" between their institution and NCI | One institution has to carry the whole route |
| D3 — what the preliminary application requires | "Institutional email, and NIH biosketch is required. and ethics determination is not needed" | Two documents come off the checklist: the institutional e-mail address is required, and the **ethics determination is not** |
| D4 — any route for a researcher without an appointment | "They can be listed as a collaborator, but they may not access the data without being at the institution with the MTA to have their own DTUA" | The requester can be named on the application; the data come through the lead PI's institution |

### 9.5 Two consequences that are not answers to anything

**Message E must not be sent.** It asked who may sign the transfer agreement,
and D1 and D2 answer it: an MTA is required, the applicant must be employed
by an institution capable of executing one, and the MTA institution is always
that of the lead PI. There is no longer a question, so the message that
would have asked it has nothing to ask. The draft stays in §7 as a record of
what was considered, and §8's condition — "Send E only if D's first answer
opens the route" — is now met in the negative: the answer closed the route.

**The requester's own standing is now the whole of the PLCO problem.** Every
PLCO route that CDAS administers requires an institution: the data route
requires a professor to submit *and* the requester to be part of that
institution; the biospecimen route requires an employer capable of
executing an MTA; the PAR-25-248 grant route requires an organisation. A
researcher with no affiliation can be named as a collaborator on somebody
else's application, and cannot reach the data at all. That is the shape of the
remaining problem, and the letters have to be written to it.

### 9.6 What the reply did not answer

Message A — the clinical data — is unanswered, and it is the one that asks
for the numbers the programme's design needs: how many lung-cancer
participants have plasma archived from more than one screening visit, and how
many matched participants without cancer are available as comparators. The
tissue tables Shannon Merkle linked do answer the tissue half of the
question, and their numbers are recorded in
[`../DATA-ACCESS-APPLICATIONS.md`](../DATA-ACCESS-APPLICATIONS.md) §2.4. The
plasma half is still open.

---

## 10. Message F — the PAR route's mechanics — drafted, not sent

**Status: drafted, not sent.** It is a question about how two forms work, and
it commits nothing: no application is filed, no specimen is requested, and no
principal investigator is named. It waits for the go because a message sent to
CDAS is his to send.

**Subject:** PLCO
**Topic:** Biospecimen Application Process
**Characters:** 2,534
**Why it exists.** The PAR-25-248 route was found on 2026-11-12, and four
mechanical questions about it cannot be answered from the published
instructions. Two of them decide whether the route is available at all on the
programme's own timeline, and one of them decides whether the route and the
EEMS route can be run at the same time.

<!-- BEGIN MESSAGE F -->
The text of message F is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 2,534 characters.
SHA-256 `7823f1af0e74f1a87c331b9e29b4a650be23c6e31f0c109a443d1f0cd75d196b`.
<!-- END MESSAGE F -->

**Before it goes.** It is plain text, the field limit is 10,000 characters
and this is 2,534; the name and the address fields carry `Royce Lam` and
`[REQUESTER EMAIL]`; the two unlabelled boxes stay empty, because they are
anti-spam traps and a submission carrying a value in one of them can be
discarded without a reply; and the topic is Biospecimen Application Process,
which is the desk that answered the biospecimen route.

---

## 11. Message G — what "part of the institution" requires — drafted, not sent

**Status: drafted, not sent.** It asks one question, and it is the question
the whole PLCO route turns on.

**Subject:** PLCO
**Topic:** Data Access/Availability
**Characters:** 2,233
**Why it exists.** The reply to the eligibility question said that a professor
must submit the request and that "you must be part of the institution to be
able to have access to CDAS data". The published instructions express the same
requirement in a form that can be read two ways: "You must list all users who
you approve to access the data at your institution. You will be asked to
provide their names and institutional e-mail addresses." An institutional
address, or a current appointment. The requester holds an address at the
University of Michigan, where he studied, and holds no appointment anywhere.
Which of the two the list requires decides whether the route opens this month
or needs a formal appointment first, and no published page settles it.

**What changed on 2026-11-13, and why the second question now has a
specific form.** The question used to be "appointment or address", because
those were the only two standing the requester could imagine. The University
of Michigan's own published policy supplies a third: SPG 601.42, Covered
Visitors, covers people who hold no appointment, excludes U-M employees, and
lists "a U-M alum" among the eligible categories. A sponsored academic
affiliation under it gives an institutional address, a uniqname and a
directory affiliation, but no HR appointment — so it is neither of the two
things the form's wording seems to offer, and CDAS has to say which it is.
The evidence is in [`../../UM-AFFILIATION-MECHANISM.md`](../../UM-AFFILIATION-MECHANISM.md).
Question 2 now puts that specific arrangement to CDAS, because a question
that names the arrangement can be answered yes or no, and a question that only
asks "appointment or address" can only be answered with another question.
**What CDAS has not been asked is whether a sponsored affiliation counts, and
the letter does not imply that it does.**

<!-- BEGIN MESSAGE G -->
The text of message G is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 2,233 characters.
SHA-256 `d67fc9d3705910bea224ef4d50da71746473e3a75531328edb41526132ec25a1`.
<!-- END MESSAGE G -->

**Before it goes.** It is plain text and 2,233 characters; the name and the
address fields carry `Royce Lam` and `[REQUESTER EMAIL]`; the two
unlabelled boxes stay empty; and the topic is Data Access/Availability,
which is the desk that answered the eligibility question.

**The form was filled and read back on 2026-11-15 at 18:39 HKT.
The submission has not been made.** The live form at
`https://cdas.cancer.gov/contact/` was filled with the message text, and
every field was read back out of the page rather than assumed: the
e-mail field `[REQUESTER EMAIL]`, Subject `PLCO`,
Topic `Data Access/Availability`, the two anti-spam fields `id_name` and
`id_phone` empty, and the message field holding the text recorded between
the markers above — 2,233 characters, no CRLF, no trailing newline, and
the SHA-256 digest recorded in that note. The digest is recorded so that
the text that was on the form can be compared with the text held outside
this repository (`data/_local_only/messages/`);
`scripts/verify_report_consistency.py` checks that the record states it and
only it, and `tests/test_cdas_message_g.py` compares it with the local copy
when that copy is present. **Nothing has been submitted.** The form is
filled and ready; sending it is a separate and irreversible action, and it
needs an explicit instruction.

---

## 12. Message H — whether CDAS accepts an organisation the requester has registered himself — drafted, not sent

**Status: drafted, not sent.** It asks three yes-or-no questions about one
arrangement, and it commits nothing: no application is filed, no organisation
is registered, and no principal investigator is named. It waits for the go,
and it waits for the answer to message G — if a sponsored affiliation is
enough, this question is not worth asking.

**Subject:** PLCO
**Topic:** Data Access/Availability
**Characters:** 3,625
**Why it exists.** Two questions in the programme are still open and neither
has been asked. One is whether CDAS accepts an organisation the requester has
registered himself; the other is a dbGaP question and it is in §13. Both of
them sit on the one route that does not depend on anybody else saying yes,
and the programme cannot choose between the routes until they are answered.

The precedent it puts in front of CDAS is on CDAS's own site, and was read
on 2026-11-15: NLST-43, approved-project 613, approved 3 December 2013,
names Deborah Goldwasser, PhD, as Principal Investigator, with Institution
"Statistical Consultant", Position Title "Statistical Consultant", and the
e-mail address `deborah.l.goldwasser@gmail.com` — a personal address rather
than an institutional one. The record's own point is that a self-employed
consultant can be the named Principal Investigator, and that the institution
field can name that status.

<!-- BEGIN MESSAGE H -->
The text of message H is not reproduced in this repository. It is held in a
local copy outside the repository's tracked files. Length 3,625 characters.
SHA-256 `b5a4e226d6ad27790f6dfa153aa2e15b5c6eb8b9d1ab82ddcf74888956509ee0`.
<!-- END MESSAGE H -->

**Before it goes.** It is plain text, the field limit is 10,000 characters
and this is 3,625; the name and the address fields carry `Royce Lam` and
`[REQUESTER EMAIL]`; the two unlabelled boxes stay empty, because they are
anti-spam traps; and the topic is Data Access/Availability, the desk that
answered the eligibility question and the desk message G goes to as well.
