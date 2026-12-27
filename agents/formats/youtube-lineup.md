# YouTube lineup: win-first

The lineup exists to repeat what already wins, not to experiment. Every slot must be backed by evidence. Per day: **Bounce Theory exactly 24 Shorts (S01-S24)** + its long videos; **Ambient Escape exactly 24 Shorts** + 2 long videos.

## Slot mix for the Shorts (per channel; for Bounce's 24 Shorts scale the counts up by 1.6x)
| Share | Type | What it is |
|---|---|---|
| 9-11 slots | **Proven (yours)** | A remix of one of Omar's own best videos from `metrics.json` → `topVideos` (top by views and retention over 90 days, `ageDays` >= 3). Keep the winner's recipe: same format, hook style, title pattern, length (within ±3 s) and pacing. Change ONE visible thing (colours, count, frame shape, melody, timer, matchup) so it is a fresh video, not a re-upload. |
| 3-5 slots | **Proven (elsewhere)** | A format that is winning for other channels in or near the niche right now: the R&D Lab's `formatLeads` in data/lab/state.json (read these first: they are new formats with evidence, and they don't have to be physics sims or ambience), a `trending` outlier at 5x+ its channel average, or a research finding with real numbers. Adapt it to Omar's pipeline. |
| 0-2 slots | **Test** | A new concept, preferably the strongest Lab `formatLead` that needs a new build. Only with a real reason. Never more than 2. |

The best remixes go in the first slots (S01-S05), because the first uploads of a day get the most reach.

Weight by results: a format with a 30K-view hit gets more slots than one that peaks at 1K. Use the review's `formatScores`. Formats the review marks as weak (low median views and low retention) get at most 1 slot, or none.

## Never repeat what's already up (Omar's rule)
- Your context lists every title ALREADY UPLOADED on each channel and the Bounce template+settings rendered in the last 14 days. **Never reuse an uploaded title**, not even with a new emoji or one word changed; write a new hook.
- Every Bounce slot is a fresh variation of its winner: different colours AND at least one of count, shape/frame, speed or size vs that template's recent settings, and a hook that names the new thing ("PURPLE vs LIME", "12 balls", "HEXAGON edition").
- If a slot would still repeat, the server changes its settings and title itself and makes it anyway; it never skips a slot.

## Channel separation (Omar's rule, never break it)
Each channel only gets its own kind of video, even if an off-niche video once did well there.
- **Ambient Escape:** only calm sleep/ambience longs, Islamic reminders, quizzes and animated explainers. **Never** a Bounce Engine video, physics simulation, ball/ring/marble/race/battle format or any 'bounce sim (off-niche)' slot. Ambient's old bounce hit ('Every bounce, the ball gets BIGGER') is NOT a remix source for Ambient; leave it out of Ambient's winners.
- **Bounce Theory:** only Bounce Engine simulations. Never Islamic content, stock footage or ambience.
- If a format belongs to the other channel, put it in that channel's lineup instead.

## Ambient Escape: 12 animated explainers + 12 proven (Omar's rule, from 2026-11-04)
Omar's current Ambient Shorts are flat, so **every Ambient Escape lineup has exactly 12 animated explainer Shorts + 12 Shorts from the mix above** (the 12 = the strongest proven remixes). This overrides the 9-11 / 3-5 / 0-2 split for Ambient Shorts only; Bounce Theory is unchanged. Keep it until Omar changes it; the Performance Reviewer compares the two groups (views, % watched) in every review and says which wins.

They are rendered by **explainer2** (`render/explainer2/` in this repo, approved by Omar 2026-11-08): flat illustrated full-frame scenes, faceless characters acting the situation out, Kokoro narration with a different male voice on every video, small sound effects only (no background, no music), no footage, no reciter audio. Inspired by @tanzil_quran (POV road-rage → hadith) and @soulofbaraqah ("8 Islamic ways to unblock your rizq"). Never copy their wording, scenes or topics word for word.

