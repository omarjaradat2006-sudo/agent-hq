"""All-week research for the Agent HQ teams (Gemini free tier, Oracle server). Same pattern as viral_refs.py and
cheap_growth.py: many SMALL hourly chunks instead of one big weekly run, so no key ever gets hit all at once.

  research.py chunk <team>     cron, a few times a day per team (after the 3 AM quota reset). Does ONE small piece:
                               read one paper, watch one video, check one repo or page, or review our own logs/stats.
                               Finding things is free (arXiv, YouTube's own search page, GitHub API, Hacker News API,
                               our files); Gemini only reads the one item (max 2 calls, Flash-Lite first, team's own key).
                               Saves a note to ~/research/<team>/notes/. Anything already read is skipped.
  research.py status [team]    what's saved this week, per team (for Omar over SSH)
  research.py usage            Gemini calls today per key, budgets and what the guard is doing
  digest(team)                 used by team.py on the team's delivery day: the week's notes as evidence (no Gemini)

Teams and keys (each team uses ONLY its own key for research; no own key = chunk skips, 0 calls):
  lab -> GEMINI_API_KEY_RND, opps -> GEMINI_API_KEY_OPPS, linkedai -> GEMINI_API_KEY_LINKEDIN,
  tiktok -> GEMINI_API_KEY_TIKTOK, youtube -> GEMINI_API_KEY_YOUTUBE, repos -> GEMINI_API_KEY_REPOS

Quota guard (per key, per quota day = midnight Pacific / 3 AM Toronto), counted by gemini.py for EVERY job on the key:
  room = budget - reserve (calls kept for that key's daily jobs and delivery)
  used < 60% of room: normal chunk (max 2 calls) | 60-85%: only every other hour, 1 call | over 85%: stop until 3 AM
  Every model out of daily quota on the key: stop until 3 AM.
  Budgets learn from ~/logs/gemini_usage.json: a key that ran out on 2 of the last 7 days gets -20%; 7 clean days +10%.
Nothing here posts, buys, trades or messages anyone. Zero Claude.
"""
import base64, datetime, hashlib, html as H, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(__file__))
import gemini as G

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RES = os.path.expanduser(os.environ.get("RESEARCH_DIR", "~/research"))
LOGS = os.path.expanduser(os.environ.get("LOGS_DIR", "~/logs"))
BUDGETS = os.path.join(RES, "budgets.json")
TZ = ZoneInfo("America/Toronto")
NOW = datetime.datetime.now(datetime.timezone.utc)
ISO = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
TODAY = NOW.astimezone(TZ).date()
HOUR = NOW.astimezone(TZ).hour
WEEK_DAYS = 7
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"

Y = str(TODAY.year)

