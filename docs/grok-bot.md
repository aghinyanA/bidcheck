# BidCheck for Grok Bot users

**Add BidCheck to your Grok Bot: it watches for projects matching your products and tells you the best way to win each one.**

BidCheck is a small, zero-dependency CLI that turns a tender document
into a bid/no-bid qualification checklist, a scored fit assessment
against your company profile, and a sourced pack for the bid board.
It was built to be picked up by other people's agents: if your Grok Bot
(or any agent that can read files and run a command) can save a tender
notice to disk, it can run BidCheck on it and bring you back a verdict
with reasons, instead of a summary you have to re-check line by line.

This page is a set of recipes and prompts, not a description of Grok
Bot itself. Adapt the wording to however your bot takes instructions,
schedules recurring work, and delivers files. Copy-paste prompts are in
[`examples/grok_bot_prompts.md`](../examples/grok_bot_prompts.md); the
agent-facing skill definition is [`SKILL.md`](../SKILL.md) in the repo
root, and the machine-readable output is documented in
[`docs/json-schema.md`](json-schema.md).

## Who this is for

- **Any supplier selling to governments and public buyers in
  Europe** - construction, healthcare, energy, IT, transport,
  environmental services - who receives more tender notices than
  senior people can read, and needs a defensible qualify / hold /
  decline call on each one. TED covers all sectors above the EU
  thresholds; BidCheck was born in defence, where qualification is
  hardest, and defence remains the flagship segment.
- **Bid managers** who want the first hour of every bid decision (the
  re-reading) done before the meeting, with deadlines, eligibility,
  mandatory documents, red flags and go/no-go questions already listed.
- **Grok Bot builders** who want a ready-made qualification step for a
  tender-watch agent: deterministic scoring, stable JSON out, and hard
  safety rules (never submit, never contact the buyer) already written
  into the skill.

## The user journey: describe, build, search

Onboarding is three steps, and your bot can run all of them:

1. **Describe.** The user pastes a company description and product
   list: "Here is my company description... build my profile and find
   matching tenders and early signals."
2. **Build.** The bot runs `bidcheck profile build` and shows the
   draft profile plus the inferred/check lists. The user corrects
   keywords, countries and exclusions before anything searches.
3. **Search and win.** The bot runs `bidcheck search
   --early-signals` weekly and delivers the ranked shortlist:
   QUALIFY/HOLD/DECLINE tenders with deadlines and TED links, plus
   planned purchases (prior information notices) to position for
   before the notice lands. Each QUALIFY match carries a win guide:
   best route to win, positioning from the evaluation weights,
   incumbent counter-strategy, clarification questions, teaming
   gaps, evidence checklist, backward timeline, walk-away triggers.
   That guide is the answer to "a project matches us - now what is
   the best way to win it, with everything we need to know?"

```bash
bidcheck profile build \
  --description "We build EO/IR cameras and searchlights for coast guards in Sweden and Norway. We do not sell weapons." \
  --products "EO/IR cameras, searchlights" --out profile.json
bidcheck search --profile profile.json --days 30 --limit 20 --early-signals
bidcheck search --profile profile.json --json -o shortlist.json
```

Profile building is offline and deterministic by default; exclusions
come only from explicit statements, countries default to the EU/EEA
with a note, and CPV codes are segment divisions to trim. `--grok`
enriches keywords/CPV via the Grok API when a key is set. Search is
the one live-network step (public TED Search API, no key, slow);
failures are reported plainly, never filled in.

## Set up your profile in five minutes

BidCheck scores fit against a small JSON file you own. Build it from
a description as above, start from a segment pack in `profiles/`, or
copy `examples/sample_profile.json` and replace the fictional contents:

```json
{
  "company": "Your Company AS",
  "products": [
    {
      "name": "Harbour lighting maintenance",
      "keywords": ["harbour lighting", "lighting maintenance", "quay lighting"]
    },
    {
      "name": "Coastal sensor systems",
      "keywords": ["coastal sensor", "harbour surveillance", "vessel detection"]
    }
  ],
  "cpv_codes": ["50232100", "34993000"],
  "countries": ["NO", "SE", "DK", "FI"],
  "exclusions": ["weapon", "ammunition", "explosives"]
}
```

- **products**: what you sell, with the phrases buyers actually use in
  notices. Five to ten keywords per product is plenty.
- **cpv_codes**: the classification codes your tenders carry. Exact
  matches score highest; same-group matches still count.
- **countries**: markets you will bid in (ISO codes or names).
- **exclusions**: words for work you never take. A match caps the total
  score at 25, whatever the fit. Decide these in advance, in writing.

Optionally keep an awards file (copy `examples/sample_awards.json`):
buyer, winner, title, award date, value, duration, taken from published
award notices. That is what lets BidCheck say who keeps winning a
buyer's tenders and when the current contract likely comes back.

## How your bot calls BidCheck

Three engines, one output shape:

