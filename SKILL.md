---
name: bidcheck
description: Qualify a public tender for a bid/no-bid decision. Turns a tender document or TED notice into a structured checklist, a scored fit assessment (QUALIFY / HOLD / DECLINE) against a company profile, an award-history read, and a sourced bid board pack. Use when the user asks whether to bid, wants a tender qualified, runs a weekly tender sweep, or needs a board pack for a bid/no-bid meeting.
---

# BidCheck: tender qualification skill

BidCheck is a zero-dependency Python CLI (3.10+, standard library only).
Copy this file into your agent's skill set and point it at a checkout of
the BidCheck repository. The agent prepares analysis; the human makes
the bid/no-bid call.

## When to use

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
| Company profile JSON | for scoring | Products with keywords, CPV codes, countries, exclusion keywords. Start from a segment pack in `profiles/` (EO/IR, C-UAS, naval, cyber, facilities) and edit keywords; setup takes about five minutes (see `docs/grok-bot.md`) |
| Award history JSON | optional | Buyer, winner, title, award date, value, duration, from published award notices. Start from `examples/sample_awards.json` |
| `XAI_API_KEY` | Grok engine only | Read from the environment, never written to disk |

## Commands

```bash
# Zero-setup demo (embedded fictional tender, verdict + board-pack summary)
bidcheck demo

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

When reporting to the user, lead with verdict, score, product, route,
and days to deadline. Always include the decline reasons for DECLINE
items in a sweep; the filter must stay visible. Quote rationales rather
than paraphrasing scores into confidence.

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