# Each team: its key, what it studies, the free finders it rotates through, its daily budget and how many calls to keep
# free for the key's other jobs. "reserve" counts calls the key's OTHER jobs make later the same quota day.
TEAMS = {
    "lab": dict(name="R&D Lab", key="GEMINI_API_KEY_RND", deliver="Mon", budget=24, reserve=0, reserve_deliver=3,
        focus="upgrades for Omar's whole automated system: running AI agents and video automation on a free Gemini tier on one "
              "2-CPU ARM server, reliability (failed jobs, alerts), cheaper/faster rendering, new formats for his businesses",
        tasks=[("logs", "our own errors and failed jobs"), ("arxiv", "LLM agents cost efficiency"),
               ("github", "gemini api rate limit queue"), ("hn", "self-hosted cron monitoring"),
               ("youtube", f"AI automation faceless youtube channel {Y}"), ("arxiv", "LLM inference small models efficient"),
               ("github", "ffmpeg video rendering automation python"), ("hn", "gemini api free tier"),
               ("logs", "quota and rate limits"), ("github", "ntfy notifications self-hosted alerts"),
               ("youtube", "AI agents automate small business"), ("hn", "AI agents production lessons"),
               ("arxiv", "automatic video generation short form")]),
    "opps": dict(name="AI Opportunities", key="GEMINI_API_KEY_OPPS", deliver="Wed", budget=24, reserve=0, reserve_deliver=3,
        focus="real, current, halal ways a Canadian university student with little money and time makes money with AI "
              "(creator reward programs, AI-built products, local business AI services, faceless content), with proof of earnings",
        tasks=[("hn", "AI side project revenue"), ("youtube", f"how I make money with AI {Y} real income"),
               ("hn", "Show HN AI tool paying customers"), ("youtube", "AI side hustle honest results month"),
               ("hn", "indie hacker AI SaaS MRR"), ("youtube", "AI automation agency small business clients"),
               ("hn", "creator rewards program earnings"), ("youtube", "faceless channel AI earnings proof"),
               ("web", f"make money with AI student Canada {Y} case study income"), ("web", f"Whop Content Rewards clipping earnings {Y}"),
               ("web", f"AI automation agency first client small business {Y}"), ("web", f"sell AI tool Chrome extension revenue indie {Y}")]),
    "linkedai": dict(name="LinkedAI", key="GEMINI_API_KEY_LINKEDIN", deliver="Tue", budget=24, reserve=0, reserve_deliver=2,
        focus="getting installs and paid conversions for LinkedAI, a freemium Chrome extension for LinkedIn job seekers "
              "(outreach messages, tailored resume and cover letter): competitors, their pricing, complaints and marketing",
        tasks=[("stats", "LinkedAI Chrome Web Store numbers"), ("page", "https://www.tealhq.com/pricing"),
               ("youtube", "best AI resume builder chrome extension review"), ("page", "https://simplify.jobs/"),
               ("hn", "LinkedIn job search tool"), ("page", "https://www.careerflow.ai/pricing"),
               ("youtube", "LinkedIn outreach AI tool review"), ("page", "https://www.jobscan.co/pricing"),
               ("github", "linkedin chrome extension ai"), ("page", "https://aiapply.co/"),
               ("youtube", "chrome extension marketing first 1000 users"), ("page", "https://www.kickresume.com/en/pricing/")]),
    "tiktok": dict(name="TikTok", key="GEMINI_API_KEY_TIKTOK", deliver="Fri", budget=26, reserve=2, reserve_deliver=2,
        focus="growing Omar's TikTok: sit-down talking videos on self-improvement for young guys and living life the Islamic "
              "way (most NOT about Islam); what makes talking-head creators in this niche grow, hooks, retention, posting",
        tasks=[("stats", "our TikTok stats"), ("youtube", f"how talking head creators grow on TikTok {Y}"),
               ("youtube", "self improvement creator young men discipline talking video"),
               ("youtube", f"TikTok algorithm {Y} retention hooks explained"),
               ("youtube", "muslim self improvement content creator advice"),
               ("youtube", "short form video hook storytelling breakdown")]),
    "youtube": dict(name="YouTube", key="GEMINI_API_KEY_YOUTUBE", deliver="Sat", budget=26, reserve=6, reserve_deliver=2,
        focus="Omar's two faceless YouTube channels: Bounce Theory (satisfying physics simulation Shorts, marble races, "
              "'what if' physics facts) and Ambient Escape (long sleep/rain/fire ambience, Islamic reminder and explainer "
              "Shorts); what wins on other channels, and what our own stats and errors say",
        tasks=[("stats", "our two channels' stats"), ("youtube", "satisfying physics simulation shorts"),
               ("youtube", "marble race shorts viral"), ("logs", "Bounce Theory and Ambient Escape batch errors"),
               ("youtube", "rain sounds for sleeping 10 hours"), ("youtube", "islamic reminder shorts animation"),
               ("youtube", "how faceless shorts channels grow analytics"), ("youtube", "what if physics shorts")]),
    "repos": dict(name="GitHub Scout", key="GEMINI_API_KEY_REPOS", deliver="Thu", budget=24, reserve=4, reserve_deliver=3,
        focus="free, open-source GitHub repos that make Omar's work easier or cheaper (video automation, CPU text to speech, "
              "YouTube/TikTok automation, Python simulation, MCP servers, AI agent tools), checked for being alive, licence and safety",
        tasks=[("request", "Omar's open repo requests"), ("github", "text to speech cpu open source"),
               ("hn", "Show HN open source"), ("github", "youtube shorts automation python"),
               ("request", "Omar's open repo requests"), ("github", "mcp server"),
               ("github", "physics simulation python pygame"), ("hn", "open source AI agent framework")]),
}
DAY_I = {"Mon": 0, "Tue": 1, "Wed": 2, "Thu": 3, "Fri": 4, "Sat": 5, "Sun": 6}

NOTE_SYSTEM = ("You are a careful research assistant for Omar's Agent HQ. You read ONE source and pull out only what it "
               "really says. Never invent numbers, names, prices or links. If the source is thin or off-topic, say so and "
               "give it a low usefulness score.")


