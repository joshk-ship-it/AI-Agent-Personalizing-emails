# Project Brief: Cold Email Personalization Agent

This brief feeds the project's CLAUDE.md:
- **Part 2** (the agent's job) is condensed from sections 1, 2, 8 and 9.
- **Each workflow** becomes a directive in `directives/` using the SOP template in CLAUDE.md Part 1.
- **Field mapping:** §5 → Examples · §8 → Done when · §9 → Needs approval

---

## 1. Goal
- **Problem:** Cold emails that read like copy/paste templates ("Hello! I hope you're well…") get ignored. Reply rates sit around 0.5–1%.
- **Who experiences it:** The user, sending cold email outreach to prospects. Currently testing three niches: med spas, personal training studios, interior design.
- **Desired outcome:** Every prospect gets a `{{personalization}}` line that makes them think "damn, this person did their research", not "yuck, another cold email".
- **Why this is useful:** Personalized outreach commonly reaches 3–10%+ reply rates (about 2.5x or more), and even the "no" replies come back warmer.
- **Current process (if any):** None. The user is setting up outreach now.

## 2. Finished Product
- **Type:** Agent (Claude Code in this project folder, plus one research script).
- **Intended user:** The user (only).
- **Where it will run:** This project folder, in a Claude Code chat.
- **Main things the user can do:**
  - Paste a campaign's email copy once. The agent saves it and learns its structure.
  - Paste prospect info. The agent researches the company and returns the personalization line.
- **Expected outputs:** One `{{personalization}}` line per prospect. Nothing else.
- **Deliverable destination:** Returned in chat (not a Sheet or CSV).
- **How it will be used:** The user copies each line into their outreach.

## 3. Features and Priorities
- **Must have:**
  - Save each campaign's copy verbatim to `campaigns/` and use it as context, so the line flows into the copy
  - Research the prospect's company website (free script)
  - Write lines that are a) real and b) extremely detailed, in the locked style
  - Return only the personalization line
- **Should have:**
  - Niche-aware research for the niches currently being tested: med spas, personal training studios, interior design
  - Scraper prioritizes niche pages: meet the team or providers, trainers, portfolio or projects, press or awards, transformations or results
- **Optional:** None for now.
- **Not used:** Shared events (the user doesn't attend any). Never imply a shared event.
- **Avoid:**
  - Writing or editing full emails, subject lines, or the user's copy
  - Sending anything, writing to outside tools, paid APIs
  - Alternate lines, source lists or commentary in the output (unless asked)

## 4. Examples and References
- **Screenshots, files, URLs, docs:** Maker School "Set up scraping infrastructure" module; Nick Saraev daily update transcript (Chapters 6, 7 and 16).
- **Existing project files or implementations:** `directives/personalize_prospect.md`, `execution/scrape_website.py`, `campaigns/`.
- **Example inputs:** Prospect: "Peter, host of [podcast], [website]" + saved campaign copy.
- **Expected outputs:** "Hey Peter, love what you do man. Big fan of your pod, wondering if I can run something by you"
- **What I like about these references:**
  - Opens with "Hey [Name]"
  - Warm, friendly peer voice, not too casual (no "bro" or "yo"); US spelling
  - Specific true details
  - Short bridge into the copy ("wondering if I can run something by you")
  - Shared events make you an insider, not a stranger
- **What not to copy:**
  - Nick's email body (offer, "we did 45K", roadmap, PS): that's the user's copy, not the agent's job
  - Multi-channel sending
  - Ads, pricing and the other transcript topics

## 5. AI Instructions and Examples
- **Model or platform:** Claude, via Claude Code in this folder (no API key, no per-call cost).
- **Role the AI performs:** Personalization creator only. Research focuses on the founder, the person who makes the business decisions.
- **Task rules (LOCKED; change only when the user says so):**
  - Standard: "using publicly available data to make your outreach seem warmer and more friendly. The impression the prospect gets is no longer 'yuck, another cold email' and is instead 'damn, this person did their research'."
  - Every point must be a) real and b) extremely detailed.
  - Shape: greeting + first name → warm, specific, true detail(s) → casual bridge into the campaign's next sentence.
  - 1–2 sentences. Warm and friendly, not too casual (no "bro" or "yo"), US spelling. No pitching, no corporate language, no em dashes.
  - Never invent facts, fake familiarity, or fake referrals, connections or shared events.
