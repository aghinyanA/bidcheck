# Copy-paste prompts for your Grok Bot

Prompts a tender-watch bot owner can hand their bot, assuming the bot
can read files and run the BidCheck CLI (see `docs/grok-bot.md` and
`SKILL.md`). Replace the bracketed parts with your profile, folders,
and sources. The safety rules in `SKILL.md` apply to every prompt:
never submit, never contact the buyer, verdict is not a prediction.

## 1. Qualify this tender

> Qualify the tender in [file] with BidCheck against
> [profile.json] and [awards.json]. Give me the verdict and score
> first, then the product it touches, the route to market, days to the
> submission and clarification deadlines, the top three red flags, and
> the go/no-go questions. If a field is not in the document, say "not
> found" rather than estimating it. Do not contact the buyer.

## 2. Weekly sweep

> Every Monday, collect new tender notices from [TED saved searches /
> national portals / sources] into [inbox folder]. Run BidCheck on each
> new notice with [profile.json] and [awards.json], JSON output, one
> file per notice. Then send me a ranked shortlist in three lists:
> QUALIFY with a board pack for each, HOLD with the open questions that
> would settle it, and DECLINE with one line each saying why. Rank by
> score, but always show the reason next to the number. Append every
> verdict to [register file] with the date, buyer, reference, verdict,
> score, and reason. Nothing is submitted and nobody is contacted;
> this is analysis for our bid board.

## 3. Board pack for Friday

> The bid board meets Friday on [tender file]. Run BidCheck with
> --board-pack against [profile.json] and [awards.json] and give me the
> pack as one document. Check the clarification deadline first: if it
> falls before Friday, tell me today and draft the clarification
> questions for me to send through the buyer's portal. Flag any
> clearance or export terms as questions for our advisors, do not
> conclude on them.

## 4. Who keeps winning this buyer?

> Using [awards.json], tell me who has won [buyer]'s similar tenders,
> whether there is a repeat winner, what values were published (treat
> values under 100 as not published), and when the current contract
> likely comes back. Then qualify the new notice in [file] with
> BidCheck and tell me whether the competitive read changes the
> verdict. If the awards file has nothing for this buyer, say so
> plainly instead of guessing an incumbent.

## 5. Decline reasons register

> Show me everything we declined this quarter from [register file],
> grouped by reason: exclusion hits, country outside our markets, no
> product fit, eligibility burden, deadline too close, entrenched
> incumbent. For each group, count the tenders and name the buyers.
> Flag any decline where the score was capped by an exclusion keyword,
> so I can check our exclusion list is still what we intend. Do not
> re-open any declined tender; this is a review of the filter, not a
> second bid decision.

## 6. Set up my profile

> Help me create a BidCheck profile at [profile.json]. Ask me for our
> products and the phrases buyers use for them, our CPV codes, the
> countries we bid in, and the work we never take (exclusions). Write
> the JSON, then test it by qualifying [sample or recent tender file]
> and show me the verdict and the per-dimension rationales. If a
> keyword looks too broad or too narrow, say so before we keep it.

## 7. Build my profile and find matching tenders

> Here is my company description: [paste description]. Our products
> are [product list]. We sell in [countries]. Build my BidCheck
> profile with `bidcheck profile build`, show me what was inferred
> and what I should check, and wait for my corrections. Then run
> `bidcheck search --profile profile.json --days 30 --early-signals`
> and give me the ranked shortlist: QUALIFY and HOLD tenders with
> deadlines and TED links, DECLINE in one line each with the reason,
> and the early signals (planned purchases) separately with how I
> could position before each notice lands. Do not contact any buyer;
> this is analysis for our bid board. Repeat the search weekly and
> only show me new notices since last time.
