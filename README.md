# BidCheck for Grok Bot

[![tests](https://github.com/aghinyanA/bidcheck/actions/workflows/tests.yml/badge.svg)](https://github.com/aghinyanA/bidcheck/actions/workflows/tests.yml)

**Add BidCheck to your Grok Bot: it watches for projects matching your products and tells you the best way to win each one.**

A tender-qualification skill any Grok Bot user can run, for any supplier selling to governments and public buyers in Europe. Born in defence, where qualification is hardest; the same reading, scoring and win-guide discipline applies to construction, healthcare, energy, IT, transport and environmental services. Describe your company, BidCheck builds your profile, searches live TED tenders and early signals (planned purchases) matching your products, ranks them by fit, and for every QUALIFY match writes a win guide: best route to win, positioning, incumbent counter-strategy, clarification questions, teaming gaps, evidence checklist, backward timeline, walk-away triggers.

BidCheck reads a tender document (Markdown, plain text, a text-based PDF,
or a TED notice saved as JSON/XML) and produces a structured qualification
checklist a bid team can act on in minutes: buyer, submission deadline with
a days-remaining countdown, clarification-question deadline, eligibility
requirements, mandatory documents, evaluation criteria, commercial/legal
red flags, and the go/no-go questions that must be answered before anyone
starts writing a bid. With a company profile it also scores the fit
(six weighted dimensions, each with a rationale), names the route to
market, and returns a QUALIFY / HOLD / DECLINE verdict. The judgement
stays human; the reading does not have to be.

It is built to be picked up by other people's bots, not just its
author's: zero dependencies, deterministic scoring, stable JSON out,
and the safety rules (never submit a bid, never contact the buyer,
clearance/export flagged as questions, verdict is not a prediction of
award) written into the skill itself.

**Start from your company description.** Paste what you sell; BidCheck
builds your profile, then searches live TED tenders and early signals
(planned purchases) matching it, ranked by fit:

```bash
bidcheck profile build \
  --description "We build EO/IR cameras and searchlights for coast guards in Sweden and Norway. We do not sell weapons." \
  --products "EO/IR cameras, searchlights" --out profile.json
bidcheck search --profile profile.json --days 30 --early-signals
```

**Try it in 30 seconds, no setup:**

```bash
bidcheck demo
# or, from a clone without installing:
PYTHONPATH=src python3 -m bidcheck demo
```

A fictional tender, fictional company and fictional award history are
embedded in the package: verdict, dimension scores and a board-pack
summary, no files and no API key. `today` is pinned to 2026-12-21 so
the demo is reproducible (pass `--today` to move it).

**Who it is for**

- **Any supplier selling to governments and public buyers in
  Europe** - construction, healthcare, energy, IT, transport,
  environmental services - who receives more notices than senior
  people can read and needs a defensible qualify / hold / decline
  call on each one.
- **Defence and critical-infrastructure suppliers**, the flagship
  segment BidCheck was born in, where clearance, export terms and
  incumbency make qualification hardest.
- **Bid managers** who want the first hour of every bid decision done
  before the meeting, deadlines and red flags already listed.
- **Grok Bot builders** who want a ready-made qualification step for a
  tender-watch agent: weekly sweep in, ranked shortlist out.

**The market: every public buyer in Europe, not only defence.**
TED (Tenders Electronic Daily) publishes contract notices, award
notices and prior information notices for **all sectors** above the
EU thresholds - construction, healthcare, energy, IT, transport,
environmental services, defence and the rest - for every EU/EEA
country. The qualification problem is the same everywhere: too many
notices, senior time scarce, incumbency and eligibility buried in
the documents. BidCheck was born in defence, where qualification is
hardest (clearance, export terms, platform routes), and the same
engine now ships segment packs for the bigger public-sector fields.
National portals below the EU thresholds are not covered yet; that
is stated, not hidden.

**Live demo:** [aghinyana.github.io/bidcheck](https://aghinyana.github.io/bidcheck/)
- describe your company in the browser, BidCheck builds the profile,
searches live TED, ranks matches, shows early signals and a win guide
for the top match. (GitHub Pages must be enabled for this repo,
Settings -> Pages -> deploy from branch, folder `/docs`; until then
open [`docs/index.html`](docs/index.html) locally. If the TED API is
unreachable from your browser, the page falls back to embedded
fictional results, clearly labelled DEMO DATA.)

**Start here**

- [`docs/index.html`](docs/index.html): the live demo page (vanilla HTML/CSS/JS, no
  dependencies, no CDNs).
- [`docs/agent-team.md`](docs/agent-team.md): run BidCheck as a
  four-role agent team - Scout, Analyst, Red Team, Coach.
- [`docs/benchmark.md`](docs/benchmark.md): BidCheck vs a
  keyword-alert baseline, measured on the eval set.
- [`SKILL.md`](SKILL.md): the agent skill definition. Copy this into
  your bot's skill set; it carries the commands, output fields, and
  safety rules.
- [`docs/grok-bot.md`](docs/grok-bot.md): recipes for Grok Bot users,
  including the weekly tender sweep and five-minute profile setup.
- [`examples/grok_bot_prompts.md`](examples/grok_bot_prompts.md):
  copy-paste prompts (qualify this tender, weekly sweep, board pack
  for Friday, who keeps winning this buyer, decline register).
- [`docs/json-schema.md`](docs/json-schema.md): the machine-readable
  output, key by key.
- [`docs/mcp.md`](docs/mcp.md): run BidCheck as an MCP server so any
  agent host can call it as a tool (`bidcheck mcp`).
- [`profiles/`](profiles/): segment profile packs (defence EO/IR,
  C-UAS, naval, cyber, facilities, plus construction, healthcare,
  energy, IT, transport, environmental). Pick one, edit keywords, score.
- [`evals/`](evals/): 26 fictional tenders with expected verdicts;
  `python3 evals/run_evals.py` prints measured accuracy.

## WOW batch: demo page, weekly report, agent team

- **Live demo page** ([`docs/index.html`](docs/index.html),
  https://aghinyana.github.io/bidcheck/ once GitHub Pages is enabled
  for the repo, Settings -> Pages -> deploy from branch, folder
  `/docs`): company description in, profile built in the browser,
  live TED search, ranked matches with verdict badges, early
  signals, declines with reasons, matches-by-country summary, and a
  win guide for the top match. Vanilla HTML/CSS/JS, self-contained,
  no CDNs or fonts. If the TED API cannot be reached from the
  browser (CORS/network/timeout), it falls back to embedded
  fictional results, clearly labelled **DEMO DATA**.
- **First live Weekly, 2026-12-22:** [EO/IR segment](reports/bidcheck-weekly-2026-12-22-eo-ir-supplier.md)
  (68 matching tenders, 3 QUALIFY in top 10) and
  [IT/software segment](reports/bidcheck-weekly-2026-12-22-it-software-public-sector.md)
  (750 matching, 9 QUALIFY in top 10), both from live TED.
- **Weekly #2, 2026-12-29:** [EO/IR segment](reports/bidcheck-weekly-2026-12-29-eo-ir-supplier.md)
  (35 matching tenders, 2 QUALIFY in top 10, 1 early signal) and
  [IT/software segment](reports/bidcheck-weekly-2026-12-29-it-software-public-sector.md)
  (466 matching, 5 QUALIFY in top 10, 21 early signals), both from
  live TED, window 2026-12-22 to 2026-12-29.
- **BidCheck Weekly** (`bidcheck weekly`): the dated report a Grok
  Bot delivers every week - top QUALIFY matches with win-guide
  summaries, early signals, the why-not register (declines with
  reasons), and a coverage note stating exactly what was searched
  and what was not. Live TED by default; `--offline-sample` renders
  the same format from fictional notices, labelled SAMPLE (see
  [`reports/bidcheck-weekly-2026-12-21-sample.md`](reports/bidcheck-weekly-2026-12-21-sample.md)).
- **Agent team** ([`docs/agent-team.md`](docs/agent-team.md),
  prompts in [`examples/agent_team_prompts.md`](examples/agent_team_prompts.md)):
  Scout finds, Analyst scores, Red Team attacks the bid, Coach
  writes the win guide and calendar. One skill, four argued roles,
  human makes the call.
- **Calendar export** (`--ics deadlines.ics` on qualify, search and
  weekly): clarification and submission deadline events with
  reminders 7 days and 48 hours before. Missing dates produce no
  event; nothing is invented.
- **Why-not register** (`bidcheck feedback`): agree/disagree on a
  verdict, with a required reason, stored in a register JSON you
  own. Keyword weights adjust in a profile copy (clamped 0.2-2.0,
  HOLD feedback recorded but never tuned on), so the filter learns
  only from dated human judgement.
- **Benchmark** ([`docs/benchmark.md`](docs/benchmark.md),
  `bidcheck benchmark`): on the 26-case fictional eval set,
  BidCheck scores 26/26 verdict accuracy with 0 noise surfaced;
  a keyword-alert baseline scores 16/26 and surfaces 10 notices a
  bid board would hold or decline. Honest label: fictional
  regression set, not field accuracy.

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
# Zero-setup demo: embedded fictional tender, verdict + board-pack summary
bidcheck demo

# Build a profile from a company description (review the draft before use)
bidcheck profile build --description-file examples/company_description.txt \
  --products "EO/IR cameras, searchlights" --out profile.json
# Optional: --countries SE,NO,DE, --company "Name", --grok to enrich
# keywords/CPV via the Grok API (needs XAI_API_KEY)

# Search live TED tenders matching the profile, ranked by fit.
# --early-signals adds prior information notices (planned purchases).
bidcheck search --profile profile.json --days 30 --limit 20 --early-signals
bidcheck search --profile profile.json --json -o shortlist.json

# Win guide for one opportunity (search attaches one to each QUALIFY row)
bidcheck tender.md --offline --profile profile.json \
  --awards awards.json --win-guide

# BidCheck Weekly: dated report + deadline calendar file
bidcheck weekly --profile profile.json --out reports/ --ics deadlines.ics
bidcheck weekly --segment eo-ir-supplier --out reports/
bidcheck weekly --offline-sample --out reports/   # fictional, labelled SAMPLE

# Why-not feedback: agree/disagree with a reason tunes keyword weights
bidcheck feedback --register register.json --ref 123456-2026 --disagree \
  --reason "We sell harbour sensors now" --keywords "harbour sensor" \
  --profile profile.json

# Benchmark vs keyword-alert baseline (docs/benchmark.md)
bidcheck benchmark

# MCP server for agent hosts (JSON-RPC over stdio, docs/mcp.md)
bidcheck mcp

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

# Machine-readable output for agents / pipelines (schema: docs/json-schema.md)
bidcheck tender.md --format json -o qualification.json

# Choose a model (default: $XAI_MODEL, else grok-4)
bidcheck tender.md --grok --model grok-4

# Score fit against your company profile (products, CPV, countries, exclusions)
bidcheck examples/sample_tender.md --offline --profile examples/sample_profile.json

# Add award history: who won this buyer's similar tenders before
bidcheck examples/sample_tender.md --offline \
  --profile examples/sample_profile.json --awards examples/sample_awards.json

# Bid board pack for the bid/no-bid meeting, every claim sourced
bidcheck examples/sample_tender.md --offline --today 2026-12-21 \
  --profile examples/sample_profile.json --awards examples/sample_awards.json \
  --board-pack -o board-pack.md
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

## Fit scoring: QUALIFY / HOLD / DECLINE

With `--profile`, BidCheck scores the tender against your company the
way a bid board would: six weighted dimensions, each 0-100 with a
plain-language rationale. The profile is a small JSON file you own
(products with keywords, CPV codes, countries, exclusion keywords);
see `examples/sample_profile.json`.

| Dimension | Weight | What it reads |
|---|---:|---|
| Product fit | 30% | Product keyword matches, CPV exact/group match. Also names the product touched and the fit level: Fit / Partial / Adjacent. |
| Market / country fit | 15% | Buyer country against your market list. |
| Eligibility burden | 15% | Requirements, mandatory documents, heavy signals (turnover, insurance, references, bonds). Higher score = lighter burden. |
| Timing | 15% | Days to submission and clarification deadlines. |
| Competition / incumbency | 10% | Award history (`--awards`): repeat winner, contestability. Falls back to incumbency signals in the text. |
| Strategic value | 15% | Framework, duration, extension and reference-value signals. |

Verdict from the weighted total: **QUALIFY** at 65+, **HOLD** at 45-64,
**DECLINE** below 45, each with a one-line reason. Two hard rules:

- An **exclusion keyword** match caps the total at 25, whatever the fit.
  Exclusions are the tenders you never bid on, decided in advance.
- A **deadline already passed** caps the total at 25, **no product
  keyword or CPV match** caps it at 40, and **under a week to the
  deadline** caps it at 64 (HOLD at best, unless the bid is already
  substantially prepared). Other dimensions cannot compensate for
  not selling what is being bought, or for having no time to bid.
- **Clearance, export, ITAR and dual-use terms are flagged as questions**
  for the review, never concluded by the tool.

Route to market is assessed with the fit: **direct**, **through platform
builder**, or **through integrator**, with the signal that decided it.

The score is a qualification aid for the bid/no-bid discussion. It is
**not a prediction of award**: it says how well the tender fits this
company and how much friction stands in the way, nothing more.

Sample verdict on the fictional tender, profile and award history in
this repo (`--today 2026-12-21`):

```markdown
## Fit assessment: QUALIFY (74/100)

Fit product fit via direct route, with time to bid. Product: Harbour
lighting maintenance (Fit); route to market: direct.

| Dimension | Score | Weight | Rationale |
|---|---:|---:|---|
| Product fit | 88/100 | 30% | 3 keyword(s) matched; CPV 50232100 matches the profile exactly. |
| Market / country fit | 90/100 | 15% | Buyer country NO is in the profile's market list. |
| Eligibility burden | 39/100 | 15% | 5 requirements, 5 documents; turnover, insurance, references, 24/7 signals. |
| Timing | 90/100 | 15% | 84 day(s) to the submission deadline. |
| Competition / incumbency | 35/100 | 10% | Repeat winner took 2 of 3 recorded awards from this buyer. |
| Strategic value | 74/100 | 15% | Framework agreement, extension, initial term. |
```

Note the shape of that verdict: qualify, but the board pack still puts
the entrenched incumbent and the eligibility burden on the table.

## Profile builder and live TED search

Onboarding is three steps: **describe, build, search.**

1. **Describe.** One paragraph about the company plus a product list.
   `examples/company_description.txt` is a fictional example.
2. **Build.** `bidcheck profile build` drafts `profile.json`:
   product keywords in buyer language, CPV divisions from matched
   segment packs, countries from your text or `--countries`
   (default: the full EU/EEA TED area, with a note), and exclusions
   only from explicit statements ("we do not sell X") - never
   invented. It prints what was inferred and what to check.
   `examples/generated_profile.json` is the draft that command
   produces from the sample description. With `--grok` and an
   `XAI_API_KEY`, Grok suggests extra keywords/CPV, merged into the
   offline draft; without a key it fails cleanly and says so.
3. **Search and win.** `bidcheck search --profile profile.json` queries the
   public TED Search API (no key; expert query from your CPV codes,
   product phrases, countries and a `--days` publication window),
   scores every returned notice against the profile, and prints a
   ranked shortlist: verdict, score, buyer, deadline countdown,
   product touched, route, and the TED link for every row.
   `--early-signals` adds prior information notices - planned
   purchases that are not tenders yet - as a separate section, so
   you can position before the contract notice lands. `--json` for
   agents and registers.

Honest limits: TED search is live network and TED is slow (seconds
per query); failures exit with a plain message, never invented
results. CPV divisions are broad, so early shortlists include
adjacent notices scored HOLD/DECLINE with reasons - trimming CPV
codes and keywords to your exact market is the tuning step. Search
covers TED (EU thresholds); national portals below threshold are not
included. Verdicts remain a qualification aid, not a prediction.

## Segment profile packs

Nobody should write a profile from scratch. `profiles/` ships eleven
segment templates; pick the closest, rename the company, edit the
product keywords to your catalogue, trim the countries to your
markets, and keep the exclusions honest:

| Pack | For |
|---|---|
| `profiles/eo-ir-supplier.json` | EO/IR cameras, surveillance, optronics support |
| `profiles/c-uas-supplier.json` | Counter-drone detection and mitigation |
| `profiles/naval-systems.json` | Vessel systems, naval sensors, refit and support |
| `profiles/cyber-security.json` | SOC services, security consulting, security software |
| `profiles/facilities-services.json` | Facilities management, cleaning, building maintenance |
| `profiles/construction-infrastructure.json` | Road/bridge construction, buildings, design services |
| `profiles/healthcare-medtech.json` | Medical devices, consumables, healthcare services |
| `profiles/energy-utilities.json` | Solar/wind, grid equipment, energy services |
| `profiles/it-software-public-sector.json` | SaaS platforms, IT services, data infrastructure |
| `profiles/transport-logistics.json` | Buses, rolling stock, transport and logistics services |
| `profiles/environmental-services.json` | Waste/recycling, water/wastewater, remediation |

```bash
bidcheck tender.md --offline --profile profiles/eo-ir-supplier.json --board-pack
```

Keywords are matched as plain phrases against the document text, so
five minutes of keyword editing is the whole setup. CPV codes in the
packs are realistic segment divisions; replace them with the exact
codes you actually bid under.

## Award history and the bid board pack

`--awards awards.json` reads a list you maintain from award notices:
buyer, winner, title, award date, value, duration. BidCheck reports who
won this buyer's similar tenders, detects a repeat winner, and estimates
the re-tender window (latest contract end minus 6-12 months). Values
under 100 are treated as **not published**, because buyers sometimes
record a nominal 1 instead of the real value. See
`examples/sample_awards.json` (fictional).

`--board-pack` renders the document the bid/no-bid meeting reads:
Opportunity summary; Fit and route to market; Questions for the tender
documents; Competitive read; Timing; Open questions for review. Every
claim carries its source where feasible (extraction field, document
line, profile, or awards file); anything missing is labelled not found,
never filled in.

## MCP server: BidCheck as an agent tool

`bidcheck mcp` runs a Model Context Protocol server (JSON-RPC over
stdio, standard library only) with three tools: `qualify_tender`,
`qualify_ted_notice` and `board_pack`. Any MCP-speaking agent host can
call tender qualification directly, with the safety rules carried in
the tool descriptions. Config snippet and tool reference:
[docs/mcp.md](docs/mcp.md).

## Eval set

`evals/` holds 26 fictional tenders (strong fit per segment, exclusion,
incumbent lock-in, clearance flag, past deadline, wrong country,
adjacent fit, integrator and platform routes, heavy eligibility
burden, short deadline), each scored against a segment profile pack.
Expected verdicts are the bid-board judgement a human would make given
that profile. Run it:

```bash
python3 evals/run_evals.py
```

Current measured accuracy: **26/26 (100%)** on this fictional set,
with a test asserting at least 85%. Treat it as a regression set that
keeps scoring honest when rules change, not as field accuracy on real
tenders; the cases were written to cover the decision shapes a bid
board actually argues about.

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
        +-- assess()           scoring.py  six dimensions, verdict, route
        |     ^ profile.json   profile.py  products, CPV, countries, exclusions
        |     ^ awards.json    awards.py   repeat winner, re-tender window
        v
  render_markdown/json     render.py
  render_board_pack()      boardpack.py  sourced pack for the bid board
  demo                     demo.py       embedded fictional demo
  MCP server (stdio)       mcp_server.py qualify / TED / board pack tools
  profile build            profile_builder.py  description -> profile draft
  search                   ted_search.py live TED query, ranked shortlist
  win guide                winguide.py   route/positioning/timeline per match
  weekly report            weekly.py     BidCheck Weekly + sample data
  calendar export          ics.py        deadline events, 7d/48h reminders
  why-not register         feedback.py   agree/disagree -> keyword weights
  benchmark                benchmark.py  vs keyword-alert baseline
  live demo page           docs/         vanilla JS, TED fetch, DEMO DATA fallback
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

108 tests, no network in tests (TED/Grok calls are mocked), no API key: offline extraction against the sample
tender, deadline parsing and countdowns, TED JSON/XML import, profile
scoring and verdicts (including the exclusion, past-deadline, no-fit
and short-deadline caps), award-history analysis, board pack rendering,
CLI markdown/JSON modes, the zero-setup demo, segment profile packs,
the MCP server (in-process JSON-RPC), the 26-case eval set at 85%+
accuracy, profile building from a description, TED query building /
notice parsing / ranking / error paths with mocked network, clean
failure without a key, win-guide sections/sources/missing-data
labelling, weekly report sections/sample labelling, ICS escaping/
folding/reminders, why-not feedback weights, benchmark numbers,
demo-site self-containment, and PDF text extraction on a generated
fixture. CI runs the suite on Python 3.11 and 3.12.

## Roadmap

- [ ] Multi-document tenders (notice + specification + draft contract merged
      into one checklist, with source citations per item)
- [x] TED (Tenders Electronic Daily) notice import from a local JSON/XML file
- [x] Live TED search ranked against a profile, with early signals
      (prior information notices); profile builder from a company
      description
- [ ] TED notice fetch by publication number (network)
- [x] Deadline countdown and clarification-question deadline tracking
- [x] Company profile matching: six-dimension fit scoring against a
      stored profile (products, CPV, countries, exclusions)
- [x] Award history: repeat-winner detection and re-tender window
- [x] Bid board pack: sourced one-document pack for the bid/no-bid meeting
- [x] Weekly tender sweep recipe for Grok Bot users: watch sources,
      qualify new notices with BidCheck, deliver a ranked shortlist
      (docs/grok-bot.md, SKILL.md, examples/grok_bot_prompts.md)
- [x] Zero-setup demo (`bidcheck demo`), segment profile packs,
      MCP server for agent hosts, 26-case eval set
- [x] Live demo page (docs/), BidCheck Weekly report generator,
      agent-team recipe (Scout/Analyst/Red Team/Coach), calendar
      export (.ics), why-not feedback register, keyword-baseline
      benchmark
- [x] Beyond defence (v0.7.0): construction, healthcare, energy,
      IT, transport and environmental segment packs, profile-builder
      dictionary, demo quick-pick chips, 26-case eval set
- [ ] OCR path for scanned PDFs

## Status and honesty note

Early, small, and real: the offline engine is heuristic and will miss
requirements hidden in prose; the Grok engine is the serious path for real
documents. Scoring is deterministic keyword/CPV matching against your
profile, not a model of win probability. The sample tender, profile and
award history are fictional. No real tender, buyer, or bid data is
included in this repository.

## License

MIT. See [LICENSE](LICENSE).

## About the builder

BidCheck is the open-source core of **[Pursignia](https://pursignia.com)**, a tender and bid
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