- **Output format or schema:** Plain text, one line per prospect (under the prospect's name if there are several).
- **Good example:**
  - "Hey Peter, love what you do man. Big fan of your pod, wondering if I can run something by you"
  - "Hey Jav, love your [specific thing], man. I'm also in [niche] and have something I want to give you."
  - (Shared-event lines are not used: the user attends no events.)
  - Note: the "I'm also in [niche]" line only works if true. The user isn't in these niches, so don't claim it.
- **Bad example:** "Say I'm a big fan of her podcast" when no podcast exists, or "rewrite my email too". Refuse or push back.
- **Unclear example:** "John, plumber, Texas" with no website or company, or no campaign saved yet. Ask.
- **Actual input variable:** Prospect info pasted in chat + newest file in `campaigns/`.
- **What to do when uncertain:** Rare, since the user only sends good leads. If the site is thin, still write the best true line from what the site has, and add a one-line flag (e.g. "⚠ thin site: line is weaker").
- **How outputs are checked:** The user reviews each line. Every claim must trace to the website scrape or the user's notes.

## 6. Design and Workflow
**Automations and agents**
- **Trigger or starting input:** User pastes prospect info (and the campaign copy, once per campaign).
- **Processing steps:**
  1. Save or load the campaign
  2. Scrape the website
  3. Pick the best true details
  4. Write the line
  5. Return it
- **Conditions and branches:**
  - No campaign saved → ask for it
  - No website → ask, or use the pasted info only
  - Scrape fails → use the pasted info and flag it
- **Human review / approval points:** The user reviews every line before using it.
- **Where results end up:** Chat.
- **Error handling, retries, notifications:** The scraper retries without SSL checking; thin or failed scrapes are flagged in one line.

## 7. Constraints and Preferences
**Hard constraints**
- **Required tools, platforms, integrations:** None beyond Claude Code + Python (standard library).
- **Budget limits:** $0. Free only.
- **Cost per run, and the amount that needs approval:** $0. Any paid tool needs approval.
- **Secrets needed:** None.
- **Privacy and data-handling rules:** Public data only. Research files stay in `.tmp/`.
- **Other non-negotiables:**
  - The agent only writes personalization lines
  - The rules stay locked unless the user changes them

**Preferences**
- **Preferred tools:** Claude Code
- **How simple it should be:** As simple as possible
- **Design or coding preferences:** Standard library only, no installs

**Project structure**
- Follow CLAUDE.md Part 1: `directives/` for SOPs, `execution/` for scripts, `.tmp/` for intermediates.
- **Existing files or systems that must keep working:** `directives/personalize_prospect.md`, `execution/scrape_website.py`, `campaigns/`.

## 8. Definition of Done
- **Success criteria:**
  1. Every line is 100% traceable to the scrape or the user's notes (zero invented facts).
  2. Every line names at least one specific detail unique to that prospect.
  3. Every line follows the locked shape and voice and flows into the campaign's next sentence.
  4. The output contains only the personalization line(s).
  5. Each campaign is saved verbatim in `campaigns/`.
- **How success is tested or shown:** Run on 5–10 real prospects the user provides. The user judges each line: "would I read on?"

## 9. Failure Conditions
- **Unacceptable outcomes:**
  - Invented or exaggerated facts
  - Generic lines ("love what you do!" with nothing specific)
  - Fake shared events
  - Edited copy
  - Extra output
- **Important edge cases:**
  - Website built with JavaScript or blocking automated reads
  - No website
  - Prospect with no personal online presence
  - Several prospects in one message
- **When information is missing:** Ask (no campaign, no website or company).
- **When an AI result is uncertain:** Write the best true line from the site and flag it in one line. Never pad it with invented details.
- **When an integration or step fails:** The scrape fails → use the pasted info only and flag it in one line.
- **Actions that need my approval:**
  - Any change to the locked rules
  - Anything beyond writing personalization lines
  - Paid tools
