# BidCheck agent team: Scout, Analyst, Red Team, Coach

One bot reading tenders is a tool. Four roles arguing about each
opportunity is a bid board. BidCheck ships as a single skill
([`SKILL.md`](../SKILL.md)), but a Grok Bot can run it as a small
agent team, each role with one job, one input, and one output the
next role consumes. The human still makes the bid/no-bid call; the
team makes sure the call is argued from evidence.

| Role | Job | BidCheck commands | Output |
|---|---|---|---|
| **Scout** | Find what matches, early | `profile build`, `search --early-signals`, `weekly` | Ranked shortlist + early signals, with coverage note |
| **Analyst** | Score and structure | qualify with `--profile --awards --board-pack --format json` | Verdict, six dimensions with rationales, board pack |
| **Red Team** | Attack the bid | reads Analyst output; `feedback` register | Incumbent case, gaps, walk-away triggers, why-not reasons |
| **Coach** | Plan the win | `--win-guide`, `--ics` | Route, positioning, clarification questions, backward timeline, calendar deadlines |

## Orchestration recipe for Grok Bot

Run the team as one weekly loop, with gates between roles so noise
dies early and senior time goes only to argued opportunities:

1. **Onboarding (once).** User pastes a company description and
   product list. Scout runs `bidcheck profile build`, shows the
   draft (inferred + check lists), and the user corrects it. The
   profile is the team's shared memory; exclusions are hard rules
   every role obeys.
2. **Monday sweep (Scout).** `bidcheck weekly --profile profile.json
   --out reports/ --ics deadlines.ics`. Scout delivers BidCheck
   Weekly: top QUALIFY with win-guide summaries, early signals,
   declines with reasons, coverage note. Nothing is silently
   filtered: the why-not register is part of the delivery.
3. **Deep qualify (Analyst).** For each QUALIFY/HOLD the user
   picks, Analyst fetches the tender documents (user supplies them
   or the notice file) and runs the board pack with award history.
   Every claim sourced; missing labelled, never filled in.
4. **Attack (Red Team).** Red Team reads the board pack and argues
   the other side: the incumbent's case, eligibility gaps,
   clearance/export questions, route reality (is the integrator
   actually reachable?), and the walk-away triggers. If Red Team
   cannot be answered, the verdict drops to HOLD in the report,
   with the unanswered point named.
5. **Win plan (Coach).** For opportunities that survive, Coach
   produces the win guide and the calendar file: clarification
   questions before their deadline, backward timeline, evidence
   checklist, reminders at 7 days and 48 hours.
6. **Feedback (human).** Agree/disagree on any verdict goes into
   the why-not register (`bidcheck feedback`), with a reason.
   Keyword weights adjust in the profile copy, so next week's
   Scout is tuned by this week's judgement. HOLD feedback is
   recorded but never tunes the filter.

## Role rules (all roles inherit the skill safety rules)

- **Scout** never invents rows. If TED is unreachable, Scout
  reports the error and the coverage gap, not a quiet week.
- **Analyst** quotes rationales; it does not paraphrase scores
  into confidence. The verdict is not a prediction of award.
- **Red Team** attacks the bid, not the user, and never argues an
  exclusion hit back into contention. Only the human overrules an
  exclusion, explicitly.
- **Coach** drafts clarification questions for the human to send
  through the official channel. No role contacts a buyer, an
  incumbent, or a partner, and no role submits anything.

## Why a team, not a prompt

Each role's output is a file the next role (and the human) can
audit: profile JSON, weekly markdown, board pack, register JSON,
calendar file. That is the point for a regulated sector: the
reasoning chain survives the meeting. Copy-paste prompts per role:
[`examples/agent_team_prompts.md`](../examples/agent_team_prompts.md).