# ---------------------------------------------------------------- small helpers
def rjson(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def wjson(p, obj):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    json.dump(obj, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def say(team, msg):
    print(f"{time.strftime('%F %T')} research[{team}]: {msg}", flush=True)


def get(url, timeout=25, headers=None, limit=600000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(limit).decode("utf-8", "ignore")


def get_json(url, timeout=25, headers=None):
    return json.loads(get(url, timeout, headers))


def page_text(url, limit=6000):
    try:
        raw = get(url, timeout=25)
    except Exception as e:
        return "", str(e)[:120]
    title = H.unescape((re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I) or [None, ""])[1]).strip()
    raw = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav)[^>]*>.*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", raw))).strip()[:limit], title


def item_id(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12]


def tdir(team):
    return os.path.join(RES, team)


def tstate(team):
    return rjson(os.path.join(tdir(team), "state.json"), {}) or {}


def save_tstate(team, st):
    wjson(os.path.join(tdir(team), "state.json"), st)


# ---------------------------------------------------------------- free finders (no Gemini)
def find_arxiv(q, seen):
    url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": f"all:{q}", "max_results": 10, "sortBy": "submittedDate", "sortOrder": "descending"})
    xml = get(url, timeout=40)
    for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
        link = (re.search(r"<id>(.*?)</id>", e) or [None, ""])[1].strip()
        title = re.sub(r"\s+", " ", (re.search(r"<title>(.*?)</title>", e, re.S) or [None, ""])[1]).strip()
        abst = re.sub(r"\s+", " ", (re.search(r"<summary>(.*?)</summary>", e, re.S) or [None, ""])[1]).strip()
        iid = item_id("arxiv", link)
        if link and abst and iid not in seen:
            return {"kind": "paper", "id": iid, "url": link, "title": title, "text": abst[:3000]}
    return None


def youtube_ids(q):
    """YouTube's own public search page: no key, no quota (same trick as the trading Research Lab)."""
    html = get("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, "hl": "en"}), timeout=30)
    ids = re.findall(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"', html) or re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', html)
    ids = list(dict.fromkeys(ids))
    yk = os.environ.get("YOUTUBE_API_KEY")
    if not ids and yk:
        res = get_json("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(
            {"part": "snippet", "q": q, "type": "video", "maxResults": 8, "relevanceLanguage": "en", "key": yk}))
        ids = [it["id"]["videoId"] for it in res.get("items", []) if it.get("id", {}).get("videoId")]
    if not ids:
        for _, url, _ in G.web_search(q + " site:youtube.com", 10):
            m = re.search(r"(?:v=|youtu\.be/|/shorts/)([A-Za-z0-9_-]{11})", url)
            if m:
                ids.append(m.group(1))
        ids = list(dict.fromkeys(ids))
    return ids


def find_youtube(q, seen):
    for vid in youtube_ids(q)[:12]:
        iid = item_id("yt", vid)
        if iid in seen:
            continue
        try:   # oEmbed proves the video is real and public; gives title + channel
            j = get_json("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"))
        except Exception:
            continue
        return {"kind": "video", "id": iid, "url": f"https://www.youtube.com/watch?v={vid}", "title": j.get("title", ""),
                "author": j.get("author_name", "")}
    return None


def gh(url):
    h = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    return get_json(url, headers=h)


def repo_item(it):
    readme = ""
    try:
        rd = gh(f"https://api.github.com/repos/{it['full_name']}/readme")
        readme = base64.b64decode(rd.get("content", "")).decode("utf-8", "ignore")
        readme = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)|\s+", " ", readme)[:3500]
    except Exception:
        pass
    facts = (f"{it['full_name']} | {it['stargazers_count']} stars | licence {(it.get('license') or {}).get('spdx_id') or 'none'} | "
             f"last push {it.get('pushed_at', '')[:10]} | {it.get('language') or ''} | open issues {it.get('open_issues_count')} | "
             f"archived {it.get('archived')}\n{it.get('description') or ''}")
    return {"kind": "repo", "id": item_id("gh", it["full_name"]), "url": it["html_url"], "title": it["full_name"],
            "facts": facts, "text": facts + "\nREADME: " + readme}


def find_github(q, seen):
    cutoff = (NOW - datetime.timedelta(days=365)).strftime("%Y-%m-%d")
    for qual in (f" stars:>50 pushed:>{cutoff}", " stars:>10"):
        res = gh("https://api.github.com/search/repositories?" + urllib.parse.urlencode(
            {"q": q + qual, "sort": "stars", "order": "desc", "per_page": 15}))
        for it in res.get("items", []):
            if item_id("gh", it["full_name"]) not in seen:
                return repo_item(it)
        time.sleep(7)
    return None


def find_hn(q, seen):
    res = get_json("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode(
        {"query": q, "tags": "story", "numericFilters": f"created_at_i>{int(NOW.timestamp()) - 365 * 86400},points>5"}))
    for h in res.get("hits", []):
        url = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        iid = item_id("hn", h["objectID"])
        if iid in seen:
            continue
        text, _ = page_text(url) if h.get("url") else ("", "")
        comments = ""
        try:   # the top comments are often the most useful part (real experience, real numbers)
            it = get_json(f"https://hn.algolia.com/api/v1/items/{h['objectID']}")
            kids = sorted(it.get("children", []), key=lambda c: -len(c.get("text") or ""))[:6]
            comments = " | ".join(re.sub(r"<[^>]+>", " ", H.unescape(c.get("text") or ""))[:500] for c in kids)
        except Exception:
            pass
        if not text and not comments:
            continue
        return {"kind": "article", "id": iid, "url": url, "title": h.get("title", ""),
                "discussion": f"https://news.ycombinator.com/item?id={h['objectID']}", "points": h.get("points"),
                "text": f"{text[:4000]}\n\nHacker News comments ({h.get('points')} points): {comments[:3000]}"}
    return None