```bash
# 1. Offline: deterministic, no key, no network. Good for well-structured
#    documents, demos, and anywhere you want reproducible results.
bidcheck tender.md --offline --profile profile.json --awards awards.json

# 2. Grok API engine: for messy real-world tenders. Needs XAI_API_KEY in
#    the environment; BidCheck never writes the key to disk.
bidcheck tender.pdf --grok --profile profile.json

# 3. TED import: a notice saved locally as JSON (Search API style) or
#    XML (eForms UBL). Auto-detected by extension; no network calls.
bidcheck notice.json --profile profile.json
```

For agent pipelines, ask for JSON and read the verdict fields:

```bash
bidcheck notice.json --profile profile.json --awards awards.json \
  --format json -o qualification.json
```

The keys your bot will care about most: `assessment.verdict`
(`QUALIFY` / `HOLD` / `DECLINE`), `assessment.total_score`,
`days_to_deadline`, `days_to_clarification_deadline`,
`risks_red_flags`, `go_no_go_questions`, and, when awards are supplied,
`award_history.repeat_winner` and `award_history.retender_window`.
Full schema: [`docs/json-schema.md`](json-schema.md).

For the meeting, ask for the board pack instead of the checklist:

```bash
bidcheck tender.md --offline --profile profile.json \
  --awards awards.json --board-pack -o board-pack.md
```

## Recipe: the weekly tender sweep

The workflow BidCheck was designed for. One pass a week, a ranked
shortlist out, and a decline register so nothing disappears silently.

1. **Watch.** `bidcheck search --profile profile.json --days 7
   --early-signals --json` pulls the week's TED contract notices and
   planned purchases matching the profile, already ranked. Add
   national portals and framework call-offs by saving those notices
   as files (`.md`, `.txt`, text-based `.pdf`, TED `.json`/`.xml`)
   and qualifying them in step 2.
2. **Qualify.** For each new notice, the bot runs BidCheck with your
   profile and awards file, JSON format, one output file per notice.
3. **Rank.** Sort by `assessment.total_score`, but surface the reason,
   not just the number: verdict, product touched, route to market
   (direct / through platform builder / through integrator), days to deadline, and any
   repeat-winner signal.
4. **Shortlist.** Deliver three lists: QUALIFY (with board packs),
   HOLD (with the open questions that would settle it), DECLINE (one
   line each, with the reason). The decline list matters: it is how the
   team sees the filter working instead of trusting a score.
5. **Register.** Append every verdict to a running register (a markdown
   table or spreadsheet is fine). Over a quarter, that register is your
   evidence for where senior bid time actually goes.

A prompt that sets this up is in
[`examples/grok_bot_prompts.md`](../examples/grok_bot_prompts.md)
("Weekly sweep"). If your bot supports scheduled runs, weekly on a
Monday morning matches how most bid boards already work; if not, run
the same prompt by hand. Either way the qualification step is identical
because the scoring is deterministic.

## Recipe: one tender, one board pack

When a single tender lands and the bid board meets Friday, the bot runs
`--board-pack` and delivers one document: opportunity summary; fit and
route to market; questions for the tender documents; competitive read;
timing; open questions for review. Every claim carries its source
(extraction field, document line, profile, awards file), and anything
BidCheck could not find is labelled not found, never filled in. That
last part is deliberate: in bid qualification, a hallucinated deadline
is worse than no deadline.

## Safety rules your bot inherits

These are written into [`SKILL.md`](../SKILL.md) so they travel with
the tool:

- **Never submit a bid.** BidCheck prepares analysis. Submission stays
  with your team, on the buyer's own portal.
- **Never contact the buyer.** Clarification questions are drafted for
  a human to send through the official channel, before the
  clarification deadline BidCheck counts down to.
- **Clearance, export, ITAR and dual-use terms are flagged as
  questions**, never concluded by the tool or the bot.
- **The verdict is not a prediction of award.** It scores fit against
  your profile and the friction in the way. The bid/no-bid call, and
  the reasoning recorded for it, stay human.
- **Missing means missing.** Fields not in the document come back null
  and turn into explicit questions. Your bot should report them as
  unknown, not estimate them.

## Agent team, weekly report, feedback

- Run BidCheck as a four-role team (Scout, Analyst, Red Team,
  Coach): [agent-team.md](agent-team.md), prompts in
  [`examples/agent_team_prompts.md`](../examples/agent_team_prompts.md).
- `bidcheck weekly --profile profile.json --out reports/
  --ics deadlines.ics` generates the dated BidCheck Weekly report
  plus deadline calendar events (reminders 7 days and 48 hours).
- Disagree with a decline? `bidcheck feedback --register
  register.json --ref <ref> --disagree --reason "..."
  --keywords "..." --profile profile.json` records the reason and
  adjusts keyword weights in the profile copy.
- Live demo page: [`site/`](../site/) (placeholder
  https://aghinyana.github.io/bidcheck/ once GitHub Pages is
  enabled). Benchmark vs keyword alerts: [benchmark.md](benchmark.md).

## Honest limits

The offline engine is heuristic and will miss requirements buried in
prose; the Grok engine is the serious path for real documents. Scoring
is deterministic keyword/CPV matching against your profile, not a model
of win probability. Award history is only as good as the awards file
you maintain. The bundled sample tender, profile and awards are
fictional; no real tender, buyer, or bid data ships in this repo.
