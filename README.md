# BidCheck

[![tests](https://github.com/aghinyanA/bidcheck/actions/workflows/tests.yml/badge.svg)](https://github.com/aghinyanA/bidcheck/actions/workflows/tests.yml)

**Tender document in, bid/no-bid qualification checklist out.**

BidCheck reads a tender document (Markdown, plain text, a text-based PDF,
or a TED notice saved as JSON/XML) and produces a structured qualification
checklist a bid team can act on in minutes: buyer, submission deadline with
a days-remaining countdown, clarification-question deadline, eligibility
requirements, mandatory documents, evaluation criteria, commercial/legal
red flags, and the go/no-go questions that must be answered before anyone
starts writing a bid.

It is the open-source core of a tender qualification workflow built by a
procurement practitioner: the first hour of every bid decision is usually
spent re-reading the same document to extract the same seven things.
BidCheck does that hour in seconds, and leaves the judgement to humans.

## Three ways in, one checklist out

| Engine | Needs | Best for |
|---|---|---|
| `--offline` | nothing | Demos, CI, well-structured documents. Deterministic rule-based extraction: labelled fields, section headings, bullet lists, keyword red flags. |
| `--grok` | `XAI_API_KEY` | Real-world tenders: messy prose, annexes, requirements buried in contract terms. Uses the xAI Grok API (OpenAI-compatible) and returns the same checklist shape. |
| TED import | a notice file | TED (Tenders Electronic Daily) notices saved locally as JSON (Search API style) or XML (eForms UBL). Auto-detected from the `.json`/`.xml` extension, or force it with `--ted`. No network calls. |

If `XAI_API_KEY` is set, Grok mode is used by default; otherwise BidCheck
falls back to offline mode and says so on stderr.

## Install

Python 3.10+, standard library only, no dependencies.

```bash
git clone <your-fork-url> bidcheck
cd bidcheck
pip install .
```

Or run it without installing:

```bash
PYTHONPATH=src python3 -m bidcheck examples/sample_tender.md --offline
```

## Usage

```bash
# Offline demo on the bundled fictional tender
bidcheck examples/sample_tender.md --offline

# TED notice import (JSON or XML file, no network)
bidcheck examples/sample_ted_notice.json
bidcheck notice.xml --ted

# Reproducible countdowns: pin "today" (default is the real today)
bidcheck examples/sample_tender.md --offline --today 2026-12-21

# Grok mode on a real tender
export XAI_API_KEY=...            # from console.x.ai
bidcheck tender.pdf --grok

# Machine-readable output for a pipeline / spreadsheet / CRM
bidcheck tender.md --format json -o qualification.json

# Choose a model (default: $XAI_MODEL, else grok-4)
bidcheck tender.md --grok --model grok-4
```

Environment variables: `XAI_API_KEY` (required for Grok mode),
`XAI_MODEL` (optional), `XAI_BASE_URL` (optional, default
`https://api.x.ai/v1`). Keys are read from the environment only and are
never written to disk by BidCheck.

## Demo output

`bidcheck examples/sample_tender.md --offline --today 2026-12-21` on the
fictional sample tender in this repo produces (countdowns are relative to
`--today`, or to the real today when the flag is omitted):

```markdown
# Bid qualification: Provision of Harbour Lighting Maintenance Services

- **Buyer:** Port of Northhaven Authority (fictional)
- **Deadline:** 2027-03-15 12:00 (84 days remaining)
- **Clarification questions by:** 2027-02-22 12:00 (63 days remaining)
- **Reference:** PNA-2027-014
- **Extracted with:** offline

## Eligibility requirements

- [ ] Registered company with at least three years of trading history
- [ ] Annual turnover of at least EUR 2,000,000 in each of the last two years
- [ ] Three references for similar lighting maintenance contracts in the last five years
- [ ] Public liability insurance of at least EUR 5,000,000
- [ ] Certified electricians available for 24/7 call-out within 4 hours

## Mandatory documents

- [ ] Completed tender form, signed by an authorised representative
- [ ] Company registration certificate, not older than three months
- [ ] Audited accounts for the last two financial years
- [ ] Insurance certificate showing the required cover
- [ ] Health and safety policy and method statement

## Evaluation criteria

- [ ] Price: 60 percent, lowest compliant price scores maximum points
- [ ] Service plan and response times: 25 percent
- [ ] Relevant experience and references: 15 percent

## Risks / red flags

- [ ] Liquidated damages apply: check cap and trigger.
- [ ] Performance bond required: confirm bank capacity and cost.
- [ ] Mandatory site visit: missing it may disqualify the bid.
- [ ] Turnover threshold mentioned: verify against last audited accounts.
- [ ] Insurance requirement mentioned: confirm cover level is in place.
- [ ] Reference requirements mentioned: check number, recency and similarity.
- [ ] Framework agreement: volume is not guaranteed unless stated.
- [ ] No volume guarantee: price the risk, not the headline value.
- [ ] Long payment terms (90 days): check cash-flow impact.

## Go / no-go questions

- [ ] Can the full bid be produced and approved before 2027-03-15 12:00?
- [ ] Are our clarification questions submitted before 2027-02-22 12:00?
- [ ] Do we meet every eligibility requirement with evidence we can produce before the deadline?
- [ ] Can we deliver the full scope at a margin that survives the stated contract terms?
- [ ] Is there an incumbent or a specification written around a competitor?
- [ ] Has legal/finance reviewed each red flag above, and is any of them a hard no?
```

## Architecture

```
tender.md / .txt / .pdf        TED notice .json / .xml
        |                                |
        v                                v
  read_document()          cli.py     parse_ted_notice()   ted.py
        |                                |
        +-- extract_offline()         offline.py  rule-based, deterministic
        +-- extract_with_grok()       grok.py     xAI API, JSON mode
        |
        v
  Qualification            models.py  one dataclass, every engine
        |
        v
  apply_countdowns()       dates.py   deadline + clarification countdowns
        |
        v
  render_markdown/json     render.py
```

Design choices:

- **One schema, every engine.** Offline, Grok and TED output are
  interchangeable, so downstream tooling never cares which produced a
  checklist. Countdowns are computed once, after extraction, against
  `--today` or the real today.
- **Missing means missing.** Fields not found in the document come back as
  `null` / "not found" and turn into explicit go/no-go questions, instead
  of being silently invented. In bid qualification, a hallucinated
  deadline is worse than no deadline.
- **Zero dependencies.** The whole tool, including minimal PDF text
  extraction, is Python standard library, so it runs anywhere Python does.
- **Checklist, not verdict.** BidCheck structures the decision; it does not
  make it. Go/no-go stays with the bid team.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

28 tests, no network, no API key: offline extraction against the sample
tender, deadline parsing and countdowns, TED JSON/XML import, CLI
markdown/JSON modes, clean failure without a key, and PDF text extraction
on a generated fixture. CI runs the suite on Python 3.11 and 3.12.

## Roadmap

- [ ] Multi-document tenders (notice + specification + draft contract merged
      into one checklist, with source citations per item)
- [x] TED (Tenders Electronic Daily) notice import from a local JSON/XML file
- [ ] TED notice fetch by publication number (network)
- [x] Deadline countdown and clarification-question deadline tracking
- [ ] Company profile matching: score eligibility requirements against a
      stored capability profile (turnover, insurance, references)
- [ ] Weekly tender sweep agent: watch sources, qualify new notices with
      BidCheck, deliver a ranked shortlist
- [ ] OCR path for scanned PDFs

## Status and honesty note

Early, small, and real: the offline engine is heuristic and will miss
requirements hidden in prose; the Grok engine is the serious path for real
documents. The sample tender is fictional. No real tender, buyer, or bid
data is included in this repository.

## License

MIT. See [LICENSE](LICENSE).

## About the builder

BidCheck is the open-source core of **Pursignia**, a tender and bid
qualification product for defence and critical-infrastructure suppliers,
built by Armen Aghinyan (Stockholm), who has 16+ years in defence and
government procurement on the supplier side. The Pursignia application
itself is private; this repository is the public qualification engine.

Armen also builds **Gbrain**, a local-first personal AI chief-of-staff
system: a private knowledge workspace with hybrid retrieval and local
embeddings that runs agent workflows over his own documents, with strict
data separation between projects. Gbrain is private by design; BidCheck
is where the public, reusable parts land.

The plan with Grok: use the Grok API as BidCheck's extraction engine for
real tender documents, and Grok Bot agents for weekly tender sweeps that
qualify new notices and deliver a ranked shortlist.