def find_page(url, seen):
    """A competitor page: re-read at most once a week (pricing and features change)."""
    iid = item_id("page", url, TODAY.isocalendar()[1])
    if iid in seen:
        return None
    text, title = page_text(url, 7000)
    if len(text) < 300:
        return None
    return {"kind": "page", "id": iid, "url": url, "title": title or url, "text": text}


def find_request(_q, seen):
    """GitHub Scout: the oldest open repo request Omar typed, one candidate repo per chunk, compared over the week."""
    st = rjson(os.path.join(ROOT, "data", "repos", "state.json"), {}) or {}
    reqs = [r for r in st.get("requests", []) if r.get("status") != "answered"]
    for r in reqs:
        words = [w for w in re.findall(r"[a-z0-9+#.]+", r.get("text", "").lower()) if len(w) > 2][:4]
        if not words:
            continue
        try:
            item = find_github(" ".join(words), seen) or find_github(" ".join(words[:2]), seen)
        except Exception:
            item = None
        if item:
            item["request"] = r.get("text", "")[:300]
            return item
    return None


def own_logs(team, what):
    """Our own errors: the last 3 days of '!!' lines and quota hits. One note a day."""
    iid = item_id("logs", team, TODAY)
    lines = []
    for d in range(3):
        day = TODAY - datetime.timedelta(days=d)
        p = os.path.join(LOGS, f"{day}.log")
        if not os.path.exists(p):
            continue
        for ln in open(p, encoding="utf-8", errors="ignore"):
            if re.search(r"^!!|failed|Traceback|Error:|could not", ln):
                if team == "youtube" and not re.search(r"bounce|ambient|render|upload|lineup|youtube|footage", ln, re.I):
                    continue
                lines.append(f"{day} {ln.strip()[:220]}")
    q = os.path.join(LOGS, "quota.log")
    quota = []
    if os.path.exists(q):
        quota = [ln.strip() for ln in open(q, encoding="utf-8", errors="ignore").readlines()[-400:]]
    from collections import Counter
    qsum = Counter(" ".join(x.split()[i] for i in (0, 3, 5, 7) if i < len(x.split())) for x in quota)
    usage = {d: {k: {"ok": v.get("ok"), "refused": v.get("refused"), "jobs": v.get("jobs")} for k, v in day.items()}
             for d, day in list(G.usage_all().items())[-3:]}
    text = ("Error lines (last 3 days, most recent last):\n" + "\n".join(list(dict.fromkeys(lines))[-120:])
            + "\n\nQuota refusals (date kind key job: count):\n" + "\n".join(f"{k}: {n}" for k, n in qsum.most_common(40))
            + "\n\nGemini calls per key per quota day:\n" + json.dumps(usage)[:3000])
    return {"kind": "logs", "id": iid, "url": "", "title": f"Our own logs: {what}", "text": text[:14000]}


def own_stats(team, what):
    """Our own numbers, once a day: TikTok/YouTube metrics files, LinkedAI's Chrome Web Store numbers."""
    iid = item_id("stats", team, TODAY)
    parts = []
    if team == "tiktok":
        parts.append("metrics: " + json.dumps(rjson(os.path.join(ROOT, "data/tiktok/metrics.json"), {}))[:9000])
        hist = rjson(os.path.join(ROOT, "data/tiktok/history.json"), {})
        parts.append("history (newest first): " + json.dumps(hist)[:5000])
    elif team == "youtube":
        parts.append("metrics: " + json.dumps(rjson(os.path.join(ROOT, "data/youtube/metrics.json"), {}))[:9000])
        for f in ("bounce_report.json", "ambient_report.json"):
            parts.append(f + ": " + json.dumps(rjson(os.path.join(ROOT, "data/youtube", f), {}))[:2500])
    elif team == "linkedai":
        try:
            import cheap_growth
            parts.append("Chrome Web Store now: " + json.dumps(cheap_growth.store_stats()))
        except Exception as e:
            parts.append(f"store stats unavailable: {e}")
        s = rjson(os.path.join(ROOT, "data/linkedai/state.json"), {}) or {}
        parts.append("earlier store readings: " + json.dumps(s.get("cheapGrowthStore", [])[:8]))
        parts.append("what Omar tried from Cheap Growth: " + json.dumps(s.get("cheapGrowthTried", [])[:15])[:3000])
    text = "\n\n".join(parts)
    if len(text) < 80:
        return None
    return {"kind": "stats", "id": iid, "url": "", "title": what, "text": text[:16000]}


