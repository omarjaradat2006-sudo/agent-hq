"""TikTok team on Gemini (replaces the Claude scheduled task). Run by .github/workflows/team-tiktok.yml.

Writes out/tiktok_patch.json; apply_patch.py merges it into data/tiktok/state.json on the latest commit,
so Omar's button presses (idea statuses) are never overwritten.
"""
import copy, json, os, re, sys, datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(__file__))
import gemini as G
import viral_refs as VR

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE = os.path.join(ROOT, "data", "tiktok", "state.json")
METRICS = os.path.join(ROOT, "data", "tiktok", "metrics.json")
FORMAT = os.path.join(ROOT, "agents", "formats", "tiktok-scripts.md")
OUT = os.path.join(ROOT, "out", "tiktok_patch.json")
LESSONS = os.path.join(ROOT, "data", "tiktok", "lessons.json")      # written every week by TikTok GO on Omar's laptop from his REAL retention numbers
TZ = ZoneInfo("America/Toronto")
NOW = datetime.datetime.now(datetime.timezone.utc)
ISO = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
TODAY = NOW.astimezone(TZ).date()
RESEARCH_DAY = TODAY.weekday() in (0, 2, 4) or os.environ.get("FORCE_RESEARCH") == "1"
TAGS = "#fyppppppppppppppppppppppp #viral #fyp"
FAITH = re.compile(r"\b(allah|quran|qur'an|salah|salat|prayer|pray|islam|muslim|hadith|deen|dua|prophet|sunnah|ayah|jannah|iman)\b", re.I)
LETTERS = "ABCDEFG"
N_SCRIPTS = 7
BROLL = os.path.join(ROOT, "agents", "formats", "linkedai-broll.json")   # same list as TikTok GO's clip folder on his laptop
OWNER = re.compile(r"\bI(?:'ve| have)?\s+(?:actually\s+|just\s+)?(?:built|made|created|been building)\b|\bmy (?:own )?(?:tool|extension|app)\b", re.I)
PRIVATE = re.compile(r"jaradat|ontario tech|mississauga", re.I)
# Omar (Dec 25 2026): 7 new scripts once a week, ready Saturday morning (the server run at 9:41 AM Toronto time)
# for his Saturday film day, built on viral videos from THIS week in his niche. He clears them by pressing Approve.
WRITE_DAY = TODAY.weekday() == 5 or os.environ.get("FORCE_WRITE") == "1"

SYSTEM = """You are the TikTok team (Performance Reviewer, Analyst, Strategist, Copywriter) for Omar Jaradat, a 20-year-old Muslim founder in Mississauga (industrial engineering student at Ontario Tech, builds AI businesses and systems at night, has been training for months and lost a lot of weight).
His brand (agents/context/brand-foundation.md, in the format rules below): a young Muslim founder showing young men this life can be theirs. 4 pillars: Deen, Money, Body, Urgency. Respected and classy, never a clown, never preachy, never fake wealth, never pushback/drama.
Scripts must be PERSONAL: about Omar's own day, choices, money, training and faith, in first person, so he can say them in his own words. Never invent stats, studies, quotes, stories, numbers or events about Omar. If a line needs a real detail you don't have, write it in brackets like [how many months] so he fills it in. Any hadith/ayah or Islamic history: only well-known, accurate facts, plus [verify source].
Never write job-search, resume, cover-letter or interview scripts, except the ONE weekly LinkedAI promo. Omar is not rich or successful yet, so NO money or success lessons from his own wins or failures (no 'my business failed' stories). Teach money and success through breakdowns of how a real, well-known person made it (only facts you are sure of), with 1-2 such scripts a week. NEVER mention deliveries, Uber Eats, DoorDash, Instacart or gig work: he keeps that private until he is successful. Exactly 1 of the 7 scripts each week is the LinkedAI promo (Omar, Dec 28 2026); no other script mentions LinkedAI, Growth Architect or his AI systems."""


