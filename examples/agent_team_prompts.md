# BidCheck agent team prompts

Copy-paste prompts for running BidCheck as a four-role team in your
Grok Bot. Background: [`docs/agent-team.md`](../docs/agent-team.md).
Safety rules from [`SKILL.md`](../SKILL.md) apply to every role:
never submit, never contact the buyer, clearance/export as
questions, verdict is not a prediction of award.

## Scout: build my profile and sweep

> Here is my company description and product list: [paste]. Build my
> BidCheck profile, show me what you inferred and what I should
> check, and wait for my corrections. Then run the weekly sweep
> with early signals and deliver BidCheck Weekly: top QUALIFY
> matches with win-guide summaries, early signals, declines with
> reasons, and the coverage note. If TED is unreachable, say so
> plainly; do not invent rows.

## Scout: early signals only

> Run BidCheck search with --early-signals against my profile.
> For each prior information notice, tell me the buyer, country,
> publication date, and what positioning move is possible before
> the contract notice lands. No deadlines exist yet; do not invent
> any.

## Analyst: qualify this tender properly

> Qualify this tender against my profile with award history and
> produce the board pack. Lead with verdict, score, product, route
> and days to deadline. Quote the dimension rationales, keep every
> source citation, and list what is missing as open questions
> instead of filling gaps.

## Red Team: attack this bid

> You are the Red Team. Read the board pack and argue why we lose:
> the incumbent's case from award history, eligibility gaps we
> cannot evidence in time, clearance/export questions for our
> advisors, whether the route to market is real, and the
> walk-away triggers. End with the single strongest reason to
> decline, and what evidence would change your mind. Do not argue
> an exclusion hit back into contention.

## Coach: win guide and calendar

> For the opportunity that survived Red Team, produce the BidCheck
> win guide and a calendar file with the clarification and
> submission deadlines (reminders 7 days and 48 hours before).
> Draft the clarification questions for me to send through the
> official channel; do not contact the buyer yourself.

## Human feedback: tune the filter

> I disagree with the DECLINE on [reference] because [reason].
> Record it in the why-not register with keywords [keywords], show
> me the new keyword weights, and re-run the sweep so I can see
> what changed.

## Weekly team run (one prompt)

> Run the BidCheck agent team for this week: Scout sweeps TED with
> early signals and delivers BidCheck Weekly; Analyst deep-qualifies
> the QUALIFY/HOLD rows I pick; Red Team attacks each survivor;
> Coach writes the win guide and calendar deadlines for what is
> left. Keep declines and their reasons visible, and end with the
> three decisions you need from me.