def find_web(q, seen):
    """Free web search (DuckDuckGo/Bing public pages, no key, no Gemini call): first unseen result with real text."""
    for title, url, snip in G.web_search(q, 8):
        if re.search(r"(youtube\.com|tiktok\.com|instagram\.com|facebook\.com|x\.com|twitter\.com|reddit\.com)/", url):
            continue   # these pages don't give readable text to a plain fetch
        iid = item_id("web", url)
        if iid in seen:
            continue
        try:
            text, t2 = page_text(url, 7000)
        except Exception:
            continue
        if len(text) < 400:
            continue
        return {"kind": "page", "id": iid, "url": url, "title": t2 or title or url, "text": text}
    return None


FINDERS = {"arxiv": find_arxiv, "youtube": find_youtube, "github": find_github, "hn": find_hn, "page": find_page,
           "request": find_request, "web": find_web}


# ---------------------------------------------------------------- quota guard
def budgets():
    return rjson(BUDGETS, {}) or {}


def learn_budget(team, cfg, kh):
    """Once per quota day per key: -20% if this key ran out on 2+ of the last 7 days, +10% after 7 clean days."""
    b = budgets()
    rec = b.setdefault(kh, {"budget": cfg["budget"], "learnedFor": ""})
    day = G.quota_day()
    if rec.get("learnedFor") == day:
        return rec["budget"]
    hist = G.usage_all()
    past = [d for d in sorted(hist) if d < day][-7:]
    out_days = sum(1 for d in past if hist[d].get(kh, {}).get("doneModels"))
    old = rec["budget"]
    if out_days >= 2:
        rec["budget"] = max(6, int(round(old * 0.8)))
    elif len(past) >= 7 and out_days == 0:
        rec["budget"] = min(int(cfg["budget"] * 1.5), int(round(old * 1.1)) + 1)
    rec["learnedFor"] = day
    rec["team"] = team
    rec["outDaysLast7"] = out_days
    b[kh] = rec
    wjson(BUDGETS, b)
    if rec["budget"] != old:
        print(f"budget for key #{kh} ({team}): {old} -> {rec['budget']} (ran out on {out_days} of the last {len(past)} days)", flush=True)
    return rec["budget"]


def delivers_today(cfg):
    return datetime.datetime.now(TZ).weekday() == DAY_I[cfg["deliver"]]


def guard(team, cfg, key):
    """Returns (max_calls_this_chunk, reason). 0 = skip."""
    kh = G.key_hash(key)
    G.KEY = key
    use = G.usage_today(key)
    budget = learn_budget(team, cfg, kh)
    reserve = cfg["reserve"] + (cfg["reserve_deliver"] if delivers_today(cfg) and HOUR < 16 else 0)
    room = max(1, budget - reserve)
    used = use.get("ok", 0)
    try:
        if not G.order(lite=True):
            return 0, f"key #{kh}: every model is out of daily quota, resting until 3 AM"
    except Exception as e:
        return 0, f"can't list models: {str(e)[:100]}"
    pct = used / room
    if pct >= 0.85:
        return 0, f"key #{kh}: {used} calls used of {room} for research today ({budget} budget - {reserve} kept for other jobs): stopped until 3 AM"
    if pct >= 0.6:
        if HOUR % 2:
            return 0, f"key #{kh}: {used}/{room} used, slowing down (only even hours now)"
        return 1, f"key #{kh}: {used}/{room} used, slow mode (1 call)"
    return 2, f"key #{kh}: {used}/{room} used"


