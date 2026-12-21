---
name: bidcheck
description: Add BidCheck to a Grok Bot so it watches for projects matching the user's products, for any supplier selling to governments and public buyers in Europe (construction, healthcare, energy, IT, transport, environmental services; born in defence, where qualification is hardest) and tells them the best way to win each one. Builds a profile from a company description, searches live TED tenders and early signals, ranks by fit, writes a win guide per QUALIFY match, and qualifies individual tenders for a bid/no-bid decision. Turns a tender document or TED notice into a structured checklist, a scored fit assessment (QUALIFY / HOLD / DECLINE) against a company profile, an award-history read, and a sourced bid board pack. Use when the user asks whether to bid, wants a tender qualified, runs a weekly tender sweep, or needs a board pack for a bid/no-bid meeting.
---

# BidCheck: tender qualification skill

BidCheck is a zero-dependency Python CLI (3.10+, standard library only).
Copy this file into your agent's skill set and point it at a checkout of
the BidCheck repository. For any supplier selling to governments and public buyers in
Europe; born in defence, where qualification is hardest. TED
covers all sectors above the EU thresholds, so the same skill
serves construction, healthcare, energy, IT, transport and
environmental suppliers. The agent prepares analysis; the human
makes the bid/no-bid call.

## When to use

- The user describes their company/products and wants matching
  tenders found: build the profile, show the draft for correction,
  then search TED with early signals.
- The user shares a tender document or notice and asks: should we bid?
- A weekly tender sweep: qualify each new notice against the company
  profile and deliver a ranked shortlist with verdicts and reasons.
- Preparing a bid/no-bid meeting: produce the board pack.
- Checking who keeps winning a buyer's tenders, and when the current
  contract comes back (re-tender window).

Do not use it to write the bid itself, to price it, or as legal or
export-control advice.

## Inputs

| Input | Required | Notes |
|---|---|---|
| Tender document | yes | `.md`, `.txt`, text-based `.pdf`, or a TED notice saved as `.json` (Search API style) / `.xml` (eForms UBL) |
| Company description + products | onboarding | Plain language; `profile build` drafts the profile. Show inferred/check lists and let the user correct it before searching |
| Company profile JSON | for scoring/search | Products with keywords, CPV codes, countries, exclusion keywords. Build it, start from a segment pack in `profiles/`, or edit by hand |
| Award history JSON | optional | Buyer, winner, title, award date, value, duration, from published award notices. Start from `examples/sample_awards.json` |
| `XAI_API_KEY` | Grok engine only | Read from the environment, never written to disk |

## Commands

```bash
# Zero-setup demo (embedded fictional tender, verdict + board-pack summary)
bidcheck demo

# Onboarding: description -> profile draft -> live TED search + early signals
bidcheck profile build --description "..." --products "A, B" \
  --countries SE,NO --out profile.json
bidcheck search --profile profile.json --days 30 --limit 20 --early-signals
bidcheck search --profile profile.json --json -o shortlist.json

# Win guide for one opportunity (search attaches one to each QUALIFY row)
bidcheck tender.md --offline --profile profile.json --awards awards.json --win-guide

# BidCheck Weekly: dated report (top QUALIFY + win-guide summaries,
# early signals, declines with reasons, coverage note) + calendar file
bidcheck weekly --profile profile.json --out reports/ --ics deadlines.ics
bidcheck weekly --segment eo-ir-supplier --out reports/   # or construction-infrastructure, healthcare-medtech, energy-utilities, it-software-public-sector, transport-logistics, environmental-services
bidcheck weekly --offline-sample --out reports/   # fictional, labelled SAMPLE

# Deadline calendar events on any qualify/search/weekly run
# (clarification + submission, reminders 7 days and 48 hours before)
bidcheck tender.md --offline --profile profile.json --ics deadlines.ics
bidcheck search --profile profile.json --early-signals --ics deadlines.ics

# Why-not feedback: agree/disagree with a reason tunes keyword weights
bidcheck feedback --register register.json --ref 123456-2026 --disagree \
  --reason "We sell harbour sensors now" --keywords "harbour sensor" \
  --profile profile.json

# MCP server for agent hosts (tools: qualify_tender, qualify_ted_notice, board_pack)
bidcheck mcp   # see docs/mcp.md

# Qualify one tender, scored against the profile (offline, no key)
bidcheck tender.md --offline --profile profile.json --awards awards.json

# Messy real-world tender via the Grok API engine
bidcheck tender.pdf --grok --profile profile.json

# TED notice file (auto-detected by extension, no network)
bidcheck notice.json --profile profile.json

# Machine-readable output for ranking, registers, spreadsheets
bidcheck notice.json --profile profile.json --awards awards.json \
  --format json -o qualification.json

# Sourced pack for the bid board meeting
bidcheck tender.md --offline --profile profile.json \
  --awards awards.json --board-pack -o board-pack.md

# Reproducible countdowns (pin "today"; default is the real today)
bidcheck tender.md --offline --today 2026-12-21
```

