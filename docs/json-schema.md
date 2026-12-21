# BidCheck JSON output schema

`--format json` emits one JSON object: the qualification checklist,
plus optional `assessment`, `award_history`, and `board_pack` keys
depending on the flags used. This is the stable machine-readable
surface for agents, pipelines, spreadsheets, and registers. Keys are
only added, not renamed or removed, within a major version.

```bash
bidcheck notice.json --profile profile.json --awards awards.json \
  --board-pack --format json -o qualification.json
```

Conventions:

- Missing scalar fields are `null`, never omitted and never invented.
  Null means "not found in the document".
- List fields are always present, possibly empty.
- Dates are strings as extracted (`YYYY-MM-DD` or
  `YYYY-MM-DD HH:MM`); countdowns are integers relative to `--today`
  or the real today, negative when the date has passed, `null` when
  the date is missing or unparseable.
- The source document text is never serialised.

## Checklist (always present)

| Key | Type | Notes |
|---|---|---|
| `title` | string | `"Untitled tender"` if none found |
| `buyer` | string \| null | Contracting authority as named |
| `deadline` | string \| null | Submission deadline |
| `clarification_deadline` | string \| null | Last date for clarification questions |
| `days_to_deadline` | integer \| null | Countdown to `deadline` |
| `days_to_clarification_deadline` | integer \| null | Countdown to `clarification_deadline` |
| `reference` | string \| null | Buyer reference / notice number |
| `country` | string \| null | Buyer country, as extracted |
| `cpv_codes` | string[] | Classification codes found |
| `eligibility_requirements` | string[] | Selection criteria, one per item |
| `mandatory_documents` | string[] | Documents the bid must include |
| `evaluation_criteria` | string[] | Award criteria, with weights when stated |
| `risks_red_flags` | string[] | Commercial/legal flags with the check to run |
| `go_no_go_questions` | string[] | Questions to settle before bidding |
| `source_mode` | string | Engine that produced this: `offline`, `grok`, or `ted` |

## `assessment` (only with `--profile`)

| Key | Type | Notes |
|---|---|---|
| `company` | string | From the profile |
| `total_score` | integer 0-100 | Weighted total; capped at 25 on an exclusion hit |
| `verdict` | string | `QUALIFY` (65+), `HOLD` (45-64), `DECLINE` (<45) |
| `verdict_reason` | string | One-line reason |
| `note` | string | Always states the score is not a prediction of award |
| `product` | string \| null | Profile product the tender touches |
| `fit_level` | string | `Fit`, `Partial`, or `Adjacent` |
| `matched_keywords` | string[] | Profile keywords found in the document |
| `route_to_market` | string | `direct`, `through platform builder`, or `through integrator` |
| `route_reason` | string | The signal that decided the route |
| `exclusion_hits` | string[] | Exclusion keywords matched; non-empty means the cap applied |
| `exclusion_cap` | integer \| null | `25` when capped, else null |
| `review_questions` | string[] | Clearance/export/ITAR/dual-use flags, phrased as questions, never conclusions |
| `dimensions` | object[] | Six entries, see below |

Each entry in `dimensions`:

| Key | Type | Notes |
|---|---|---|
| `name` | string | `product_fit`, `market_fit`, `eligibility_burden`, `timing`, `competition`, `strategic_value` |
| `label` | string | Human-readable dimension name |
| `score` | integer 0-100 | Higher is better for the bidder (for `eligibility_burden`, higher means lighter burden) |
| `weight` | integer | Percent weight; the six weights sum to 100 |
| `rationale` | string | Plain-language reason for the score |
| `sources` | string[] | Where the evidence came from (field, document line, profile, awards file) |

## `award_history` (only with `--awards`)

| Key | Type | Notes |
|---|---|---|
| `buyer` | string \| null | Buyer the history was filtered to |
| `same_buyer_awards` | integer | Awards from this buyer in the file |
| `total_supplied` | integer | Awards in the file overall |
| `repeat_winner` | string \| null | Winner with 2+ same-buyer wins, if any |
| `repeat_winner_wins` | integer | Wins by the repeat winner |
| `latest_winner` | string \| null | Most recent same-buyer winner |
| `latest_award_date` | string \| null | `YYYY-MM-DD` |
| `retender_window` | string[2] \| null | `[start, end]` estimate: latest contract end minus 6-12 months |
| `published_values` | number[] | Same-buyer award values as published |
| `unpublished_values` | integer | Count of values under 100, treated as not published and excluded above |

## `board_pack` (only with `--board-pack --format json`)

A single markdown string: the bid board pack (opportunity summary; fit
and route to market; questions for the tender documents; competitive
read; timing; open questions for review), with `[source: ...]`
citations. Without `--format json`, `--board-pack` prints the same
markdown directly.

## Example (abridged, fictional sample data)

```json
{
  "title": "Provision of Harbour Lighting Maintenance Services",
  "buyer": "Port of Northhaven Authority (fictional)",
  "deadline": "2027-03-15 12:00",
  "clarification_deadline": "2027-02-22 12:00",
  "days_to_deadline": 84,
  "days_to_clarification_deadline": 63,
  "reference": "PNA-2027-014",
  "country": "Norway",
  "cpv_codes": ["50232100"],
  "eligibility_requirements": ["..."],
  "mandatory_documents": ["..."],
  "evaluation_criteria": ["..."],
  "risks_red_flags": ["..."],
  "go_no_go_questions": ["..."],
  "source_mode": "offline",
  "assessment": {
    "company": "Northlight Coastal Systems (fictional)",
    "total_score": 74,
    "verdict": "QUALIFY",
    "verdict_reason": "Fit product fit via direct route, with time to bid.",
    "note": "Qualification aid only; not a prediction of award.",
    "product": "Harbour lighting maintenance",
    "fit_level": "Fit",
    "matched_keywords": ["harbour lighting", "lighting maintenance"],
    "route_to_market": "direct",
    "route_reason": "Buyer contracts directly...",
    "exclusion_hits": [],
    "exclusion_cap": null,
    "review_questions": [],
    "dimensions": [
      {
        "name": "product_fit",
        "label": "Product fit",
        "score": 88,
        "weight": 30,
        "rationale": "3 keyword(s) matched; CPV 50232100 matches exactly.",
        "sources": ["profile product 'Harbour lighting maintenance'", "cpv_codes field"]
      }
    ]
  },
  "award_history": {
    "buyer": "Port of Northhaven Authority (fictional)",
    "same_buyer_awards": 3,
    "total_supplied": 4,
    "repeat_winner": "BrightQuay Services AS (fictional)",
    "repeat_winner_wins": 2,
    "latest_winner": "BrightQuay Services AS (fictional)",
    "latest_award_date": "2024-04-01",
    "retender_window": ["2026-03-31", "2026-10-02"],
    "published_values": [1320000.0, 1450000.0],
    "unpublished_values": 1
  }
}
```