# ---------------------------------------------------------------- reading one item with Gemini
def read_item(team, cfg, item, max_calls):
    ask = f"""Omar's team: {cfg['name']}. What this team researches: {cfg['focus']}.
Source ({item['kind']}): {item.get('title', '')}{(' by ' + item['author']) if item.get('author') else ''}
{('URL: ' + item['url']) if item.get('url') else ''}
{('This is a candidate for Omar repo request: ' + item['request']) if item.get('request') else ''}

Return ONLY a JSON object:
{{"summary":"2-3 plain sentences: what this source really says",
"findings":[{{"point":"one specific finding","evidence":"the exact fact, number, quote under 15 words, or example from the source",
"forUs":"how it could help Omar's {cfg['name']} (or 'not for us')"}}],
"ideaSeeds":["short idea this could lead to for Omar, only if the source clearly supports it"],
"verdict":"{'for a repo: use / maybe / skip, with licence, alive or not, CPU or GPU, safety notes' if item['kind'] == 'repo' else 'one line: is this worth acting on?'}",
"usefulness":1}}
1 to 5 findings. usefulness is 1-10 for Omar's team (be strict: generic advice = 3 or less).
Never invent numbers or links. If the source doesn't contain something, leave it out."""
    if item["kind"] == "video":
        parts = [{"file_data": {"file_uri": item["url"]}, "video_metadata": {"end_offset": "900s"}},
                 {"text": "Watch this video (first 15 minutes at most).\n" + ask}]
        extra = {"mediaResolution": "MEDIA_RESOLUTION_LOW"}
    else:
        parts = [{"text": ask + "\n\nSOURCE TEXT:\n" + item.get("text", "")[:16000]}]
        extra = None
    last = None
    for attempt in range(max(1, max_calls)):
        try:
            text, _ = G.generate(parts, NOTE_SYSTEM, json_out=True, temperature=0.2, retries=1, gen_extra=extra, lite=True)
            j = G.parse_json(text)
            if isinstance(j, dict) and (j.get("summary") or j.get("findings")):
                return j
            last = "reply had no summary"
        except G.QuotaOut:
            raise
        except Exception as e:
            last = str(e)[:300]
            if item["kind"] == "video" and re.search(r"400|INVALID_ARGUMENT|unsupported|private", last, re.I):
                break       # this video can't be watched; don't spend the second call on it
    raise RuntimeError(last or "no usable reply")


# ---------------------------------------------------------------- chunk
def chunk(team):
    cfg = TEAMS[team]
    key = (os.environ.get(cfg["key"]) or "").strip()
    if not key:
        say(team, f"no own key ({cfg['key']} is not in ~/.agent-hq.env): skipped, 0 Gemini calls")
        return
    os.environ["AGENT_JOB"] = f"research-{team}"
    max_calls, why = guard(team, cfg, key)
    say(team, why)
    if not max_calls:
        return
    st = tstate(team)
    seen = st.setdefault("seen", {})
    tasks = cfg["tasks"]
    cur = int(st.get("cursor", 0))
    item, task = None, None
    for n in range(len(tasks)):              # first task in the rotation that has something NEW to read (finding is free)
        kind, what = tasks[(cur + n) % len(tasks)]
        try:
            if kind == "logs":
                item = own_logs(team, what)
            elif kind == "stats":
                item = own_stats(team, what)
            else:
                item = FINDERS[kind](what, seen)
        except Exception as e:
            say(team, f"finder {kind} '{what}' failed: {str(e)[:120]}")
            item = None
        if item and item["id"] in seen:
            item = None
        if item:
            task = (kind, what)
            st["cursor"] = (cur + n + 1) % len(tasks)
            break
    if not item:
        st["cursor"] = (cur + 1) % len(tasks)
        save_tstate(team, st)
        say(team, "nothing new to read in any source right now: 0 Gemini calls")
        return
    say(team, f"reading {item['kind']}: {item.get('title', '')[:90]} {item.get('url', '')}")
    try:
        note = read_item(team, cfg, item, max_calls)
    except G.QuotaOut as e:
        say(team, f"stopped: {e}")
        save_tstate(team, st)
        return
    except Exception as e:
        fails = st.setdefault("fails", {})
        fails[item["id"]] = fails.get(item["id"], 0) + 1
        if fails[item["id"]] >= 2:            # unreadable twice: never try it again
            seen[item["id"]] = str(TODAY)
        save_tstate(team, st)
        say(team, f"!! couldn't read it: {str(e)[:200]}")
        sys.exit(1)
    rec = {"team": team, "at": ISO, "date": str(TODAY), "task": list(task), "kind": item["kind"], "title": item.get("title", ""),
           "author": item.get("author", ""), "url": item.get("url", ""), "discussion": item.get("discussion", ""),
           "facts": item.get("facts", ""), "request": item.get("request", ""),
           "summary": str(note.get("summary", ""))[:800],
           "findings": [f for f in (note.get("findings") or []) if isinstance(f, dict)][:5],
           "ideaSeeds": [str(x)[:200] for x in (note.get("ideaSeeds") or [])][:3],
           "verdict": str(note.get("verdict", ""))[:300]}
    try:
        rec["usefulness"] = max(1, min(10, int(note.get("usefulness") or 3)))
    except (TypeError, ValueError):
        rec["usefulness"] = 3
    slug = re.sub(r"[^a-z0-9]+", "-", rec["title"].lower())[:40].strip("-") or item["kind"]
    wjson(os.path.join(tdir(team), "notes", f"{NOW.astimezone(TZ):%Y-%m-%d-%H%M}-{slug}.json"), rec)
    seen[item["id"]] = str(TODAY)
    st["lastNote"] = ISO
    save_tstate(team, st)
    say(team, f"saved note (usefulness {rec['usefulness']}/10, {len(rec['findings'])} findings)")
    # tidy: notes older than 35 days go; 'seen' remembers 120 days so nothing is re-read
    nd = os.path.join(tdir(team), "notes")
    for f in os.listdir(nd):
        if os.path.getmtime(os.path.join(nd, f)) < time.time() - 35 * 86400:
            os.remove(os.path.join(nd, f))
    cut = str(TODAY - datetime.timedelta(days=120))
    st["seen"] = {k: v for k, v in seen.items() if v >= cut}
    save_tstate(team, st)