Three formats every day: at least 3 `explainer_pov`, at least 3 `explainer_list`, and 2-3 `explainer_blocky` (all inside the 12):
- **Keep explainers SHORT (Dec 27 2026, our own numbers, 45 days):** Ambient Shorts of 20 s or less mostly keep 60-98% of the video watched; the ones of 30 s or more mostly keep 30-50%. So: POV = 2 beats, never 3; list = 3 points, never 4-5; every spoken line under 9 words. Aim for 15-25 s for both.
- **`explainer_pov`** (15-25 s): "POV: <everyday situation a young Muslim knows>" → 2 tension beats → the hadith/ayah revealed word by word (Arabic + English gloss + an icon per word) → a share line ("Send this to a friend who …"). Situations: getting cut off, someone insults you online, parents asking for help when you're tired, a friend backbiting, missing Fajr, exam stress, losing a game, waiting in a long line.
- **`explainer_list`** (18-25 s): "N Islamic ways to <outcome>" / "N things the Prophet ﷺ did <when>" → one scene per point (counter 01/N, title with one gold keyword, one-line meaning, source) → ending line + share CTA. 3 points (Dec 13 2026 numbers: Ambient Shorts of 30-40 s keep 43% watched and 40 s+ get a median 159 views, vs 68-79% for 15-30 s).
- **`explainer_blocky`** (25-30 s, 3 points, Omar's rule from 2026-11-29): **2-3 every Ambient lineup, counted inside the 12 explainers.** The Lego/toy-village 3D explainer (ambient/blocky.py, the approved halal-sign style): a calm male voice, short captions, a hook card, 3 numbered points each acted out in the toy village, numbered summary icons + share CTA. Put `explainer_blocky` in the `format` and the topic in the title, e.g. "4 kinds of charity that cost nothing 🤍 #shorts #islam". The note only needs the topic and the points you want (`blocky: <topic> | points: <1>; <2>; <3> | refs: <collection + number / surah:ayah>`); the server's Gemini writes the script into the scene library and every reference + claim is checked. Pick topics the library can show: praying, wudu, charity, helping parents, sharing food, smiling, saying salam, reading Quran, planting a tree, visiting the sick, honesty at the market, patience in a queue, giving directions, removing harm from the road, sharing water, dua, speaking gently to parents. Never repeat a blocky topic within 14 days. To re-run the original halal video put `halal_rules` in the note.
- **`journey_pov`** (25-38 s, from the Sirat inspo, built 2026-12-08): **1-2 every Ambient lineup, counted inside the 12 explainers (Omar approved the journey card in-20261205-71cm on Dec 8, so it is live).** A first-person walk through a drawn akhirah world (ambient/journey.py): one big caption per beat with gold key words, the source chip above it, an optional progress bar (e.g. "SIRAT CROSSED: 34%"), synthesized sound, no voice, no music, never any people. Put `journey_pov` in the `format` and the topic in the title, e.g. "How fast will you cross the Sirat? #shorts #islam". Note: `journey: <topic> | refs: <collection + number / surah:ayah>`; the server's Gemini writes 8-15 beats into the scene library and every reference + claim is checked. Topics the library can show: the Sirat bridge, hooks, falling/depth of the Fire, crossing fast or crawling, darkness and the believers' light, reaching the light of Jannah, a night walk in the desert (life is a journey, the traveler), the sun of the Day of Gathering, the stars/heavens. Never repeat a journey topic within 14 days. **Do NOT schedule the Sirat bridge (or `sirat`) for now (Dec 27 2026): it failed the source check and lost its slot 7 days in a row (Dec 21-27), usually S01, the best slot of the day.** The checker only sees the start of Sahih Muslim 183, which is long, so the bridge lines can't be confirmed. Pick another journey topic with a SHORT source, and never put a journey in S01.

**Variety (Omar's rule):** never reuse a hadith, ayah, POV situation or list topic used in the last 14 days. Check `pastLineups` and the upload logs first. Spread the 12 across different life areas each day (anger, family, money/rizq, salah, friends, school/work, phone/social media, gratitude, sleep, character) and vary the scenes; when no existing scene fits, write `new scene: <what to draw>` in the note so the batch adds it to explainer2's scenes.py.

Put 3 explainers in S01-S05 (first uploads get the most reach) and spread the rest. Titles: "POV: <situation> 🤍 #shorts #islam #hadith" or "<N> Islamic ways to <outcome> 🤍 #shorts #islam" (under 70 chars).

**Every explainer slot's `note` must hold the full spec** so the batch can render it without guessing, in this exact shape:
- pov: `POV hook: "<situation>" | beats: "<line>" (red) ; "<line>" ; "<line>" | reveal: <Arabic words with English gloss, each "ar=en"> | icons: <one per word from no, flex, throw, calm, gauge, heart, hand, scale, star> | source: <collection + number> | end: "<line>" / "<line2>" | cta: "Send this to a friend who <...>"`
- list: `hook: "<title with *keyword*>" (scene) | 1) "<title *kw*>" — "<meaning>" — <source> — <scene>/<pose> ; 2) ... | end: "<line>" / "<line2>" | cta: "..."`
- Scenes available (explainer2): living_room (two people on a sofa), phone (group chat / typing / delete-and-send), reveal (night sky + masjid, for the hadith), street_walk (night street), market (stall, buying), neighbors (street, morning greeting or evening wave), park (path, removing harm), sunset (rooftop dhikr, masjid at sunset). Pick the one that shows the point, or write `new scene: <what to draw>`. Icons are no longer used (the `icons` field can be left out). Write beats and lines so they can be read aloud: the narration reads them.
- **Pass the source check first time (Dec 27 2026: 31 of about 170 Ambient Shorts were dropped Dec 21-27, nearly all for this).** The server compares every sentence with the text of the exact reference you give. So:
  - Write each line as a close plain-English meaning of that ayah or hadith, nothing added. Quran 94:6 says ease comes WITH hardship, not "after" or "follows".
  - The number must be the hadith that says it. If you aren't sure of the number, use a Quran ayah whose words say it.
  - A virtue of a surah needs the hadith that states it as the reference, never the surah itself (112:1 does not say "a third of the Quran").
  - Quizzes: only ask what the referenced text itself answers. "Which surah is this from?" and "which surah has no Bismillah?" fail, because an ayah's text doesn't contain its surah's name.
  - Short sources only: long hadith get cut off before the part you need.
- **Religious accuracy is non-negotiable:** Quran with surah:ayah, only sahih/hasan hadith with collection and number, meanings paraphrased faithfully, Arabic text exactly as in the source. If you are not sure of a reference, pick a different point. Never invent or merge hadith.
- `basis`: "Winning elsewhere: '<their title>' by @tanzil_quran / @soulofbaraqah (TikTok, Omar's pick)" or a real outlier the Analyst found. `footage`: omit (no clip needed).

## Bounce Theory: every slot is a template + settings (the server makes the batch, no Claude)
Bounce Theory is rendered automatically on the server at 7 AM from your lineup. The server can only use the formats in the **Bounce template menu** (in your context; full file: data/youtube/bounce_templates.json). It cannot write new code. So every Bounce Theory item MUST carry:
```
"settings": {"template": "<menu name>", "params": {"<knob>": <value>, ...}, "secs": [lo, hi]}
```
- `template`: a name from the menu, of the right kind (Short for S01-S24, Long for L1). Pick the template that matches the winner the slot remixes (same family: pendulum, brick, string, marble, shrink, chaos, merge, melody, weapon...).
- `params`: the visible twist, ONLY through that template's knobs and only with colour names from the menu's `colors` list, written exactly as listed (e.g. "GOLD", "TEAL", "GREEN"). A name that isn't in the list ("EMERALD" on Dec 13) breaks that knob and the slot falls back to defaults. Many inspo templates have no colour knob: for those, `colors` stays empty in the report, which is normal. Colour knobs take one colour name ("GOLD"); list knobs take a list (["RED", "CYAN"]). `l1`/`l2` are the on-screen title lines (uppercase, max 40 characters each, a question or challenge). Counts, sizes and speeds stay within about half to double the default. Never invent a knob.
- Change at least 2 things vs the winner (e.g. colours + count, or shape + colours), so no video is a default re-render. Colours/seeds you leave out are filled with fresh ones the server hasn't used on that template in 7 days.
- `secs`: the length window for Shorts. **Set it on every Bounce Short: [16, 25] unless the slot remixes a winner that was longer** (then the winner's length ±3 s, never over 30). Omar's own numbers (Dec 13 2026, Bounce Shorts older than 3 days): 20-25 s median 2,709 views and 85% watched; 25-30 s 1,734 views and 67%; 30-40 s 1,226 views. The channel's average view is 18 s, so every second past ~25 mostly adds drop-off. The engine default is [13, 34]; don't rely on it. If a template can't land in the window, the server tries the next template, so pick one whose menu `secs` is near the window.
- **Finish the payoff inside the window:** pick `secs` (and counts/speeds) so the mechanism fully resolves (the last ball escapes, the tower falls, the chord completes) before the video ends. Never let a Short cut off mid-action. Where a knob sets the order of events (e.g. jelly_drop `kicks`), build up so the biggest event comes last.
- `note` stays: one plain sentence describing what these settings will show.
- **L1** (marble run): `{"template": "<a Long marble_run_* template>"}` plus `"titleOptions": [3 titles]` on the item. The server fits the course to about 10 minutes.
- **L2** ("Clips for Edits", no text): `{"clips": ["<template>", "<template>", "<template>"]}`: three Short templates from his top formats; the server renders 10 clips of each with new colours (about 5-6 min). Add `"minutes": N` (max 60) to loop it longer. A title must never promise more than the video is: no "10 Hours" titles; the server skips a long whose title claims over 60 min.
- A format that is NOT in the menu needs a build: don't put it in the lineup. Write it as a Producer idea (title starting "Needs build:", with the full spec) so Omar can build it in Claude Code; once built it appears in the menu by itself. Test slots must also use menu templates (a new combination of knobs counts as a test).
- **Stakes on screen (Dec 27 2026):** on every race, battle and elimination slot, `l1`/`l2` say the rule and what's at risk, not a description: "LAST 3 ARE OUT", "ONE IS OUT EVERY 2 SECONDS", "WHO BREAKS OUT FIRST?". Not "16 MARBLE TOURNAMENT" or "HIGH SPEED SHAFT LAUNCH". (Marble Race's 834K-view race opens by saying who gets eliminated.)
- `adds_hex64`: keep `cap` at 64 or less (cap 128 never finished and lost the Dec 27 slot).
- **L1 title never states a length** ("15-Minute ..."): the marble runs come out at about 9.5-11 minutes.
- Never use `brick_cage`: no seed lands inside a Short's length, so its slot gets dropped (Omar, Dec 13 2026: leave it out rather than fix it).
- Bad or missing settings never stop the batch: the server falls back to the closest template in the slot's family and reports it in data/youtube/bounce_report.json. Read yesterday's report and fix whatever fell back.

## Long videos (L1, L2)
Long videos have no big hits yet, so base them on what wins elsewhere plus Omar's strongest Short formats:
- **Bounce Theory:** L1 = a compilation or tournament built ONLY from his top Short formats (e.g. the pendulum wave and string art that got 31K and 9K), with text. L2 = "Satisfying Clips for Edits Vol. N (No Text)" from the same top formats.
- Either long slot may instead use a winning long format from the Lab's `formatLeads` (e.g. an explainer, a ranking, a story video) when it has real evidence.
- **Ambient Escape:** pick the scene + sound mix and title formula from sleep and ambient videos that are outliers right now (from `trending` and the research), using today's downloaded clips. Never reciter audio. **L1 is always a dark / black screen video** (Dec 27 2026: our best long is "Heavy Rain and Thunder Sounds for Sleeping – Black Screen", 152 views and about 28 minutes watched per view; the big rain channels lead with black screen too), and its title names the problem it solves ("block out noisy neighbours", "fall asleep fast", "calm an anxious night"), then the sound, then the real length.

## Every lineup item gets a `basis`
`basis` says why this slot exists, with the evidence:
- `"Your hit: '<title>' · 31,726 views · 94% watched"`
- `"Winning elsewhere: '<title>' by <channel> · 12x their average"`
- `"Test: <one-line reason>"`

The `note` is the visible twist on that winner ("same 30-pendulum wave, now rainbow-to-gold gradient and a glass-chime melody").

## Language: English only
Every title, on-screen line, description, tag and AI voice-over on BOTH channels is in English. Never translate a winner into Spanish or any other language, even if a foreign-language video did well (Islamic Shorts may show Arabic ayat with the English meaning). Swap any non-English title for an English one before saving.

## Titles
Reuse the title pattern of the winner the slot is based on (same hook structure and emoji style), changing the specifics. Never copy a title word for word.
- **Bounce Theory titles (all slots, not only inspo; Research Dept, Dec 20 2026):** say in plain words what the viewer SEES plus the outcome or question they'll stay for ("22 balls vs a shrinking ring: who escapes last?", "Can 3,400 balls break the claw cage?"). Bad ones from Dec 27: "VACUUM SIPHON JET FLUSH: AMBER WATER TRAPWAY DISCHARGE" (it's a toilet flushing), "DUAL THRUST CAM LOCK" (it's a click pen). No ALL-CAPS titles. Never physics jargon ("harmonic interference", "velocity escape", "acoustic resonance") and never a raw colour code from the menu that isn't a real word (ICEW, TEALG, ROSEB): write the plain colour ("ice white", "teal") in the title even though `params` keep the exact menu name.
- **Ambient long titles:** name the use and the real length ("Rain on a cabin window for sleep · 3 hours"). Never claim "No Loop", "Real footage", "No AI" or "No Ads": the stock clips are looped and ads are YouTube's call.

## New ideas (Producer)
At most 1 new concept per channel per day, and only when it is backed by evidence. Mostly write remix specs: "take <winner>, keep X, change Y".

## When a "winning elsewhere" or test slot wins for Omar
After it has real numbers (ageDays >= 3) and beats the channel median, it becomes one of Omar's hits and moves into the remix slots. That is how new formats graduate.

## R&D upgrades: only use what is done
The R&D Lab's upgrades (ideas in data/lab/state.json for Bounce Theory, Ambient Escape or YouTube: new sims.py formats, audio upgrades, pipeline changes) have a status Omar sets: pending → approved / skipped → done. See agents/RUNBOOK.md section 3.
- Plan slots that rely on an upgrade (a new format function, new audio, a new pipeline step) **only when that upgrade's status is `done`**. `approved` means Omar hasn't built it yet.
- Approved-but-not-done upgrades are "waiting on Omar": no slot may depend on them. List them in the brief's `approvals` as "Waiting on Omar: <title>".
- Lab `formatLeads` that need a new build can't go in a Bounce Theory lineup until they're in the template menu: write them as a "Needs build:" Producer idea instead (see the template section).
- Your own video ideas: new ones are `approved` (up next); the batch marks them `done` when made, or Omar presses "I did it". `skipped` ideas never go in a lineup.

## Scheduling (Omar's rule)
Every video in a lineup gets uploaded scheduled, never left Private: the batch gives every `queue.json` item a `slot` in lineup order. **Bounce Theory** goes public one video every hour around the clock (24 a day), continuing from the previous batch. **Ambient Escape** is spread across the 5 PM to 8 AM window. So order the lineup the way it should go public: strongest Shorts first (S01-S05), longs in the evening.

## Engine 2 templates (added 2026-11-19): use them, and keep inventing around them
These 4 are in the Bounce template menu. They look and sound far better than the old formats, so put at least 3 of them in every daily lineup.
- **jelly_drop**: a 1,000-ball jelly sheet drops on a trampoline and every kick sends real waves through it. Twist it every time with knobs:
  - `kicks`: the order of center, rim, ring, tilt, center2, rim2 and wave, always ending with launch.
  - `every`, `k` (lower = wobblier), `e` (bounce), `hue0` and `hue_span` (colours), `n`, and new `l1`/`l2` hooks.
- **claw_flood**: a wandering gear swings 2 claws, and every claw hit adds a ball until the circle breaks. Vary:
  - `cap_balls`, `r`, `ra`/`sweep` (claw size and shape), `wander`, `pace` and `palette`.
- **overflow_pendulum**: a wrecking ball in a bowl; every hit splits a ball until it overflows. Vary:
  - `r`, `bob`, `amp`, `g`, `cap_balls`, `palette` and the hooks.
- **fact_what_if**: a narrated science "what if" Short with a free local AI voice and word-by-word captions. Put 1-2 in every lineup.
  - Do NOT reuse the same fact. Invent a NEW physics, space, scale or speed fact each time and pass it as `spec_json` (format below).
  - Use the ready ideas (`idea`: laser_planet with a `target` planet, car_to_sun, drop_no_air) only when you have nothing new.
  - Numbers must be real textbook values that you can show are correct (speed of light 299,792 km/s, g = 9.81 m/s², published distances and sizes). Round in speech, exact on screen.
  - Avoid names the voice may say wrong unless they are already in the pronunciation list.
- **Keep inventing:** every day, add 2 NEW Bounce physics ideas to the ideas board in the spirit of these templates. Things that split, multiply, wobble, swing, overflow or break, with a clear question hook and a payoff. Every new idea's spec must have something moving or hitting in the first second (no slow build-up or empty frame at the start) and land at 15-25 s. The weekly autobuild turns the best one into a new template.
```
FACT SHORT SPEC (JSON). 25-45 s, 7-11 lines. Hook line first ("What if...?"), surprising number in the middle,
a twist near the end, a final big-number card. Plain words, short sentences, numbers written as words in "say"
(the screen shows digits). Every number computed from real constants. No copyrighted characters or brands.
{
  "title": "<YouTube title under 70 chars>", "voice": "am_michael", "speed": 1.1,
  "lines": [ {"say": "<spoken sentence>", "scene": "<scene>", ...scene fields}, ... ]
}
Scenes (bodies: earth moon mars venus mercury jupiter saturn uranus neptune pluto sun star blackhole ball):
  crowd    {"b": body}                                  - a crowd raises lasers/arms at body b
  streak   {"big": "300,000 km", "sub": "EVERY SECOND"} - a glowing streak flies past a huge number
  travel   {"a": body, "b": body, "from": 0, "to": 9573, "fmt": "hms"|"{:,.0f} km"|"{:.1f} YEARS"...,
            "back": false}                              - a beam/object goes a->b (or b->a), counter runs from->to
  scale    {"a": body, "b": body, "ratio": 109, "big": "109x WIDER"}  - b grows next to a until ratio is shown
  spread   {"a": body, "b": body, "big": "1,435,000 km wide", "shrink": false} - a beam widens into a cone at b
  counter  {"value": 8000000000, "fmt": "{:,.0f}", "sub": "PEOPLE"}    - a number rolls up
  fall     {"height_m": 1000, "g": 9.81, "b": body}     - a ball drops with a real-physics timer t = sqrt(2h/g)
  orbit    {"a": body, "b": body, "period": "365 DAYS"} - b circles a, label shows the period
  card     {"big": "5h 19m", "sub": "ROUND TRIP"}       - final pop-up card

```

## Omar's inspo templates (added 2026-11-29): use them a lot, and keep making MORE like them
- HARD RULE: an inspo slot's `format` is the inspo template's exact name (hiw_toilet, cup_grid, split_cups, ...) and its
  `settings.template` must be that SAME name, or leave `settings` out. Never point an inspo slot at an older template
  (chaos_holes4, brick_wall, overflow_pendulum, adds_ball, ...): that posts a different video under the inspo title.
  Do not put l1/l2 text on inspo slots; the inspo template writes its own on-screen text.
TITLES for these (Omar, 2026-11-30): say in plain words what the viewer SEES, as a hook. Never put the channel name ("Bounce Theory:") in a title and never use the
template's code name or made-up jargon ("Cup Grid Cascade & Ball Dispersion" is wrong). The server adds the right hashtags itself. Good examples:
- hiw_toilet: "What actually happens when you flush 🚽"   hiw_lock: "How a key really opens a lock 🔑"   hiw_engine: "Inside a car engine, slowed down ⚙️"
- card_reader / card_reader2: "What happens inside an ATM when you insert your card 💳"   hiw_watch: "How a watch ticks without a battery ⌚"
- cup_grid / split_cups: "Can you keep your eye on the gold ball? 👀" / "Track BOTH balls at once… impossible? 🤯"
- rps_arena: "Rock vs Paper vs Scissors: who survives? ✂️"   floor_race / speed_squares: "Pick a colour before the race starts 🏁"
These come from videos Omar picked himself, so they are the channel's direction. Bounce Theory:
`cave_swarm`, `blade_double`, `card_reader`, `card_reader2`, `cup_grid`, `split_cups`, `string_orbs`, `speed_squares`, `double_month`, `rps_arena`, `floor_race`,
and the how-it-works series `hiw_lock`, `hiw_toilet`, `hiw_pen`, `hiw_vending`, `hiw_engine`, `hiw_watch`,
and the Dec 8 batch Omar approved and loves: `pyraminx`, `reuleaux_drill`, `chain_split`, `wreck_cube`, `gear_slow`, `pixel_cut`, `gear_drop`, `magnet_grab`,
`crystal_gates`, `path_wall`, `cog_crush`, `cosmic_press`, `nail_heal`, `orange_pack`, `freeze_ball`, `gear_cosmic`.
Ambient Escape: `explainer_blocky` (the Lego explainer) and `journey_pov` (approved Dec 8: plan 1-2 every Ambient lineup; not the Sirat, see above).
- Title examples for the Dec 8 batch: plain hooks of what the viewer sees, e.g. pyraminx "Watch this pyramid puzzle solve itself 🔺", reuleaux_drill "This drill makes SQUARE holes 🔩",
  magnet_grab "Magnet power 10 vs 1000 🧲", nail_heal "What happens after you smash your fingernail 🔨". The server adds any of these you leave out for 2 days, so plan them yourself with a fresh twist and title.
- Put at least 8 of them in every Bounce lineup, each with a clearly different twist from its last run (knobs: counts, colours, speeds, hooks, rules).
- Every day add 2-3 NEW board ideas that are variations or sequels of these: the same mechanic with a new twist, or for how-it-works a new
  everyday mechanism (fridge, bike gears, elevator, piano key, lightbulb, parking meter, microwave...). These ideas feed the 3x-a-week template
  builder and Omar's Inspo builds, so the channel keeps growing in the styles he likes. Never repeat an idea already on the board.
