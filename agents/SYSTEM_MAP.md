# SYSTEM MAP: what Omar's system is and does today (read before proposing anything)

Every team gets this file. If an idea is already listed here as something that exists, it is NOT an upgrade: drop it.
"Exists" means built and running. Upgrades must build on top of what exists, never re-pitch it.
Last updated: 2026-12-13 (by Claude, from the real setup and the first Sunday reports). Omar or Claude update it when something ships.

## STATUS BOARD
| Part | Status |
|---|---|
| TikTok (Omar's own page) | LIVE |
| Bounce Theory (YouTube) | LIVE, fully automatic on the server |
| Ambient Escape (YouTube) | LIVE, fully automatic on the server |
| WANTED LEVEL (GTA 6 clips, YouTube Shorts) | LIVE since Nov 18 2026, automatic on the server |
| LinkedAI (Chrome extension) | LIVE, selling |
| Growth Architect | PAUSED: under full rebuild by Omar. No team runs, no ideas, no upgrades, no leads, no mentions. |
| Fight & Court (NBA + UFC research) | LIVE on the server, research only |
| Trading Desk | LIVE, PAPER money only (Alpaca paper), 1-week test |
| Research Department (study desks) | LIVE since Dec 6 2026: weekly reports every Sunday by 9 AM, first Dec 13 |
| Roblox sky obby | Built by Omar in Roblox Studio with Claude Code. Not run by agents. |
| SATR (Shopify Quran covers) | SHUT DOWN: Omar doesn't run it anymore. Never mention it. |
| NFC tags, TikTok effects | Side projects, not active. Don't pitch upgrades for them. |

## THE MACHINE (where everything runs)
- **Oracle Cloud server "openclaw"** (Always Free A1: 2 CPU, 12 GB RAM, Ubuntu 24.04, Toronto). Runs everything below by cron (`scripts/server/crontab.txt`). Laptop can be off.
- **Brains: Google Gemini API, FREE tier only.** Zero Claude in daily operation (Claude is only used by Omar to build). Separate Gemini keys/projects per area so one running out doesn't stop the others: shared, VIDEO, YOUTUBE, TIKTOK, FIGHT, TRADING, WANTED, AMBIENT, BOUNCE, GROWTH, LINKEDIN (LinkedAI team), RND (R&D Lab), OPPS, REPOS, PROMO, RD_TIKTOK, RD_BOUNCE, RD_AMBIENT, RD_LINKEDAI (Research Department desks).
- **Quota guard (exists since Nov 30 2026):** `gemini.py` counts every call per real key per quota day (3 AM Toronto) in `~/logs/gemini_usage.json`, skips any model that said "out of daily quota" for the rest of the day (no more walking the whole model list twice), and logs the key actually used in `~/logs/quota.log`. Research chunks use Flash-Lite first (much bigger free daily quota than Flash). Gemini calls per key today are on the Schedule tab. `agents/gemini/gemini.py` falls back across Flash models on 429/503 and demotes models that hit quota; non-text models (tts, image, live, etc.) are filtered out; broken JSON is repaired.
- **Agent HQ site:** GitHub Pages from repo `omarjaradat2006-sudo/agent-hq`. Each team writes `data/<team>/state.json`; the server runs `run_team.sh` (team.py -> apply_patch.py -> git push). Omar's Approve / Skip / I did it buttons commit straight to the repo. Done loop: pending -> approved / skipped -> done.
- **Private repo `bounce-engine`:** video engine, render and upload code (server has a deploy key).
- **Known weak spots (good places for SYSTEM upgrades):** Gemini free-tier quota and 429s, web-search quota (smaller than normal calls), a single server with no alerting when a job fails, git push races between jobs, logs only in `~/logs` on the server (Omar has to SSH to see them), no ntfy/phone alert yet for failures, render time on 2 ARM CPUs, disk space from renders.
- Omar can't SSH on his own easily; anything needing the server must be one pasted command at a time.

## TEAMS ON THE SERVER (Gemini, cron)
- **TikTok team** daily 9:41 AM: performance review (Mon/Wed/Fri), caption packs, and the **Viral references** tab (since Nov 27 2026): 3-5 REAL viral videos from his niche (YouTube Data API Shorts search + one Gemini web search for TikTok links + links Omar pastes on the tab), every link opened on the server with yt-dlp/YouTube API and views read from the platform (Gemini never supplies links or numbers), Gemini WATCHES each video and writes why it worked (hook, pacing, on-screen text, structure, framing, emotion, payoff, watch-to-end, shares) plus Omar's own version in his content-scripts/VoicePrint scene format. Those versions are the day's scripts (plain Gemini scripts only as a fallback when nothing could be verified). Research runs in small chunks every hour 3:52-8:52 AM (`run_refs.sh` -> `agents/gemini/viral_refs.py`, max 2 Gemini calls each, ~6 a day total), saved in `~/research/tiktok-refs/` on the server, skips anything shown in the last 30 days, and the 9:41 run only assembles. No job/resume/LinkedAI videos.
- **YouTube team** daily 6:13 AM: writes the full day's lineup for both channels (24 Shorts each + longs), uses approved board ideas FIRST and tags each slot with ideaId, never reuses an uploaded title or recent template+settings combo, performance review.
- **LinkedAI team** weekly Tue: full competitor study + 2-3 install/conversion ideas from the week's research (no promo scripts: the Promo Studio writes those).
- **LinkedAI Promo Studio** (connects the TikTok + LinkedAI teams, `agents/gemini/promo_studio.py`): research in small chunks, one an hour 3:37-8:37 AM daily (max 1 Gemini call each, saved to `~/research/promo/` on the server, fresh items skipped): Style Coach studies Omar's full TikTok history (`data/tiktok/history.json`) weekly; Ad Scout has Gemini watch one real AI-tool marketing Short (found with real view counts by the GitHub collector, `data/linkedai/ad_candidates.json`) and searches TikTok/Instagram examples (links kept only if Google loaded them or TikTok oEmbed confirms them). Mon/Wed/Fri 9:12 AM the Promo Director puts it together in one call: 2 promo videos in his content-scripts/VoicePrint format, each modeled on a real video (his or theirs, real link), with screen-recording shots. Shown on the LinkedAI floor's Promo lab tab.
- **LinkedAI Cheap Growth** (`agents/gemini/cheap_growth.py`): researches $0-50 install channels in 9 small chunks (1 Gemini search call an hour, Sat+Sun 3:11-11:11 AM, topics under 5 days old skipped, saved in `~/research/cheap-growth/` on the server), then Sun 12:41 PM one call ranks them into a weekly plan (top 3, steps, ready posts, $50 budget tracker, Chrome Web Store user count) on the LinkedAI floor's Cheap Growth tab. Omar records what he tried there. Never posts or spends.
- **ALL-WEEK RESEARCH (exists since Nov 30 2026, `agents/gemini/research.py`, `run_research.sh <team>`):** R&D Lab, AI Opportunities and GitHub Scout each run (TikTok, YouTube and LinkedAI moved to the Research Department on Dec 6 2026) 4-8 small research chunks a day (after 3 AM). One chunk = ONE thing: an arXiv paper, a YouTube video Gemini watches, a GitHub repo, a Hacker News story + comments, a competitor page, or our own logs/errors/stats. Finding is free (no Gemini); max 2 Gemini calls per chunk on the team's OWN key only; notes saved in `~/research/<team>/notes/` on the server; already-read items skipped (120 days). The guard slows a team (60% of its budget: every other hour; 85%: stops until 3 AM) and budgets learn from days a key ran out. DuckDuckGo blocks the server, so it isn't used.
- **Weekly deliveries (2-3 ideas each, every idea with "evidence" lines and the note links):** Mon 12:23 PM R&D Lab, Wed 10:23 AM AI Opportunities, Thu 3:37 PM GitHub Scout. The Tue LinkedAI team run uses the LinkedAI desk's latest Sunday report as its research. (Fri `tiktok-ideas` and Sat `youtube-ideas` were retired Dec 6 2026: the Research Department replaces them.)
- **RESEARCH DEPARTMENT (exists since Dec 6 2026, `agents/gemini/research_dept.py`, `run_rd.sh`, floor "Research Department" on the site):** one STUDY DESK per business: TikTok, Bounce Theory, Ambient Escape, LinkedAI, plus a Trading desk that shows the trading Research Lab's reports. Each desk studies the best people in its field 24/7 in small hourly chunks (3 AM-11 PM, one item each, max 2 Gemini calls on its own key `GEMINI_API_KEY_RD_<DESK>`, falling back to the team key at a slower pace): Omar's inspo links first, then this week's plan (Omar's TOPIC box on the site, or AUTO MODE: the desk picks its weakest area from our numbers and says why), then links found inside pages already read. Free finders: YouTube Data API (channel numbers, upload rhythm, Shorts vs longs, full playlists), YouTube transcripts via yt-dlp (Gemini watches the video by URL when there's no transcript), direct page fetches, arXiv, Semantic Scholar; Tavily max 10 a day for the whole department. Notes in `~/research-dept/<desk>/notes/` on the server (resume after crashes, nothing re-read). EVERY SUNDAY by 9 AM: one long report per desk (`data/research-dept/<desk>/<date>.md` + `latest.md`): focus and why, key findings tagged PROVEN / EXPERT / OPINION with real source links, what the best do that we don't, concrete changes ordered by impact, what to film or make next, what it couldn't find. Links not in the notes are removed automatically. Omar doesn't read them: he presses "Copy Sunday prompt for Claude" on the floor and Claude applies the safe changes. The trading lab's week ends Sunday 8:30 AM and its report is copied to `data/research-dept/trading/` at 8:45. Omar's trading topic goes to the lab through `~/research-dept/trading/lab_topic.json` (real YouTube links found for free). Never posts, spends or logs in.
- **AI Opportunities** weekly Wed: money ideas with build prompts + 100-person simulated test (from the week's research).
- **R&D Lab** weekly Mon: SYSTEM upgrades + per-business upgrades (see rnd-lab.md), from the week's research.
- **GitHub Scout** Mon/Wed 3:37 PM answers ONE repo request (no new ideas); Thu 3:37 PM request + 1-3 repo ideas from the week's research.
- **Chief of Staff** weekly: one brief across all teams.
- **Growth Architect team + Upgrade Lab:** PAUSED (do not run).
- **Growth Architect research study** (temporary, Nov 30 - Dec 2 2026 8 PM, `agents/study/`, `run_study.sh` every 20 min, own lock, nice/ionice): free Gemini research on store design and Higgsfield ads, saved in `~/growth-research/` on the server; it removes its own cron lines when done. Not a team: don't pitch it.
- **Growth Architect research study ROUND 2** (temporary, 24 h from when Omar starts it, Dec 2026, `agents/study2/`, `run_study2.sh` every 20 min, own lock, nice/ionice, max 3 Gemini calls a chunk, max 15 Tavily searches a day): fills Round 1's gaps (store look by category from live Shopify stores + Theme Store, conversion checklist from Baymard/NN/g/CXL/Shopify, Higgsfield guide + prompt library, 30+ shot-by-shot ad breakdowns, edit rules). Output in `~/growth-research/round2/` + `round2.zip`; removes its own cron lines when done. Not a team: don't pitch it.
- **Growth Architect research study ROUND 3** (temporary, 48 h from when Omar starts it, Dec 2026, `agents/study3/`, `run_study3.sh` every 20 min at :09/:29/:49, own lock, nice/ionice, max 3 Gemini calls a chunk, max 15 Tavily a day, no Gemini research calls on the write-up's quota day): what makes a product video ad SELL (40+ ads with evidence: TikTok Creative Center top ads, Meta Ad Library API if META_AD_LIBRARY_TOKEN is set, case studies, YouTube breakdowns), phone filming kits per category, phone edit recipe, AI vs real footage, video-ad pricing. Output in `~/growth-research/round3/` + `round3.zip`; removes its own cron lines when done. Not a team: don't pitch it.

## TIKTOK (Omar's main page, filmed by him)
- Sit-down talking videos, self-improvement for young guys + living life the Islamic way (most NOT about Islam).
- Pipeline on his laptop, one double-click "TikTok GO": OneDrive inbox -> **SmartEditor** (faster-whisper transcription, AI edit plan, silence/retake cuts that KEEP his stutters and natural pauses but trim the stop-recording bit, zooms at pauses, opening shake, flashes, word-by-word highlighted captions) -> AI caption + 5 hashtags -> uploads to TikTok DRAFTS via the official API (he adds sound and posts himself; never auto-post) -> caption to his phone via ntfy -> backup to OneDrive.
- Full details: `agents/context/tiktok-editing.md`. Captions, fonts, zooms, silence cuts, highlighted subtitles, auto captions, phone delivery are DONE: never pitch them.

## YOUTUBE (no filming, ever)
- **Bounce Theory:** satisfying physics sims (marble races, battles, bounce templates, "what if" physics fact Shorts with voiceover). 24 Shorts a day, one upload per hour, plus longs Mon/Wed/Fri. Rendered from a template menu (`data/youtube/bounce_templates.json`); every slot has `settings` from the menu.
- **Ambient Escape:** long sleep/rain/fire ambience videos from free Pixabay/Pexels clips + synthesized audio; Shorts are Islamic reminders, quizzes and animated Islamic explainer Shorts (refs checked against Quran/hadith texts). 24 Shorts a day.
- **Automatic idea flow (exists):** lineup fills from approved board ideas first; ideas auto-marked done after their video uploads and verifies; "Needs build" ideas wait for a template; the idea-to-template builder runs Tue/Thu/Sat 1:17 PM (Gemini writes a template, safety + test render, adds it to the menu); duplicate ideas are dropped.
- Uploads are verified before any local file is deleted. Channels are strictly separated. English only.
- **Upload facts (don't re-pitch):** every video is uploaded scheduled (private until its publish time), which already gives YouTube a processing window, so "upload unlisted first" is not an upgrade. The YouTube API cannot set end screens or a Short's related video, so the server can't do those. `bounce_templates.json` is generated by the engine (read-only); lengths, colours and knobs are set per slot in the lineup. Many inspo templates have no colour knob, so an empty `colors` list in the report is normal. `renderOk: false` means at least one slot was dropped or fell back (see `issues` in the report), not that nothing was made.
- **WANTED LEVEL:** GTA 6 clip Shorts, one an hour, ONLY from CC-BY sources or streamers who allow clipping (e.g. via Content Rewards). Never unlicensed footage.

## LINKEDAI (Chrome extension, live on the Chrome Web Store)
Already built, never pitch these as new:
- Reads the LinkedIn profile you're on, summarizes the person.
- **Outreach messages that find real common ground** between the user's own profile (jobs, skills, education, certifications, even transferable experience) and the other person, in 3 tones (Professional, Friendly, Direct), for job seeking, networking, recruiting and sales. (So "personalized outreach generator", "common-ground templates", "cold connection request writer" = ALREADY EXISTS.)
- Reads any LinkedIn job posting (job page scraping) and writes a **tailored resume and cover letter** for that job; 9 resume layouts + 9 matching cover-letter designs; downloadable; **Resume + Cover Letter discounted bundle**.
- Profile optimization suggestions; human-sounding writing rules (no AI-tell phrases, no em dashes).
- Google-only sign-in, Firestore credits per user, free plan + Pro monthly/yearly (yearly 20% off, credits delivered monthly), Stripe live checkout, backend on Render, site on Firebase (linkedai-ff45f).
- **LinkedAI Post Writer** app for ChatGPT (posts from notes, rewrite in his voice, hooks) on Cloudflare Workers, under OpenAI review.
- Marketing: short TikTok promos (creator-style, never "I built this") from the Promo Studio (6 a week, each modeled on a real video), UGC creators (flat fee per post + 1-year affiliate link), and the weekly Cheap Growth plan (store SEO/reviews, Reddit/communities, launch sites, newsletters, students, LinkedIn, micro-creators, small ad tests, affiliates). Don't re-pitch those channels as new; build on the plan's results.
Real upgrade areas: getting installs and paid conversions (store listing, reviews, onboarding, retention, referral), reliability when LinkedIn changes its layout, new features that are NOT in the list above, and better promo content.

## FIGHT & COURT
NBA same-game parlays daily (+100 / +500 / +1000 targets), UFC parlays + underdog picks Fridays 8 PM, DWCS Tuesdays, results graded every morning, record tab. FanDuel and DraftKings only, Bet365 excluded. Research only: never places bets, never logs into sportsbooks, no budget/deposit advice.

## TRADING DESK
News-driven paper trading bot (`agenthq-trading` service): news scout -> Gemini triage -> confirmation -> deep analysis (max 5 a day) -> risk officer -> Alpaca PAPER orders; halal screen; meme coins watch-only. Never live money without Omar's explicit authorization.

## HARD RULES FOR EVERY IDEA
- Free or near-free. No paid service or API without showing Omar the cost and getting his yes.
- Nothing posts, spends, bets or trades real money by itself.
- Never expose keys; keys live only in env files on the server.
- Halal income only. English only for YouTube.
- If it already exists above, it's not an idea.