# ---------------------------------------------------------------- the week's notes, for the delivery run
def week_notes(team, days=WEEK_DAYS):
    nd = os.path.join(tdir(team), "notes")
    if not os.path.isdir(nd):
        return []
    cut = time.time() - days * 86400
    out = []
    for f in sorted(os.listdir(nd)):
        p = os.path.join(nd, f)
        if f.endswith(".json") and os.path.getmtime(p) >= cut:
            r = rjson(p)
            if isinstance(r, dict):
                out.append(r)
    return out


def digest(team, limit=16000):
    """(text, sources) built from this week's notes, most useful first. No Gemini."""
    notes = sorted(week_notes(team), key=lambda r: (-r.get("usefulness", 0), r.get("at", "")))
    if not notes:
        return dept_digest(team, limit)
    lines, sources = [], []
    for n, r in enumerate(notes, 1):
        ref = f"[N{n}]"
        f = "; ".join(f"{x.get('point', '')} (evidence: {x.get('evidence', '')})" + (f" -> {x['forUs']}" if x.get("forUs") else "")
                      for x in r.get("findings", []))
        lines.append(f"{ref} {r.get('kind')} | {r.get('title', '')} {('by ' + r['author']) if r.get('author') else ''} | "
                     f"{r.get('url') or 'our own data'} | read {r.get('date')} | usefulness {r.get('usefulness')}/10\n"
                     f"  summary: {r.get('summary', '')}\n  findings: {f}\n"
                     + (f"  idea seeds: {'; '.join(r.get('ideaSeeds', []))}\n" if r.get("ideaSeeds") else "")
                     + (f"  verdict: {r['verdict']}\n" if r.get("verdict") else "")
                     + (f"  repo facts: {r['facts']}\n" if r.get("facts") else "")
                     + (f"  candidate for request: {r['request']}\n" if r.get("request") else ""))
        if r.get("url"):
            sources.append((f"{ref} {r.get('title', '')[:80]}", r["url"]))
    text = (f"THIS WEEK'S RESEARCH NOTES ({len(notes)} notes collected hour by hour over the last {WEEK_DAYS} days by the "
            f"{TEAMS[team]['name']} research chunks; each was read by Gemini from the real source):\n" + "\n".join(lines))
    return text[:limit], sources


def dept_digest(team, limit=16000):
    """Dec 6 2026: TikTok / YouTube / LinkedAI research moved to the Research Department (research_dept.py). Their teams'
    runs use the desk's latest Sunday report instead (no Gemini). One source per report, tagged [N1], [N2]."""
    desks = {"linkedai": ["linkedai"], "tiktok": ["tiktok"], "youtube": ["bounce", "ambient"]}.get(team)
    if not desks:
        return "", []
    lines, sources = [], []
    for n, d in enumerate(desks, 1):
        p = os.path.join(ROOT, "data", "research-dept", d, "latest.md")
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        url = f"https://github.com/omarjaradat2006-sudo/agent-hq/blob/main/data/research-dept/{d}/latest.md"
        lines.append(f"[N{n}] Research Department {d} desk weekly report | {url}\n{txt[:limit // len(desks)]}")
        sources.append((f"[N{n}] Research Department {d} desk report", url))
    if not lines:
        return "", []
    return ("THIS WEEK'S RESEARCH (the Research Department's latest weekly report; each finding inside cites its real source):\n"
            + "\n\n".join(lines))[:limit], sources


DELIVERY_RULES = """DELIVERY DAY. Your new ideas this run must come from THIS WEEK'S RESEARCH NOTES above:
- Write 2 or 3 ideas (quality over quantity). Each must be supported by at least one note; prefer ideas several notes agree on.
- Every idea gets "evidence": 1-3 short plain lines, each starting with the note tag like [N3], saying what that source showed
  (real numbers/examples from the note only), and "sources": [{"title": "...", "url": "..."}] with the note URLs you used
  (only URLs that appear in the notes; our-own-data notes have no URL, just cite the tag in evidence).
- Never re-pitch something SYSTEM_MAP.md says exists. If the notes don't support 2 good ideas, write fewer and say why in the log."""