def load(p, default=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return default


# Paid promos (LinkedAI ads, job/resume videos) were boosted with money, so their views say nothing about what his audience likes.
PROMO = re.compile(r"linkedai|linked ai|linkedin|resume|r[eé]sum[eé]|cover letter|job (search|hunt|interview|application)|recruiter|hiring|#ad\b|promo", re.I)


def review_step(state, metrics):
    kpis = json.dumps(metrics.get("kpis", {}))[:2000]
    top = json.dumps([v for v in metrics.get("topVideos", []) if not PROMO.search(str(v.get("title", "")) + " " + str(v.get("desc", "")))][:25])[:9000]
    done = [{"title": i["title"], "hook": i.get("hook"), "doneAt": i.get("doneAt")} for i in state["ideas"] if i.get("status") == "done"][-15:]
    prompt = f"""Today is {TODAY}. Review how Omar's recent TikToks performed. Only judge posts older than 48 hours as final.
KPIs: {kpis}
Videos (newest/top, with views etc.): {top}
Scripts he filmed from this site: {json.dumps(done)[:3000]}
Previous review headline: {(state.get('review') or {}).get('headline','')}
Also judge shares per 1,000 views (shares are the strongest reach signal in the data we have; flag posts under 2 shares), and compare posts whose caption begs ('Follow for more', 'Comment X for the guide') with posts that don't, using the real medians.

Return JSON: {{"date":"{TODAY}","createdAt":"{ISO}","headline":"<12 words","summary":"2-3 plain sentences to 'you' with real numbers",
"winners":[{{"title":"","url":"","views":0,"why":""}}] (top 3-5 real ones from the data),
"doMore":["2-4 concrete things"],"stopDoing":["1-3 things"],"skillSuggestions":[]}}"""
    t, _ = G.generate(prompt, SYSTEM, json_out=True, temperature=0.4)
    return G.parse_json(t)


def research_step(state, metrics):
    trending = json.dumps(metrics.get("trending", [])[:15])[:5000]
    prompt = f"""Today is {TODAY}. Search the web for what's doing unusually well RIGHT NOW (last 2 weeks) on TikTok/Reels/Shorts for young men in: stoicism/philosophy, psychology explainers, discipline/habits/dopamine, money and career mindset for 18-25s, masculinity/relationships advice, 'hard truths' talking-head videos, plus Muslim self-improvement. Pay attention to the exact first lines (hooks).
Trending outliers our own tracker found: {trending}
Then give exactly 5 findings (at least 3 non-religious) as a JSON array inside a ```json block:
[{{"title":"","creator":"","url":"real url you found or empty","metric":"only if you saw a real number, else empty","whyItWorks":"1-2 sentences for Omar"}}]"""
    t, sources = G.generate(prompt, SYSTEM, search=True, temperature=0.5)
    items = G.parse_json(t)
    if isinstance(items, dict):
        items = items.get("items", [])
    real = {u for _, u in sources}
    for it in items:   # keep only links that actually came from the search, never invented ones
        if it.get("url") and it["url"] not in real and not it["url"].startswith(("https://www.tiktok.com", "https://www.youtube.com", "https://youtube.com")):
            it["url"] = ""
    return {"date": str(TODAY), "createdAt": ISO, "items": items[:5]}


def week_refs(state, refs):
    """Every verified viral video from this week's daily runs, not only today's."""
    since = str(TODAY - datetime.timedelta(days=7))
    sets = [{"date": str(TODAY), "items": refs or []}, state.get("viralRefs") or {}] + (state.get("pastViralRefs") or [])
    out, seen = [], set()
    for st in sets:
        if str(st.get("date", "")) < since:
            continue
        for r in st.get("items") or []:
            k = r.get("url") or r.get("title")
            if k in seen:
                continue
            seen.add(k)
            b = r.get("breakdown") or {}
            out.append({"title": r.get("title"), "creator": r.get("creator"), "views": r.get("views"), "posted": r.get("posted"),
                        **{x: str(b.get(x) or "")[:260] for x in ("hook", "structure", "payoff", "watchedToEnd", "shared")}})
    return out[:10]


def sunday_report():
    """The parts of the Research Department's Sunday report a script writer can use."""
    try:
        t = open(os.path.join(ROOT, "data", "research-dept", "tiktok", "latest.md"), encoding="utf-8").read()
    except Exception:
        return ""
    keep = {"1": 2500, "3": 6000, "4": 4000, "5": 5500}
    return "\n\n".join(s[:keep[s[0]]] for s in re.split(r"(?m)^## ", t)[1:] if s[0] in keep and s[1:2] == ".")


def lessons_text():
    """What his real videos taught (data/tiktok/lessons.json). The writer must obey it: KEEP / STOP / TRY NEXT, each backed by a number of videos."""
    L = load(LESSONS) or {}
    if not L:
        return "(no weekly lessons yet: use the review and the research)"

    def show(items):
        return "\n".join(f"  - {x}" for x in items) or "  (none yet)"
    vids = "\n".join(f"  - {v.get('title')}: avg watched {v.get('avg_watch_pct')}%, still watching at 3s {v.get('ret_3s_pct')}%, people left at ~{v.get('drop_s')}s, likely cause: {v.get('cause')}" for v in (L.get("videos") or [])[:12])
    return (f"updated {L.get('updated')}\nKEEP (it worked; use it in most of the 7 scripts):\n{show(L.get('keep') or [])}\nSTOP (it failed; never repeat it the same way):\n{show(L.get('stop') or [])}\n"
            f"TRY NEXT (only for the 1-2 TEST scripts):\n{show(L.get('try_next') or [])}\nHIS LAST VIDEOS:\n{vids or '  (none)'}")


def write_step(state, fmt):
    rev = state.get("review") or {}
    res = (state.get("research") or [{}])[0]
    recent = [{"title": i["title"], "hookFamily": i.get("hookFamily"), "status": i.get("status")} for i in state["ideas"][-24:]]
    prompt = f"""Today is {TODAY} ({TODAY:%A}). Write 7 NEW ready-to-film TikTok scripts for Omar to film this Saturday.

PILLARS: every script must clearly belong to one of his 4 pillars (Deen, Money, Body, Urgency). The mix is free and there are no fixed slots or fixed topics: choose what fits this week's research, the viral videos and what has worked for him, but touch all 4 pillars across the week when you can, and make the 7 feel different from each other. One or two may try something new. Put the pillar in "pillar". Rotate away from the themes in recent ideas.
Use at least 5 DIFFERENT hook families. Format per script: "script" (he says the lines) or "react" (a situation hook, then his honest take in his own words).
VALUE IN THE HOOK (Omar, Dec 26): he isn't famous yet, so nobody watches for him. The first line must promise the VIEWER something useful or a payoff they want; Omar's story is only the proof. KEEP IT SHORT AND PERSONAL: ONE hook (no alternatives; TikTok GO handles extra versions later), then only 2-4 body parts, each 1-3 connected sentences he can say in one breath (one setup part, a re-hook around the middle like "but that's not the real lesson", a payoff that answers the hook), then one takeaway / send-this-to line. 25-40 seconds (10-25 for a this-vs-that comparison). Every script must pass: "After watching, they feel ___ and want to ___."
STORYTELLING (Omar's biggest complaint, Dec 26: "everything doesn't really add up to the next"): the lines are ONE story, not a list of points. Between every two lines you must be able to say "because", "but" or "so"; if only "and then" fits, rewrite it. Order: hook, why it matters to the viewer (the tension), what happened, the turn, the answer to the hook, the takeaway. Never repeat the hook in other words. The takeaway must finish the thought. Read it once as a stranger: if any line makes you ask "why are you telling me this?", fix that line.

WHERE TO FILM (Omar, Dec 27: film in more than one place, and use different clothes and corners in his room): pick the place that PROVES the script, following "Where to film" in the format rules. Fill "place", "where", "homeBackup" and "wear" for every script, and "show" for every scene. About 2-3 of the 7 may be outside his room, using at most 2 outside places so it is one trip. The rest are in his room with a different corner, light or shirt each. Scripts filmed outside have shorter lines (under 10 words each) because he can't read or retake as easily there.
COMPARISONS (Omar, Dec 27): follow "Comparison videos" in the format rules. Until the lessons below include a real result for a comparison video, use the TEST slots for them: one short this-vs-that (like motivation vs discipline) and one popular advice vs what Islam teaches. Those two are examples of the shape, so choose a fresh pair each week. Set "compare": true on them. Once there are real results, the lessons decide.

THE LINKEDAI PROMO (Omar, Dec 28: every week, with B-roll): exactly ONE of the 7 is a proper promo. Set "promo": true, "pillar": "Money", "test": false, and follow "The weekly LinkedAI promo" in the format rules. Every line that has a clip gets "broll" (a clip id) and "brollAt" (the exact 2-5 words of that line where the clip starts). Clips that exist, never invent another id: {json.dumps((load(BROLL) or {}).get('clips', []), ensure_ascii=False)}
What the LinkedAI research found this week (use a real complaint as the problem only if it is quoted there; never name a competitor): {linkedai_notes()}
Past promos (use a different problem and a different hook): {json.dumps([{'title': i['title'], 'hook': i.get('hook')} for i in state['ideas'] if i.get('promo')][-6:])}

WHAT HIS REAL RETENTION NUMBERS TAUGHT (TikTok GO, from his own videos; OBEY it, it outranks the viral videos and the research below):
{lessons_text()}
MOSTLY PROVEN, A LITTLE NEW: at least 5 of the 7 scripts must lean on the KEEP list (hooks, structure, topics that held people). Exactly 1 or 2 scripts are experiments from TRY NEXT (or your own idea if TRY NEXT is empty): set "test": true and "testing": "one sentence: what this video tests". Something on the STOP list, or anything that clearly failed twice, is never repeated the same way. All other scripts have "test": false.

Latest review: headline: {rev.get('headline','')}; doMore: {rev.get('doMore')}; stopDoing: {rev.get('stopDoing')}
Latest research: {json.dumps(res.get('items', []))[:3500]}
This week's viral videos in his niche (posted in the last 7 days, so this is what people want right now). Base most scripts on one of these: copy the angle, hook style and structure, then make it Omar's own personal version on one of his 4 pillars. Never copy their words or claim their story: {json.dumps(state.get('refsForWriter', []), ensure_ascii=False)[:9000]}
This week's Sunday research report (use its findings about hooks, psychology, structure and what to film; if it conflicts with the rules above, the rules win. Its film ideas often break his rules: never copy a "Comment X" / "Follow" call to action, a command hook ("Stop doing X"), or a brain/science claim it took from a YouTube video; leave the science out or write [verify source]): {sunday_report()}
Recent ideas (don't repeat; lean toward what he approved/did, avoid what he skipped): {json.dumps(recent)}

His format rules (follow exactly):
{fmt}

Write like a real 20-year-old talking: vary sentence length hard, contractions, plain words, no AI tells (no "Here's the thing", "game-changer", "unlock", "journey", em-dashes, "It's not X, it's Y", tidy summaries).

Return JSON only: {{"strategy":"one line on why these 3 angles","ideas":[
 {{"title":"","why":"1-2 sentences tied to the review or research","hookFamily":"","length":30,"onScreen":"",
   "pillar":"Deen|Money|Body|Urgency","filmFormat":"script|react","compare":false,"promo":false,
   "place":"room|gym|masjid|street|car|other","where":"exact spot and what is behind him","homeBackup":"how to film it in his room if he can't go (empty when place is room)","wear":"what to wear",
   "scenes":[{{"label":"Hook","time":"0-3s","line":"","delivery":"","show":"what the viewer sees: his face, or a clip he can film himself","broll":"promo only: clip id or empty","brollAt":"promo only: exact words where the clip starts"}}, ...4-5 scenes (3-5 for a comparison; the promo may have 6), last one = takeaway],
   "captionLine":"one specific line, no hashtags","tags":["#tag1","#tag2"],
   "whyThisOne":"one sentence on the mechanism","score":7,"test":false,"testing":"only when test is true: what this video tests",
   "sources":[{{"title":"","url":""}}]}} x7 ]}}"""
    t, _ = G.generate(prompt, SYSTEM, json_out=True, temperature=0.9)
    return G.parse_json(t)


def formatted(letter, idea):
    out = [f"**VERSION {letter} - {idea['hookFamily']} (~{idea['length']}s)**",
           f"- **Why this one:** {idea.get('whyThisOne','')}",
           f"- **On-screen text (first 3-5s):** {idea['onScreen']}"]
    out.append("- **How to film it:** hook, then the middle in one go, then the last line. Need to stop? Say the last sentence again before you carry on, so your voice matches.")
    if idea.get("where"):
        out.append(f"- **Where to film:** {idea['where']}")
    if idea.get("homeBackup"):
        out.append(f"- **Can't go there?** {idea['homeBackup']}")
    if idea.get("wear"):
        out.append(f"- **Wear:** {idea['wear']}")
    out.append("")
    for n, s in enumerate(idea["scenes"], 1):
        out += [f"**Scene {n} - {s['label']} ({s['time']})**", f"> {s['line']}", "", f"*Delivery:* {s.get('delivery', '')}", ""] + ([f"*Show:* {s['show']}", ""] if s.get("show") else []) + ([f"*B-roll (TikTok GO adds it):* {s['broll']}, starting on \"{s['brollAt']}\"", ""] if s.get("broll") else []) + [""]
    out += [f"**Last line:** \"{idea['scenes'][-1]['line']}\"", ""]
    if idea.get("hooksToTest"):   # Omar wants ONE hook per script (Dec 26 2026): no empty heading when there are none
        out += ["- **Hooks to test:**"] + [f"  - {h}" for h in idea["hooksToTest"][:3]]
    out += [f"- **Caption:** {idea['caption']}"]
    if idea.get("promo"):
        out += ["- **Before you post:** in More options, turn on the content disclosure and pick **Your brand**. TikTok can hide a promo that isn't marked."]
    return "\n".join(out)


def place_of(r):
    return str(r.get("place") or "room").strip().lower() or "room"


def film_plan(ideas):
    """One line per place, for the brief: what to film where, in order."""
    names = {"room": "In your room"}
    by = {}
    for i in ideas:
        by.setdefault(i.get("place") or "room", []).append(i["title"])
    return [f"{names.get(p, 'At the ' + p if p != 'other' else 'Somewhere else')}: {', '.join(t)}" for p, t in by.items()]


def linkedai_notes():
    try:
        t = open(os.path.join(ROOT, "data", "research-dept", "linkedai", "latest.md"), encoding="utf-8").read()
    except Exception:
        return "(none)"
    return "\n\n".join(s[:2500] for s in re.split(r"(?m)^## ", t)[1:] if s[:2] == "3.")[:2500] or "(none)"


def check_promo(rows, strict=True):
    """Exactly one LinkedAI promo with B-roll cues TikTok GO can really place. strict=False (last try) never blocks the other 6 scripts."""
    clips = {c["id"] for c in (load(BROLL) or {}).get("clips", [])}
    promos = [r for r in rows if r.get("promo")]
    for r in promos[1:]:
        r["promo"] = False
    bad = [] if promos else ["no LinkedAI promo"]
    for r in promos[:1]:
        r["test"] = False
        good = 0
        for n, s in enumerate(r.get("scenes", [])):
            line, at = str(s.get("line") or ""), str(s.get("brollAt") or "").strip()
            if n == 0 or s.get("broll") not in clips:      # his face carries the hook
                s["broll"] = s["brollAt"] = ""
                continue
            if not at or at.lower() not in line.lower():
                s["brollAt"] = " ".join(line.split()[:4])
            good += 1
        text = " ".join(str(s.get("line") or "") for s in r.get("scenes", []))
        if good < 3: bad.append(f"promo has {good} B-roll clips, needs 3+")
        if "linkedai" not in text.lower(): bad.append("promo never says LinkedAI")
        if not OWNER.search(text): bad.append("promo doesn't say he built it")
        if PRIVATE.search(text + str(r.get("captionLine"))): raise ValueError("promo contains a private detail")
    for r in rows:
        if not r.get("promo"):
            for s in r.get("scenes", []):
                s.pop("broll", None); s.pop("brollAt", None)
    if bad and strict:
        raise ValueError("; ".join(bad))
    return bad


def smooth_step(raw):
    """One extra free call: read each script out loud and join the lines (Omar, Dec 28: "still a bit choppy"). Any problem = keep the original."""
    rows = raw.get("ideas") or []
    send = [{"n": n, "lines": [s.get("line", "") for s in r.get("scenes", [])], "keepWords": [s.get("brollAt") for s in r.get("scenes", []) if s.get("brollAt")]} for n, r in enumerate(rows)]
    prompt = f"""These are TikTok scripts a 20-year-old says to the camera. Read each one OUT LOUD as one person talking to one friend. Fix only the flow, so it sounds like one thought from start to end instead of a list of separate lines:
- Join short sentences that belong together. No more than one very short sentence (under 5 words) per script.
- Each line must pick up something from the line before it (the same word, a "because", "but" or "so", or the answer to what was just raised). Don't start two lines in a row the same way.
- Cut any line that repeats the hook or could be removed without anyone noticing.
- Keep his meaning, every fact, name, number, [bracket] and [verify source]. Add no facts. Keep plain words and contractions. Never make a script longer.
- Keep the same number of lines in the same order. The first line stays the hook. Copy every phrase in "keepWords" word for word.
Scripts: {json.dumps(send, ensure_ascii=False)}
Return JSON only: {{"scripts":[{{"n":0,"lines":["..."]}}]}}"""
    try:
        t, _ = G.generate(prompt, SYSTEM, json_out=True, temperature=0.4)
        out = {int(x["n"]): x["lines"] for x in G.parse_json(t)["scripts"]}
    except Exception as e:
        print("smooth pass skipped:", str(e)[:150], flush=True)
        return raw
    done = 0
    for n, r in enumerate(rows):
        sc, new = r.get("scenes", []), out.get(n) or []
        old_txt = " ".join(str(s.get("line", "")) for s in sc)
        new_txt = " ".join(str(x) for x in new)
        facts = lambda t: set(re.findall(r"\d+(?:[.,]\d+)*|\[[^\]]+\]", t))
        if len(new) != len(sc) or not all(isinstance(x, str) and x.strip() for x in new) or facts(new_txt) != facts(old_txt) \
                or len(new_txt.split()) > 1.1 * len(old_txt.split()) + 3 or any(s.get("brollAt") and s["brollAt"].lower() not in x.lower() for s, x in zip(sc, new)):
            continue
        for s, x in zip(sc, new):
            s["line"] = x.strip()
        done += 1
    print(f"smooth pass: {done} of {len(rows)} scripts", flush=True)
    return raw


def build_ideas(raw, state, strict=True):
    used = {i["id"] for i in state["ideas"]}
    n = 1
    ideas = []
    missing = check_promo(raw["ideas"][:N_SCRIPTS], strict)
    if missing:
        print("promo not perfect, kept going:", missing, flush=True)
    # Same place together, his room first, so the cards are already in filming order.
    rows = sorted(raw["ideas"][:N_SCRIPTS], key=lambda r: (place_of(r) != "room", place_of(r)))
    for k, r in enumerate(rows):
        scenes = [s for s in r.get("scenes", []) if s.get("line")]
        if not (3 if r.get("compare") else 4) <= len(scenes) <= 7:
            raise ValueError(f"idea {k+1} has {len(scenes)} scenes")
        tags = [t if t.startswith("#") else "#" + t for t in (r.get("tags") or [])][:2]
        while f"tiktok-{TODAY}-{n}" in used:
            n += 1
        iid = f"tiktok-{TODAY}-{n}"; used.add(iid)
        idea = {"id": iid, "title": r["title"], "hook": scenes[0]["line"], "why": r.get("why", ""),
                "format": f"Talking head {r.get('length', 30)}s", "hookFamily": r.get("hookFamily", ""),
                "length": int(r.get("length", 30)), "onScreen": r.get("onScreen", ""), "scenes": scenes,
                "hooksToTest": (r.get("hooksToTest") or [])[:3],
                "caption": f"{re.sub(r'#\\S+', '', r.get('captionLine','')).strip()} {TAGS} {' '.join(tags)}".strip(),
                "script": "\n\n".join(s["line"] for s in scenes),
                "whyThisOne": r.get("whyThisOne", ""), "score": int(r.get("score", 6)),
                "sources": [s for s in (r.get("sources") or []) if s.get("url")], "status": "pending",
                "createdAt": ISO, "madeBy": "gemini", "pillar": r.get("pillar", ""), "hooksToTest": [],
                "filmDay": str(TODAY), "test": bool(r.get("test")) and sum(1 for q in rows[:k] if q.get("test")) < 2, "testing": str(r.get("testing") or "")[:200],
                "place": place_of(r), "compare": bool(r.get("compare")), "promo": bool(r.get("promo")),
                **{f: str(r.get(f) or "").strip()[:240] for f in ("where", "homeBackup", "wear")}}
        if idea["place"] == "room":
            idea["homeBackup"] = ""
        elif not idea["homeBackup"]:
            idea["homeBackup"] = "Film it in your room, standing up, with a different background from the others."
        if idea["test"]:
            idea["why"] = f"TEST - {idea['testing'] or 'something new'}. " + idea["why"]
        if r.get("filmFormat") == "react":
            idea["format"] = "React"
        if idea["promo"]:
            idea["title"] = idea["title"] if re.match(r"promo", idea["title"], re.I) else "PROMO: " + idea["title"]
            idea["format"] = f"LinkedAI promo {idea['length']}s"
            idea["brollLibrary"] = "linkedai"
        idea["formatted"] = formatted(LETTERS[k], idea)
        idea.pop("whyThisOne")
        ideas.append(idea)
    faith = sum(1 for i in ideas if FAITH.search(i["script"] + " " + i["title"]))
    fams = {i["hookFamily"].lower() for i in ideas}
    if len(ideas) != N_SCRIPTS or faith > 3 or len(fams) < 5:
        raise ValueError(f"rule check failed: {len(ideas)} ideas, {faith} faith, {len(fams)} hook families")
    return ideas


def ideas_from_refs(refs, state):
    """Today's scripts = Omar's version of each verified viral reference (same structure, his words). No Gemini call."""
    used = {i["id"] for i in state["ideas"]}
    n, ideas = 1, []
    for r in refs:
        v = r["yourVersion"]
        while f"tiktok-{TODAY}-{n}" in used:
            n += 1
        iid = f"tiktok-{TODAY}-{n}"; used.add(iid)
        b = r.get("breakdown") or {}
        ideas.append({"id": iid, "title": v.get("title") or r["title"], "hook": v["scenes"][0]["line"],
                      "why": f"Same structure as {r['creator']}'s video ({r['views']:,} views on {r['platform'].title()}). {b.get('watchedToEnd', '')}"[:400],
                      "format": f"Talking head {v.get('length', 30)}s", "hookFamily": v.get("hookFamily", ""),
                      "length": int(v.get("length") or 30), "onScreen": v.get("onScreen", ""), "scenes": v["scenes"],
                      "hooksToTest": (v.get("hooksToTest") or [])[:3], "caption": v["caption"], "script": v["script"],
                      "formatted": v["formatted"], "score": 8, "refKey": r["key"],
                      "sources": [{"title": f"Reference: {r['creator']} ({r['views']:,} views)", "url": r["url"]}],
                      "status": "pending", "createdAt": ISO, "madeBy": "gemini (watched the reference)"})
    return ideas


def brief(state, ideas):
    approved = [i for i in state["ideas"] if i.get("status") == "approved"]
    pending = sum(1 for i in state["ideas"] if i.get("status") == "pending") + len(ideas)
    rev = state.get("review") or {}
    best = max(ideas, key=lambda i: i["score"])
    return {"date": str(TODAY), "createdAt": ISO,
            "headline": (rev.get("headline") or f"{len(ideas)} new scripts for {TODAY:%A}")[:90],
            "summary": f"{rev.get('summary','')} Today's best new idea: {best['title']}.".strip(),
            "filmToday": film_plan(ideas) if ideas else [f"{i['title']} — {i['hook']}" for i in approved[:2]] + [f"{best['title']} — {best['hook']}"],
            "approvals": [f"{pending} scripts waiting for your review"] + [f"Waiting on Omar: {i['title']}" for i in approved[:5]],
            "notes": ["Written by the Gemini team (free tier), not Claude."]}


def main():
    state, metrics = load(STATE), load(METRICS, {})
    fmt = open(FORMAT, encoding="utf-8").read()
    patch = {"team": "tiktok", "at": ISO, "log": [], "agents": {}}
    nxt = (NOW + datetime.timedelta(days=1)).strftime("%Y-%m-%dT14:41:00Z")
    # Viral references: researched in small hourly chunks since 3:52 AM (viral_refs.py), joined here with no Gemini call.
    refs, inbox, note, learned = VR.assemble(state)
    patch["refCreatorsLearned"] = learned
    patch["viralRefs"] = {"date": str(TODAY), "createdAt": ISO, "items": refs, "note": note}
    patch["refInboxDone"] = inbox
    patch["log"].append({"t": ISO, "agent": "Reference Scout", "msg": note})
    errors = {}   # one step failing (usually Gemini quota) must never stop the rest from saving
    if RESEARCH_DAY:
        try:
            patch["review"] = review_step(state, metrics)
            state["review"] = patch["review"]
            patch["log"].append({"t": ISO, "agent": "Performance Reviewer", "msg": patch["review"].get("headline", "Review done")})
        except Exception as e:
            errors["reviewer"] = f"Review skipped today: {str(e)[:120]}"; print("review failed:", e, flush=True)
    pending = sum(1 for i in state["ideas"] if i.get("status", "pending") == "pending")
    # New scripts come every Saturday even if last week's were never approved; the check only stops a second set on the same day.
    write_now = WRITE_DAY and not any(str(i.get("id", "")).startswith(f"tiktok-{TODAY}-") for i in state["ideas"])
    if not write_now:
        ideas, raw = [], {"strategy": "No new scripts today: 7 come every Saturday morning for film day" + (f" ({pending} still pending)" if pending else "")}
        rd = "Waiting for Saturday"
    elif False and refs:   # old daily path: scripts built straight from viral refs (kept for reference) the old web research + plain scripts (saves 2 Gemini calls)
        patch["research"] = {"date": str(TODAY), "createdAt": ISO, "items": [
            {"title": r["title"] or r["yourVersion"].get("title", ""), "creator": r["creator"], "url": r["url"],
             "metric": f"{r['views']:,} views (checked on {r['platform'].title()})", "whyItWorks": (r["breakdown"].get("watchedToEnd") or "")[:300]}
            for r in refs]}
        ideas = ideas_from_refs(refs, state)
        raw = {"strategy": f"Built today's scripts on {len(refs)} real viral videos (see Viral references)"}
        rd = f"Viral references: {note}"
    else:
        state["refsForWriter"] = week_refs(state, refs)
        if RESEARCH_DAY:
            try:
                patch["research"] = research_step(state, metrics)
                state.setdefault("research", []).insert(0, patch["research"])
                patch["log"].append({"t": ISO, "agent": "Analyst", "msg": f"Found {len(patch['research']['items'])} things working right now"})
            except Exception as e:
                errors["analyst"] = f"Research skipped today: {str(e)[:120]}"; print("research failed:", e, flush=True)
        n_refs = len(state["refsForWriter"])
        rd = f"Used {n_refs} viral videos from this week's runs and the Sunday research report" if n_refs else "No verified viral videos this week: used the Sunday research report"
        last_err = None
        for attempt in range(3):
            try:
                raw = write_step(state, fmt)
                build_ideas(copy.deepcopy(raw), state, strict=attempt < 2)      # rules first, then one flow pass on scripts that already pass
                ideas = build_ideas(smooth_step(raw), state, strict=attempt < 2)
                break
            except Exception as e:
                last_err = e; print("retrying write:", e, flush=True)
        else:
            ideas, raw = [], {"strategy": "No scripts today (Gemini unavailable)"}
            errors["copywriter"] = f"Couldn't write scripts today: {str(last_err)[:120]}"
    patch["ideas"] = ideas
    try:
        patch["brief"] = brief(state, ideas)
    except Exception as e:
        print("brief failed:", e, flush=True)
    patch["log"] += [{"t": ISO, "agent": "Strategist", "msg": raw.get("strategy", "Picked 3 angles")[:200]},
                     {"t": ISO, "agent": "Copywriter", "msg": f"Wrote {len(ideas)} scripts: " + "; ".join(i["title"] for i in ideas)}]
    for aid, doing in [("reviewer", rd), ("analyst", rd), ("strategist", raw.get("strategy", "")[:120]),
                       ("copywriter", f"Wrote {len(ideas)} scripts" + (" from viral references" if refs else " (fallback, no references)")),
                       ("scout", note)]:
        patch["agents"][aid] = {"status": "error" if aid in errors else "ok", "doing": errors.get(aid, doing), "lastRun": ISO, "nextRun": nxt}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(patch, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Wrote", OUT, "-", ", ".join(i["title"] for i in ideas))


if __name__ == "__main__":
    main()