Without installation: `PYTHONPATH=src python3 -m bidcheck ...` from the
repo root. If `XAI_API_KEY` is set and no engine flag is given, Grok
mode is used; otherwise BidCheck falls back to offline and says so on
stderr. Exit code 0 on success, 1 on extraction failure, 2 on bad
input (missing file, invalid profile/awards/`--today`).

## Output

Markdown checklist by default; `--board-pack` for the meeting document;
`--format json` for agents. JSON is one object; full schema in
`docs/json-schema.md`. The fields an agent acts on:

- `title`, `buyer`, `reference`, `country`, `cpv_codes`
- `deadline`, `days_to_deadline`, `clarification_deadline`,
  `days_to_clarification_deadline` (negative means passed; null means
  not found, report it as unknown)
- `eligibility_requirements`, `mandatory_documents`,
  `evaluation_criteria`, `risks_red_flags`, `go_no_go_questions`
  (arrays of strings)
- `assessment` (only with `--profile`): `verdict`
  (`QUALIFY` / `HOLD` / `DECLINE`), `total_score` (0-100),
  `verdict_reason`, `product`, `fit_level` (`Fit` / `Partial` /
  `Adjacent`), `route_to_market` (`direct` / `through platform builder` /
  `through integrator`), `exclusion_hits`, `review_questions`, and
  `dimensions[]` with per-dimension `score`, `weight`, `rationale`,
  `sources`
- `award_history` (only with `--awards`): `repeat_winner`,
  `repeat_winner_wins`, `latest_winner`, `retender_window`
  (`[start, end]` dates or null)
- `board_pack` (only with `--board-pack --format json`): the pack as a
  markdown string

Search JSON: `tenders[]` and `early_signals[]`, each row with
`reference`, `title`, `buyer`, `country`, `deadline`,
`days_to_deadline`, `url` (TED notice), and the full `assessment`.
Early signals are planned purchases, not tenders: no deadline exists
yet; frame them as positioning windows. QUALIFY rows carry
`win_guide` (route_to_win, positioning, incumbent_counter_strategy,
clarification_questions, teaming_gaps, evidence_checklist,
backward_timeline, risks_and_walkaway_triggers): present it as the
pursuit plan, keep its missing-data labels, and never add buyer
intent, prices or win probabilities it does not contain. Search needs network and
TED is slow; on failure report the error plainly, never invent rows.

When reporting to the user, lead with verdict, score, product, route,
and days to deadline. Always include the decline reasons for DECLINE
items in a sweep; the filter must stay visible. Quote rationales rather
than paraphrasing scores into confidence.

## Agent team: Scout, Analyst, Red Team, Coach

Run the skill as a four-role team when the user wants a weekly
rhythm, not a one-off answer (full recipe: `docs/agent-team.md`,
prompts: `examples/agent_team_prompts.md`):

- **Scout** builds the profile and sweeps: `profile build`,
  `search --early-signals`, `weekly`. Delivers the shortlist,
  early signals, declines with reasons, and the coverage note.
  Never invents rows; TED failure is reported plainly.
- **Analyst** deep-qualifies picked opportunities: board pack with
  award history, six dimensions with rationales, missing labelled.
- **Red Team** attacks the bid: incumbent case, eligibility gaps,
  clearance/export questions, route reality, walk-away triggers.
  Never argues an exclusion hit back into contention.
- **Coach** writes the win guide and calendar deadlines
  (`--win-guide`, `--ics`) and drafts clarification questions for
  the human to send. No role contacts a buyer or submits anything.

Human agree/disagree feedback goes to the why-not register
(`bidcheck feedback`); keyword weights in the profile copy adjust
from dated reasons only.

## Safety rules

1. **Never submit a bid**, and never imply BidCheck or the agent can.
   Submission is the human's act, on the buyer's own portal.
2. **Never contact the buyer** (or an incumbent, partner, or
   integrator) on the user's behalf. Draft clarification questions for
   the human to send through the official channel, and warn them about
   the clarification deadline.
3. **Clearance, export, ITAR and dual-use terms are questions, never
   conclusions.** Surface `assessment.review_questions` verbatim for
   the user's advisors.
4. **The verdict is not a prediction of award.** It scores fit against
   the profile and the friction in the way. Say so when presenting a
   score, especially a high one.
5. **Missing means missing.** Null fields and empty lists mean "not
   found in the document", not "does not apply". Turn them into open
   questions; never estimate a deadline, value, or requirement.
6. **Exclusions are hard rules.** If `exclusion_hits` is non-empty, the
   score was capped at 25 by design. Do not argue the tender back into
   contention; report the hit and let the human overrule explicitly.
7. **Keep the user's data local.** Profile, awards, and tender files
   are the user's pipeline. Do not upload them anywhere beyond the
   engine the user chose (offline mode sends nothing anywhere).