# ---------------------------------------------------------------- status / usage
def status(only=None):
    for team, cfg in TEAMS.items():
        if only and team != only:
            continue
        notes = week_notes(team)
        key = (os.environ.get(cfg["key"]) or "").strip()
        st = tstate(team)
        print(f"{cfg['name']:17} delivers {cfg['deliver']}  key {cfg['key']} {'#' + G.key_hash(key) if key else 'MISSING'}  "
              f"notes this week: {len(notes)}  read so far: {len(st.get('seen', {}))}  last note: {st.get('lastNote', '-')}")
        for r in notes[-3:]:
            print(f"    {r.get('date')} {r.get('kind'):7} {r.get('usefulness')}/10  {r.get('title', '')[:80]}")


def usage():
    day = G.quota_day()
    u = G.usage_all().get(day, {})
    b = budgets()
    names = {}
    for v in sorted(k for k in os.environ if k.startswith("GEMINI_API_KEY")):
        names[G.key_hash(os.environ[v].strip())] = v
    print(f"Gemini calls today (quota day {day}, resets 3 AM Toronto):")
    for kh, s in sorted(u.items(), key=lambda x: -x[1].get("ok", 0)):
        jobs = ", ".join(f"{j} {n}" for j, n in sorted(s.get("jobs", {}).items(), key=lambda x: -x[1]))
        bud = b.get(kh, {}).get("budget")
        print(f"  {names.get(kh, 'key#' + kh):26} ok {s.get('ok', 0):3}  refused {s.get('refused', 0):3}"
              f"{'  budget ' + str(bud) if bud else ''}{'  OUT: ' + ','.join(s['doneModels']) if s.get('doneModels') else ''}  [{jobs}]")


def site_usage():
    """Small summary the site shows on the Schedule tab (written into data/hq/usage.json by run_team.sh, no Gemini)."""
    nice = {"RND": "R&D Lab", "OPPS": "AI Opportunities", "LINKEDIN": "LinkedAI", "REPOS": "GitHub Scout", "PROMO": "Promo Studio",
            "GROWTH": "Cheap Growth", "TIKTOK": "TikTok", "YOUTUBE": "YouTube", "VIDEO": "Video batches", "BOUNCE": "Bounce Theory",
            "AMBIENT": "Ambient Escape", "FIGHT": "Fight & Court", "TRADING": "Trading Desk", "WANTED": "WANTED LEVEL",
            "RD_TIKTOK": "Research Dept: TikTok", "RD_BOUNCE": "Research Dept: Bounce", "RD_AMBIENT": "Research Dept: Ambient",
            "RD_LINKEDAI": "Research Dept: LinkedAI"}
    names = {}
    for v in sorted(os.environ):
        if v.startswith("GEMINI_API_KEY") and os.environ[v].strip():
            tag = v.replace("GEMINI_API_KEY_", "") if v != "GEMINI_API_KEY" else "SHARED"
            names.setdefault(G.key_hash(os.environ[v].strip()), nice.get(tag, "Shared key" if tag == "SHARED" else tag.title()))
    b = budgets()
    days = G.usage_all()
    out = {"at": ISO, "quotaDay": G.quota_day(), "keys": []}
    for kh, name in sorted(names.items(), key=lambda x: x[1]):
        today = days.get(G.quota_day(), {}).get(kh, {})
        week = [days[d].get(kh, {}).get("ok", 0) for d in sorted(days)[-7:]]
        out["keys"].append({"key": name, "ok": today.get("ok", 0), "refused": today.get("refused", 0),
                            "budget": b.get(kh, {}).get("budget"), "out": today.get("doneModels", []),
                            "jobs": today.get("jobs", {}), "last7": week})
    team_notes = {t: len(week_notes(t)) for t in TEAMS if t not in ("tiktok", "youtube", "linkedai")}   # those moved to the Research Department
    out["notesThisWeek"] = team_notes
    wjson(os.path.join(ROOT, "data", "hq", "usage.json"), out)
    print("wrote data/hq/usage.json")


def load_env():
    """When run by hand over SSH, read ~/.agent-hq.env so status/usage can see which keys exist (never prints them)."""
    try:
        for ln in open(os.path.expanduser("~/.agent-hq.env"), encoding="utf-8"):
            ln = ln.strip().removeprefix("export ").strip()
            if ln and not ln.startswith("#") and "=" in ln:
                k, v = ln.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    except OSError:
        pass


if __name__ == "__main__":
    load_env()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "chunk":
        chunk(sys.argv[2])
    elif cmd == "status":
        status(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "usage":
        usage()
    elif cmd == "site-usage":
        site_usage()
    elif cmd == "digest":
        print(digest(sys.argv[2])[0])
    else:
        raise SystemExit(__doc__)
