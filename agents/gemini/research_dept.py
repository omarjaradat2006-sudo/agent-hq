"""RESEARCH DEPARTMENT (Dec 2026): one study desk per business. Each desk studies the best people in its field all week in
SMALL chunks and writes one long report every Sunday by 9 AM for Claude to read (Omar doesn't read it himself).
Replaces the small idea-research chunks of research.py for TikTok, YouTube and LinkedAI.

  research_dept.py chunk <desk>     cron, hourly 3 AM-11 PM. ONE small piece: an inspo link Omar pasted, a video, a channel's
                                    numbers, a page, a paper, or our own stats. Finding is free (YouTube Data API, YouTube's
                                    public pages, yt-dlp transcripts, direct page fetches, arXiv, Semantic Scholar, links inside
                                    pages already read; Tavily only as a last resort, max 10 a day for the whole department).
                                    Gemini reads the one item (max 2 calls). Notes saved to ~/research-dept/<desk>/notes/.
  research_dept.py plan <desk>      pick this week's focus now (normally automatic: after Sunday's report or a new topic)
  research_dept.py report <desk|missing>   write the weekly report (Sunday 3-5 AM, fresh Gemini quota) to ~/research-dept
  research_dept.py publish [trading]       copy reports + progress into data/research-dept/ (run_rd.sh commits them), copy the
                                    trading lab's report, and hand Omar's trading topic to the lab (~/research-dept/trading/lab_topic.json)
  research_dept.py status | usage   for Omar over SSH

Desks and keys (own key first; missing = the team's existing key at a slower pace):
  tiktok   GEMINI_API_KEY_RD_TIKTOK   -> GEMINI_API_KEY_TIKTOK
  bounce   GEMINI_API_KEY_RD_BOUNCE   -> GEMINI_API_KEY_YOUTUBE
  ambient  GEMINI_API_KEY_RD_AMBIENT  -> GEMINI_API_KEY_YOUTUBE
  linkedai GEMINI_API_KEY_RD_LINKEDAI -> GEMINI_API_KEY_LINKEDIN
  trading  no Gemini here: the trading Research Lab (its own service and keys) does the studying; this desk shows its
           reports and passes Omar's topic + inspo links to it.
Omar's topic + inspo boxes: data/research-dept/inbox.json (written only by the site). Progress: data/research-dept/state.json
(written only by the server). Rules: free only, public pages only, no logins, nothing posts or spends, never invent sources.
"""
import datetime, hashlib, html as H, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(__file__))
import gemini as G

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.path.expanduser(os.environ.get("RD_DIR", "~/research-dept"))
OUT = os.path.join(ROOT, "data", "research-dept")
TZ = ZoneInfo("America/Toronto")
NOW = datetime.datetime.now(datetime.timezone.utc)
ISO = NOW.strftime("%Y-%m-%dT%H:%M:%SZ")
LOCAL = NOW.astimezone(TZ)
TODAY = LOCAL.date()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
TAVILY_DEPT_CAP = 10          # whole department, per quota day
YT_UNITS_CAP = 3000           # YouTube Data API units a day for the department (search = 100, lists = 1)
JUNK = re.compile(r"(wikipedia\.org|merriam-webster\.com|dictionary\.com|dictionary\.cambridge\.org|thesaurus\.com|collinsdictionary\.com|"
                  r"vocabulary\.com|wiktionary\.org|britannica\.com/dictionary|quora\.com|pinterest\.)", re.I)
STOP = {"with", "from", "that", "this", "your", "what", "when", "best", "most", "into", "about", "have", "case", "study", "studies",
        "2024", "2025", "2026", "site", "videos", "video", "data", "how"}
SOCIAL = re.compile(r"(tiktok\.com|instagram\.com|facebook\.com|x\.com|twitter\.com|reddit\.com|linkedin\.com|pinterest\.)", re.I)

DESKS = {
    "tiktok": dict(name="TikTok", key="GEMINI_API_KEY_RD_TIKTOK", fallback="GEMINI_API_KEY_TIKTOK", tavily=3, minute=6,
        brief=("Omar's TikTok: sit-down talking videos on self-improvement and discipline for young guys and living life the "
               "Islamic way (most NOT about Islam). Study the TOP creators in this niche: how they went viral, their own advice "
               "on growing, hook / structure / retention psychology, research papers on attention and virality, and why Omar's "
               "own videos underperform (from his TikTok metrics). The 77K-view resume video (Nov 6 2026) was paid promotion: ignore it. "
               "No job / resume / career topics (Omar's rule)."),
        seeds=dict(yt_search=["how I went viral on TikTok talking head self improvement", "discipline motivation creator explains how he grew",
                              "muslim self improvement content creator advice", "short form video hook retention breakdown",
                              "TikTok algorithm retention explained creator"],
                   channel=["self improvement for men", "discipline motivation young men", "muslim self improvement"],
                   web=["how self improvement creators grew on TikTok case study", "short form video retention first 3 seconds data"],
                   paper=["short video virality prediction", "attention capture short-form video", "social media content virality emotion"])),
    "bounce": dict(name="Bounce Theory", key="GEMINI_API_KEY_RD_BOUNCE", fallback="GEMINI_API_KEY_YOUTUBE", tavily=2, minute=21,
        brief=("Bounce Theory, Omar's faceless YouTube channel of satisfying physics simulations (marble races, battles, bounce "
               "templates, 'what if' physics Shorts). Study how the BIGGEST satisfying-physics / simulation channels grow: formats, "
               "titles, thumbnails, upload patterns, retention, Shorts vs long videos, and what our own channel numbers say."),
        seeds=dict(yt_search=["marble race simulation", "satisfying physics simulation shorts", "bouncing ball simulation satisfying",
                              "algodoo marble race", "how simulation youtube channels grow"],
                   channel=["marble race", "physics simulation", "satisfying simulation", "ball simulation"],
                   web=["simulation youtube channel growth case study", "youtube shorts satisfying niche analytics"],
                   paper=["satisfying videos viewer attention", "youtube thumbnail click-through"])),
    "ambient": dict(name="Ambient Escape", key="GEMINI_API_KEY_RD_AMBIENT", fallback="GEMINI_API_KEY_YOUTUBE", tavily=2, minute=36,
        brief=("Ambient Escape, Omar's faceless YouTube channel: long sleep / rain / fire ambience videos plus Islamic reminder, "
               "quiz and explainer Shorts. Study how the biggest ambient, sleep-sound and Islamic reminder channels grow: formats, "
               "lengths, titles, thumbnails, upload patterns, retention, Shorts vs long videos, and what our own numbers say."),
        seeds=dict(yt_search=["rain sounds for sleeping", "fireplace ambience", "islamic reminder shorts", "quran recitation for sleep",
                              "how ambient youtube channels make money"],
                   channel=["rain sounds sleep", "ambience", "islamic reminders", "quran recitation"],
                   web=["ambient sleep youtube channel growth case study", "white noise youtube channel revenue"],
                   paper=["nature sounds sleep quality", "background noise sleep study"])),
    "linkedai": dict(name="LinkedAI", key="GEMINI_API_KEY_RD_LINKEDAI", fallback="GEMINI_API_KEY_LINKEDIN", tavily=3, minute=51,
        brief=("LinkedAI, Omar's freemium Chrome extension for LinkedIn (outreach messages with real common ground, tailored resume "
               "and cover letter, Stripe Pro plans). It is NOT a tab, session or multi-account manager. Study how AI software brands and job-search tools market and make money: ads, "
               "content, websites, onboarding, pricing, reviews, and what LinkedAI is missing compared with them."),
        seeds=dict(page=["https://www.tealhq.com/pricing", "https://simplify.jobs/", "https://www.careerflow.ai/pricing",
                         "https://www.jobscan.co/pricing", "https://aiapply.co/", "https://www.kickresume.com/en/pricing/"],
                   yt_search=["AI resume builder chrome extension review", "how this AI startup got first 10000 users",
                              "SaaS onboarding teardown", "chrome extension marketing first users"],
                   web=["AI job search tool pricing comparison", "freemium chrome extension conversion rate"],
                   paper=["freemium conversion software", "user onboarding activation retention"])),
}
TRADING = dict(name="Trading", minute=None)
ALL = list(DESKS) + ["trading"]

NOTE_SYSTEM = ("You are a careful research analyst on one of Omar's study desks. You read ONE source and pull out only what it "
               "really says. Never invent numbers, names, prices or links. Tag every finding honestly: PROVEN = the source shows a "
               "test or data with a number; EXPERT = a named practitioner with a real track record says it; OPINION = everything "
               "else. If the source is thin or off-topic, say so and give it a low usefulness score.")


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


def say(desk, msg):
    print(f"{time.strftime('%F %T')} research-dept[{desk}]: {msg}", flush=True)


def hid(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:12]


def ddir(desk):
    return os.path.join(HOME, desk)


def dstate(desk):
    return rjson(os.path.join(ddir(desk), "state.json"), {}) or {}


def save_dstate(desk, st):
    wjson(os.path.join(ddir(desk), "state.json"), st)


def fetch(url, timeout=25, limit=900000, headers=None, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read(limit)
    return b if binary else b.decode("utf-8", "ignore")


def fetch_json(url, timeout=25, headers=None):
    return json.loads(fetch(url, timeout, headers=headers))


def norm_url(u):
    u = (u or "").strip().rstrip(").,;]")
    try:
        p = urllib.parse.urlsplit(u)
        q = "&".join(x for x in p.query.split("&") if x and not x.startswith(("utm_", "fbclid", "si=", "feature=")))
        return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower().removeprefix("www."), p.path.rstrip("/"), q, ""))
    except Exception:
        return u


def yt_id(u):
    m = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|live/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})", u or "")
    return m.group(1) if m else None


def yt_playlist(u):
    m = re.search(r"[?&]list=([A-Za-z0-9_-]{10,})", u or "")
    return m.group(1) if m else None


def yt_channel_ref(u):
    m = re.search(r"youtube\.com/(@[\w.\-]+|channel/UC[\w-]{20,}|c/[\w.\-]+|user/[\w.\-]+)", u or "")
    return m.group(1) if m else None


def tiktok_video(u):
    m = re.search(r"tiktok\.com/@([\w.\-]+)/video/(\d{8,25})", u or "")
    return (f"https://www.tiktok.com/@{m.group(1)}/video/{m.group(2)}", m.group(2)) if m else (None, None)


def page(url, limit=16000):
    """(text, title, links) of a public page. Links = [(anchor text, absolute url)] to other pages."""
    raw = fetch(url, timeout=25)
    title = H.unescape((re.search(r"<title[^>]*>(.*?)</title>", raw, re.S | re.I) or [None, ""])[1]).strip()
    links = []
    for href, txt in re.findall(r'(?is)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', raw)[:600]:
        absu = urllib.parse.urljoin(url, H.unescape(href))
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", txt))).strip()
        if absu.startswith("http") and len(t) > 12:
            links.append((t[:120], absu))
    body = re.sub(r"(?is)<(script|style|noscript|svg|header|footer|nav|form)[^>]*>.*?</\1>", " ", raw)
    text = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", body))).strip()
    return text[:limit], title, links


def week_start_iso():
    return str(TODAY)


# ---------------------------------------------------------------- free quotas we keep ourselves (Tavily, YouTube API)
def _counter(name):
    p = os.path.join(HOME, name)
    c = rjson(p, {}) or {}
    day = G.quota_day()
    if c.get("day") != day:
        c = {"day": day, "total": 0, "desks": {}}
    return p, c


def tavily_ok(desk):
    """Department cap 10 a day: each desk its share; after 6 PM any desk may use what's left."""
    _, c = _counter("tavily.json")
    if c["total"] >= TAVILY_DEPT_CAP:
        return False
    share = DESKS.get(desk, {}).get("tavily", 2)
    return c["desks"].get(desk, 0) < share or LOCAL.hour >= 18


def tavily_count(desk):
    p, c = _counter("tavily.json")
    c["total"] += 1
    c["desks"][desk] = c["desks"].get(desk, 0) + 1
    wjson(p, c)


def yt_api(path, params, units=1):
    """YouTube Data API v3 (free key, 10,000 units a day for the whole account). Department capped at YT_UNITS_CAP."""
    yk = (os.environ.get("YT_API_KEY") or os.environ.get("YOUTUBE_API_KEY") or "").strip()
    if not yk:
        return None
    p, c = _counter("ytapi.json")
    if c["total"] + units > YT_UNITS_CAP:
        return None
    c["total"] += units
    wjson(p, c)
    return fetch_json(f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode({**params, "key": yk}), timeout=30)


def iso_secs(d):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    return sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0


def yt_videos(ids):
    """{id: {title, channel, views, likes, comments, secs, published}} from the API (1 unit per 50)."""
    out = {}
    for i in range(0, len(ids), 50):
        try:
            j = yt_api("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])})
        except Exception:
            j = None
        for it in (j or {}).get("items", []):
            s, sn = it.get("statistics", {}), it.get("snippet", {})
            out[it["id"]] = {"title": sn.get("title", ""), "channel": sn.get("channelTitle", ""), "published": sn.get("publishedAt", ""),
                             "views": int(s.get("viewCount", 0) or 0), "likes": int(s.get("likeCount", 0) or 0),
                             "comments": int(s.get("commentCount", 0) or 0), "secs": iso_secs(it.get("contentDetails", {}).get("duration")),
                             "thumb": ((sn.get("thumbnails") or {}).get("high") or {}).get("url", "")}
    return out


def oembed(vid):
    try:
        j = fetch_json("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(f"https://www.youtube.com/watch?v={vid}"))
        return {"title": j.get("title", ""), "author": j.get("author_name", "")}
    except Exception:
        return None


def ytdlp_cmd():
    c = os.environ.get("YTDLP") or shutil.which("yt-dlp") or os.path.expanduser("~/bounce-venv/bin/yt-dlp")
    return [c] if c and os.path.exists(c) else [sys.executable, "-m", "yt_dlp"]


def ytdlp_flat(url, n=200):
    try:
        r = subprocess.run(ytdlp_cmd() + ["-J", "--flat-playlist", "--no-warnings", "--playlist-end", str(n), url],
                           capture_output=True, text=True, timeout=180)
        return json.loads(r.stdout) if r.returncode == 0 else None
    except Exception:
        return None


def transcript(vid):
    """English captions through yt-dlp (free, no Gemini). '' if YouTube blocks the server or there are none."""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run(ytdlp_cmd() + ["-q", "--no-warnings", "--skip-download", "--write-subs", "--write-auto-subs",
                                          "--sub-langs", "en.*,en", "--sub-format", "vtt", "-o", os.path.join(tmp, "%(id)s.%(ext)s"),
                                          f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True, timeout=150)
        except Exception:
            return ""
        vtts = sorted(f for f in os.listdir(tmp) if f.endswith(".vtt"))
        if not vtts:
            return ""
        lines, last = [], ""
        for ln in open(os.path.join(tmp, vtts[0]), encoding="utf-8", errors="ignore"):
            ln = re.sub(r"<[^>]+>", "", ln).strip()
            if not ln or "-->" in ln or ln.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or ln == last:
                continue
            lines.append(ln)
            last = ln
        return re.sub(r"\s+", " ", " ".join(dict.fromkeys(lines)))


# ---------------------------------------------------------------- our own numbers (free)
def own_stats(desk):
    def kp(m, pick=None):
        return "; ".join(f"{k.get('label')}: {k.get('value')}" + (f" ({'+' if (k.get('delta') or 0) >= 0 else ''}{k.get('delta')} {k.get('deltaLabel', '')})" if k.get("delta") else "")
                         for k in (m or {}).get("kpis", []) if not pick or pick(k.get("label", "")))
    out = []
    if desk == "tiktok":
        out.append("TikTok now: " + kp(rjson(os.path.join(ROOT, "data/tiktok/metrics.json"), {})))
        vids = (rjson(os.path.join(ROOT, "data/tiktok/history.json"), {}) or {}).get("videos", [])[:60]
        if vids:
            views = sorted(v.get("views", 0) for v in vids)
            med = views[len(views) // 2]
            out.append(f"Last {len(vids)} videos: median views {med}, best {views[-1]}, worst {views[0]}.")
            by_len = {}
            for v in vids:
                d = v.get("duration") or 0
                b = "under 30s" if d < 30 else "30-45s" if d <= 45 else "46-60s" if d <= 60 else "over 60s"
                by_len.setdefault(b, []).append(v.get("views", 0))
            out.append("Views by length: " + "; ".join(f"{b}: {len(x)} videos, median {sorted(x)[len(x) // 2]}" for b, x in by_len.items()))
            top = sorted(vids, key=lambda v: -v.get("views", 0))
            # Omar, Dec 13 2026: the Nov 6 2026 resume video was PAID promotion, so label it for the desk.
            paid = lambda v: " [PAID PROMOTION, not organic: ignore as evidence]" if (str(v.get("createTime") or v.get("published") or "")[:10] == "2026-11-06"
                                                                                  and "resume" in str(v.get("title") or v.get("description") or "").lower()) else ""
            row = lambda v: (f"{v.get('views')} views{paid(v)}, {v.get('likes')} likes, {v.get('shares')} shares, {v.get('duration')}s, "
                             f"{str(v.get('createTime') or v.get('published') or '')[:10]}: {str(v.get('title') or v.get('description') or '')[:110]}")
            out.append("Best 6:\n" + "\n".join(row(v) for v in top[:6]))
            out.append("Worst 6:\n" + "\n".join(row(v) for v in top[-6:]))
        les = rjson(os.path.join(ROOT, "data/tiktok/lessons.json"), {}) or {}   # his real retention, from TikTok GO
        if les.get("videos"):
            out.append(f"His real retention (from TikTok GO, updated {les.get('updated')}): " + json.dumps(les["videos"][:12], ensure_ascii=False)[:2500])
    elif desk in ("bounce", "ambient"):
        word = "Bounce" if desk == "bounce" else "Ambient"
        out.append("Channel now: " + kp(rjson(os.path.join(ROOT, "data/youtube/metrics.json"), {}), lambda l: word.lower() in l.lower()))
        rep = rjson(os.path.join(ROOT, f"data/youtube/{desk}_report.json"), {}) or {}
        out.append(f"{word} upload report: " + json.dumps(rep)[:3500])
    elif desk == "linkedai":
        try:
            import cheap_growth
            out.append("Chrome Web Store now: " + json.dumps(cheap_growth.store_stats()))
        except Exception as e:
            out.append(f"store numbers unavailable: {str(e)[:80]}")
        s = rjson(os.path.join(ROOT, "data/linkedai/state.json"), {}) or {}
        out.append("Earlier store readings: " + json.dumps(s.get("cheapGrowthStore", [])[:8]))
        out.append("What Omar tried from Cheap Growth: " + json.dumps(s.get("cheapGrowthTried", [])[:12])[:2500])
    return "\n".join(x for x in out if x)


# ---------------------------------------------------------------- keys and the quota guard
def pick_key(desk):
    cfg = DESKS[desk]
    own = (os.environ.get(cfg["key"]) or "").strip()
    if own:
        return own, True
    return (os.environ.get(cfg["fallback"]) or "").strip(), False


def budget_for(desk, own, kh):
    """Daily Gemini budget for this desk's research. Own key 24, team key (fallback) 10. Learns like research.py:
    -20% if the key ran out on 2 of the last 7 days, +10% after 7 clean days."""
    base = 24 if own else 10
    p = os.path.join(HOME, "budgets.json")
    b = rjson(p, {}) or {}
    rec = b.get(desk) or {}
    if rec.get("own") != own:
        rec = {"budget": base, "own": own}
    day = G.quota_day()
    if rec.get("learnedFor") != day:
        hist = G.usage_all()
        past = [d for d in sorted(hist) if d < day][-7:]
        out_days = sum(1 for d in past if hist[d].get(kh, {}).get("doneModels"))
        if out_days >= 2:
            rec["budget"] = max(6, int(round(rec["budget"] * 0.8)))
        elif len(past) >= 7 and out_days == 0:
            rec["budget"] = min(int(base * 1.5), int(round(rec["budget"] * 1.1)) + 1)
        rec["learnedFor"] = day
        b[desk] = rec
        wjson(p, b)
    return rec["budget"]


def guard(desk, key, own):
    G.KEY = key
    kh = G.key_hash(key)
    use = G.usage_today(key)
    used = use.get("jobs", {}).get("rd-" + desk, 0)
    budget = budget_for(desk, own, kh)
    try:
        if not G.order(lite=True):
            return 0, f"key #{kh}: every model is out of daily quota, resting until 3 AM", used, budget
    except Exception as e:
        return 0, f"can't list models: {str(e)[:100]}", used, budget
    pct = used / max(1, budget)
    if pct >= 0.85:
        return 0, f"key #{kh}: {used}/{budget} research calls used today: stopped until 3 AM", used, budget
    if pct >= 0.6:
        if LOCAL.hour % 2:
            return 0, f"key #{kh}: {used}/{budget} used, slowing down (even hours only)", used, budget
        return 1, f"key #{kh}: {used}/{budget} used, slow mode (1 call)", used, budget
    return 2, f"key #{kh}: {used}/{budget} used{'' if own else ' (team key, slower pace)'}", used, budget


# ---------------------------------------------------------------- inbox (Omar's topic + inspo, written by the site)
def inbox():
    """Read from GitHub first (the server's copy can be up to an hour old), then the local copy."""
    try:
        j = fetch_json("https://raw.githubusercontent.com/omarjaradat2006-sudo/agent-hq/main/data/research-dept/inbox.json?t="
                       + str(int(time.time())), timeout=20)
        if isinstance(j, dict):
            return j
    except Exception:
        pass
    return rjson(os.path.join(OUT, "inbox.json"), {}) or {}


def desk_inbox(ib, desk):
    d = (ib.get("desks") or {}).get(desk) or {}
    t = d.get("topic") or {}
    topic = t if isinstance(t, dict) and str(t.get("text", "")).strip() else None
    inspo = [x for x in (d.get("inspo") or []) if isinstance(x, dict) and x.get("url") and x.get("id")]
    return topic, inspo


# ---------------------------------------------------------------- planning (1 Gemini call a week, or when Omar sets a topic)
def plan(desk, st, topic, last_report_gaps=""):
    cfg = DESKS[desk]
    stats = own_stats(desk)
    ask = f"""You run the {cfg['name']} study desk for Omar. Standing brief: {cfg['brief']}
Today is {TODAY}. This research week runs until next Sunday 3 AM (about 18 small reading chunks a day: a video, a channel's
numbers, a page, a paper).
{('OMAR GAVE A TOPIC FOR THIS WEEK. Spend most of the week on it: ' + topic['text']) if topic else 'AUTO MODE: no topic from Omar. Pick ONE focus for the week from the standing brief, choosing what is WEAKEST for us right now according to our numbers below, and explain why in one or two sentences.'}

Our numbers right now:
{stats[:6000] or '(none available)'}
{('What last week could not find: ' + last_report_gaps[:1500]) if last_report_gaps else ''}

Return ONLY JSON:
{{"focus":"one line","why":"1-2 sentences (in auto mode: which number shows it's the weakest)",
"yt_search":["YouTube searches that find the best videos on this (creators explaining their own growth, breakdowns, case studies), max 8"],
"channel":["names or @handles of the biggest / best channels or creators to study by their numbers, max 8"],
"playlist":["playlist searches or youtube playlist URLs when Omar wants a full series or course, max 3"],
"web":["web searches for articles, case studies, teardowns, max 5"],
"paper":["research-paper searches (attention, virality, retention, pricing, onboarding...), max 3"],
"page":["exact public URLs worth reading, only if you are sure they exist, max 5"]}}
Only real, well-known names. Never invent URLs (leave page empty if unsure)."""
    text, _ = G.generate(ask, NOTE_SYSTEM, json_out=True, temperature=0.4, retries=1, lite=True)
    j = G.parse_json(text) or {}
    tasks = []
    links = re.findall(r"https?://\S+", (topic or {}).get("text", ""))
    for u in links:                               # links typed inside the topic come first
        tasks.append({"t": "link", "q": u.rstrip(").,"), "why": "topic"})
    kinds = ["playlist", "channel", "yt_search", "web", "paper", "page"]
    lists = {k: [str(x).strip() for x in (j.get(k) or []) if str(x).strip()][:8] for k in kinds}
    for i in range(8):                            # interleave so each day mixes videos, numbers, pages and papers
        for k in kinds:
            if i < len(lists[k]):
                tasks.append({"t": k, "q": lists[k][i], "why": "topic" if topic else "focus"})
    for k, qs in cfg["seeds"].items():            # the standing brief, after the plan
        for q in qs[:3]:
            tasks.append({"t": k, "q": q, "why": "brief"})
    st["plan"] = {"focus": str(j.get("focus") or (topic or {}).get("text", "") or "standing brief")[:300],
                  "why": str(j.get("why", ""))[:600], "mode": "topic" if topic else "auto", "at": ISO,
                  "topic": (topic or {}).get("text", "")[:4000]}
    st["queue"] = tasks + [t for t in st.get("queue", []) if t.get("t") in ("video", "item")][:30]
    st.setdefault("log", []).insert(0, f"{LOCAL:%m-%d %H:%M} plan: {st['plan']['focus'][:120]}")
    return st["plan"]


# ---------------------------------------------------------------- free finders: tasks -> readable items
def seen_has(st, key):
    return key in st.setdefault("seen", {})


def video_item(vid, why, meta=None):
    meta = meta or {}
    return {"t": "item", "kind": "video", "id": "yt:" + vid, "url": f"https://www.youtube.com/watch?v={vid}", "vid": vid,
            "title": meta.get("title", ""), "author": meta.get("channel") or meta.get("author", ""), "why": why,
            "secs": meta.get("secs"), "views": meta.get("views"), "published": meta.get("published", "")}


def expand_yt_search(st, q, why, n=3):
    ids = []
    try:
        html = fetch("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, "hl": "en"}), timeout=30, limit=4000000)
        ids = list(dict.fromkeys(re.findall(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"', html)
                                 or re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', html)))
    except Exception:
        pass
    if not ids:
        try:
            j = yt_api("search", {"part": "snippet", "q": q, "type": "video", "maxResults": 10, "relevanceLanguage": "en"}, units=100)
            ids = [it["id"]["videoId"] for it in (j or {}).get("items", []) if it.get("id", {}).get("videoId")]
        except Exception:
            ids = []
    ids = [v for v in ids if not seen_has(st, "yt:" + v)][:8]
    meta = yt_videos(ids) if ids else {}
    out = []
    for v in ids:
        m = meta.get(v) or oembed(v)
        if m:
            out.append(video_item(v, why, m))
        if len(out) >= n:
            break
    return out


def playlist_videos(pl):
    ids = []
    token = None
    for _ in range(4):                      # up to 200 videos
        try:
            j = yt_api("playlistItems", {"part": "contentDetails", "playlistId": pl, "maxResults": 50, **({"pageToken": token} if token else {})})
        except Exception:
            j = None
        if not j:
            break
        ids += [it["contentDetails"]["videoId"] for it in j.get("items", [])]
        token = j.get("nextPageToken")
        if not token:
            break
    if not ids:
        j = ytdlp_flat(f"https://www.youtube.com/playlist?list={pl}")
        ids = [e.get("id") for e in (j or {}).get("entries", []) if e.get("id")]
    return ids


def find_playlist(q):
    if yt_playlist(q):
        return yt_playlist(q)
    try:
        j = yt_api("search", {"part": "snippet", "q": q, "type": "playlist", "maxResults": 3}, units=100)
        for it in (j or {}).get("items", []):
            if it.get("id", {}).get("playlistId"):
                return it["id"]["playlistId"]
    except Exception:
        pass
    try:
        html = fetch("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": q, "sp": "EgIQAw=="}), timeout=30, limit=4000000)
        m = re.search(r'"playlistId":"((?:PL|OL)[A-Za-z0-9_-]{10,})"', html)
        return m.group(1) if m else None
    except Exception:
        return None


def expand_playlist(st, q, why):
    pl = find_playlist(q)
    if not pl:
        return []
    ids = [v for v in playlist_videos(pl) if not seen_has(st, "yt:" + v)]
    meta = yt_videos(ids[:200])
    return [video_item(v, why, meta.get(v) or {}) for v in ids]


def channel_id(ref):
    """'@handle', 'channel/UC..', or a plain name -> channel id."""
    m = re.search(r"(UC[\w-]{20,})", ref)
    if m:
        return m.group(1)
    h = re.search(r"@([\w.\-]+)", ref)
    if h:
        j = yt_api("channels", {"part": "id", "forHandle": "@" + h.group(1)})
        items = (j or {}).get("items", [])
        if items:
            return items[0]["id"]
    j = yt_api("search", {"part": "snippet", "q": ref, "type": "channel", "maxResults": 1}, units=100)
    items = (j or {}).get("items", [])
    return items[0]["id"]["channelId"] if items else None


def expand_channel(st, ref, why):
    """A channel's real numbers (no Gemini): subscribers, upload rhythm, Shorts vs longs, best/worst titles, thumbnails."""
    try:
        cid = channel_id(ref)
    except Exception:
        cid = None
    if not cid:
        return channel_flat(st, ref, why)
    if seen_has(st, f"ch:{cid}"):
        return []
    j = yt_api("channels", {"part": "snippet,statistics,contentDetails", "id": cid})
    if not j or not j.get("items"):
        return channel_flat(st, ref, why)
    ch = j["items"][0]
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    pj = yt_api("playlistItems", {"part": "contentDetails", "playlistId": up, "maxResults": 50}) or {}
    ids = [it["contentDetails"]["videoId"] for it in pj.get("items", [])]
    vids = yt_videos(ids)
    if not vids:
        return []
    rows = sorted(vids.items(), key=lambda kv: kv[1]["published"], reverse=True)
    shorts = [v for _, v in rows if v["secs"] <= 180]
    longs = [v for _, v in rows if v["secs"] > 180]
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0
    dates = [datetime.datetime.fromisoformat(v["published"].replace("Z", "+00:00")) for _, v in rows if v["published"]]
    span = max(1, (dates[0] - dates[-1]).days) if len(dates) > 1 else 1
    hours = {}
    for d in dates:
        h = d.astimezone(TZ).strftime("%a %H:00")
        hours[h] = hours.get(h, 0) + 1
    s = ch.get("statistics", {})
    fmt = lambda v: f"{v['views']:,} views | {v['secs'] // 60}m{v['secs'] % 60:02d}s | {v['published'][:10]} | {v['title'][:110]}"
    best = sorted(vids.values(), key=lambda v: -v["views"])
    text = (f"Channel: {ch['snippet']['title']} (https://www.youtube.com/channel/{cid}), started {ch['snippet'].get('publishedAt', '')[:10]}\n"
            f"Subscribers {s.get('subscriberCount')}, total views {s.get('viewCount')}, videos {s.get('videoCount')}.\n"
            f"Last {len(rows)} uploads over {span} days = {len(rows) / span * 7:.1f} a week. Shorts (3 min or less): {len(shorts)}, "
            f"median {med([v['views'] for v in shorts]):,} views. Longer videos: {len(longs)}, median {med([v['views'] for v in longs]):,} views, "
            f"median length {med([v['secs'] for v in longs]) // 60} min.\nMost common upload times (Toronto): "
            + ", ".join(f"{k} x{n}" for k, n in sorted(hours.items(), key=lambda x: -x[1])[:6])
            + "\nTop 10 of the recent uploads:\n" + "\n".join(fmt(v) for v in best[:10])
            + "\nWeakest 6:\n" + "\n".join(fmt(v) for v in best[-6:])
            + "\nAll recent titles (newest first):\n" + "\n".join(v["title"][:100] for _, v in rows[:50]))
    item = {"t": "item", "kind": "channel", "id": f"ch:{cid}", "url": f"https://www.youtube.com/channel/{cid}",
            "title": f"{ch['snippet']['title']}: channel numbers", "author": ch["snippet"]["title"], "why": why, "text": text,
            "thumbs": [v["thumb"] for v in best[:4] if v.get("thumb")]}
    top_ids = [vid for vid, v in sorted(vids.items(), key=lambda kv: -kv[1]["views"])[:2] if not seen_has(st, "yt:" + vid)]
    return [item] + [video_item(v, why, vids[v]) for v in top_ids]


def on_topic(q, r):
    """A result must share at least 2 real words with the query (or all of them if the query has fewer), and not be a
    dictionary / encyclopedia page: a search for 'structure' must never land on the word's definition."""
    words = {w for w in re.findall(r"[a-z0-9]{4,}", q.lower()) if w not in STOP}
    have = set(re.findall(r"[a-z0-9]{4,}", (r[0] + " " + r[2] + " " + r[1]).lower()))
    return r[1].startswith("http") and not JUNK.search(r[1]) and len(words & have) >= min(2, len(words))


def channel_flat(st, ref, why):
    """No API key / quota: the channel's public video list through yt-dlp (titles, views, lengths; no upload dates)."""
    h = re.search(r"@([\w.\-]+)", ref)
    if not h:
        try:
            html = fetch("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": ref, "sp": "EgIQAg=="}), timeout=30, limit=4000000)
            m = re.search(r'"canonicalBaseUrl":"/@([^"]+)"', html)
            h = m and m
        except Exception:
            h = None
    if not h:
        return []
    handle = h.group(1)
    if seen_has(st, "ch:@" + handle.lower()):
        return []
    rows = []
    for tab in ("videos", "shorts"):
        j = ytdlp_flat(f"https://www.youtube.com/@{handle}/{tab}", 40)
        rows += [dict(e, tab=tab) for e in (j or {}).get("entries", []) if e.get("id")]
    if not rows:
        return []
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0
    sh = [r.get("view_count") or 0 for r in rows if r["tab"] == "shorts"]
    lg = [r.get("view_count") or 0 for r in rows if r["tab"] == "videos"]
    best = sorted(rows, key=lambda r: -(r.get("view_count") or 0))
    fmt = lambda r: f"{(r.get('view_count') or 0):,} views | {r['tab']} | {int(r.get('duration') or 0) // 60}m | {str(r.get('title', ''))[:110]}"
    text = (f"Channel: @{handle} (https://www.youtube.com/@{handle}), numbers from its public video list.\n"
            f"Recent long videos: {len(lg)}, median {med(lg):,} views. Recent Shorts: {len(sh)}, median {med(sh):,} views.\n"
            "Top 10:\n" + "\n".join(fmt(r) for r in best[:10]) + "\nWeakest 6:\n" + "\n".join(fmt(r) for r in best[-6:])
            + "\nRecent titles:\n" + "\n".join(str(r.get("title", ""))[:100] for r in rows[:40]))
    item = {"t": "item", "kind": "channel", "id": "ch:@" + handle.lower(), "url": f"https://www.youtube.com/@{handle}",
            "title": f"@{handle}: channel numbers", "author": handle, "why": why, "text": text}
    top = [r["id"] for r in best[:2] if r["tab"] == "videos" and not seen_has(st, "yt:" + r["id"])]
    return [item] + [video_item(v, why, {"title": next((r.get("title", "") for r in rows if r["id"] == v), "")}) for v in top]


def social_preview(url):
    """Instagram/Facebook/X show their public preview (caption, cover image) to link-preview bots even when they block downloads."""
    for ua in ("facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)", "Twitterbot/1.0", UA):
        try:
            raw = fetch(url, timeout=20, limit=600000, headers={"User-Agent": ua})
        except Exception:
            continue
        meta = lambda k: H.unescape((re.search(r'<meta[^>]+(?:property|name)="%s"[^>]+content="([^"]*)"' % k, raw) or [None, ""])[1]).strip()
        text = meta("og:description") or meta("description")
        if len(text) > 20:
            return {"title": meta("og:title")[:200], "text": text[:4000], "image": meta("og:image")}
    return None


def free_search(desk, q, n=8):
    for name, fn in (("mojeek", G._engine_mojeek), ("bing", G._engine_bing), ("duckduckgo-lite", G._engine_ddg_lite)):
        try:
            good = [r for r in fn(q) if on_topic(q, r)]
        except Exception:
            good = []
        if good:
            return good[:n]
    if tavily_ok(desk):
        try:
            res = G._engine_tavily(q)
            tavily_count(desk)
            return [r for r in res if on_topic(q, r)][:n]
        except Exception:
            return []
    return []


def expand_web(st, desk, q, why, n=2):
    out = []
    for title, url, _ in free_search(desk, q):
        if yt_id(url):
            out.append(video_item(yt_id(url), why, oembed(yt_id(url)) or {}))
        elif not SOCIAL.search(url) and not seen_has(st, "url:" + norm_url(url)):
            out.append({"t": "item", "kind": "page", "id": "url:" + norm_url(url), "url": url, "title": title, "why": why})
        if len(out) >= n:
            break
    return out


def expand_paper(st, q, why, n=1):
    out = []
    try:
        j = fetch_json("https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode(
            {"query": q, "limit": 15, "fields": "title,abstract,year,citationCount,url,externalIds,authors"}), timeout=30)
        for p in sorted(j.get("data", []), key=lambda p: -(p.get("citationCount") or 0)):
            key = "paper:" + (p.get("paperId") or p.get("url", ""))
            if p.get("abstract") and not seen_has(st, key) and on_topic(q, (p.get("title", ""), "https://paper", p["abstract"][:600])):
                out.append({"t": "item", "kind": "paper", "id": key, "url": p.get("url"), "title": p.get("title", ""),
                            "author": ", ".join(a.get("name", "") for a in (p.get("authors") or [])[:3]), "why": why,
                            "text": f"{p.get('title')} ({p.get('year')}, cited {p.get('citationCount')} times)\nAbstract: {p['abstract']}"})
            if len(out) >= n:
                return out
    except Exception:
        pass
    try:
        words = [w for w in re.findall(r"[a-z0-9\-]{4,}", q.lower()) if w not in STOP][:4]
        aq = " AND ".join(f"all:{w}" for w in words) or f"all:{q}"
        xml = fetch("http://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": aq, "max_results": 15, "sortBy": "relevance"}), timeout=40)
        for e in re.findall(r"<entry>(.*?)</entry>", xml, re.S):
            link = (re.search(r"<id>(.*?)</id>", e) or [None, ""])[1].strip()
            title = re.sub(r"\s+", " ", (re.search(r"<title>(.*?)</title>", e, re.S) or [None, ""])[1]).strip()
            abst = re.sub(r"\s+", " ", (re.search(r"<summary>(.*?)</summary>", e, re.S) or [None, ""])[1]).strip()
            if link and abst and not seen_has(st, "paper:" + link) and on_topic(q, (title, "https://arxiv", abst[:600])):
                out.append({"t": "item", "kind": "paper", "id": "paper:" + link, "url": link, "title": title, "why": why,
                            "text": f"{title}\nAbstract: {abst[:3000]}"})
            if len(out) >= n:
                break
    except Exception:
        pass
    return out


def expand_link(st, url, why):
    """Any link (from Omar's topic or inspo): a video, a playlist, a channel, a TikTok, or a page."""
    if yt_playlist(url) and not yt_id(url):
        return expand_playlist(st, url, why)
    if yt_id(url):
        m = yt_videos([yt_id(url)]).get(yt_id(url)) or oembed(yt_id(url)) or {}
        return [video_item(yt_id(url), why, m)]
    if yt_channel_ref(url):
        return expand_channel(st, yt_channel_ref(url), why)
    tu, tid = tiktok_video(url)
    if tu:
        return [{"t": "item", "kind": "tiktok", "id": "tt:" + tid, "url": tu, "title": "", "why": why, "ttid": tid}]
    if re.search(r"tiktok\.com/@[\w.\-]+/?$", url):
        j = ytdlp_flat(url, 20)        # TikTok profiles often refuse servers; if so, the report says it couldn't open it
        ents = [e for e in (j or {}).get("entries", []) if e.get("id")]
        ents.sort(key=lambda e: -(e.get("view_count") or 0))
        acct = re.search(r"@([\w.\-]+)", url).group(1)
        return [{"t": "item", "kind": "tiktok", "id": "tt:" + e["id"], "url": f"https://www.tiktok.com/@{acct}/video/{e['id']}",
                 "title": e.get("title") or "", "why": why, "ttid": e["id"]} for e in ents[:3]]
    if SOCIAL.search(url) or re.search(r"threads\.net|vimeo\.com|snapchat\.com", url, re.I):
        # Instagram reels/posts, X, Facebook...: downloaded with yt-dlp (same as the YouTube Inspo inbox) and watched by Gemini.
        # If the site refuses the server, the page's public preview (caption, cover image) is read instead.
        return [{"t": "item", "kind": "social", "id": "so:" + norm_url(url), "url": url, "title": "", "why": why, "ttid": hid(url)}]
    return [{"t": "item", "kind": "page", "id": "url:" + norm_url(url), "url": url, "title": "", "why": why}]


def expand(st, desk, task):
    t, q, why = task["t"], task["q"], task.get("why", "focus")
    if t == "yt_search":
        return expand_yt_search(st, q, why)
    if t == "playlist":
        return expand_playlist(st, q, why)
    if t == "channel":
        return expand_channel(st, q, why)
    if t == "web":
        return expand_web(st, desk, q, why)
    if t == "paper":
        return expand_paper(st, q, why)
    if t in ("page", "link"):
        return expand_link(st, q, why)
    return []


def next_item(st, desk, inspo):
    """Inspo first, then our own stats once a day, then the plan's queue, then links found in what we already read."""
    done = st.setdefault("inspoDone", {})
    for x in inspo:
        if x["id"] in done and not (done[x["id"]].get("status") == "couldn't open" and done[x["id"]].get("v", 1) < 2):
            continue
        items = []
        try:
            items = expand_link(st, x["url"], "inspo")
        except Exception as e:
            say(desk, f"inspo link {x['url'][:80]} failed: {str(e)[:100]}")
        if x["id"] in done:                       # retry after the Dec 8 fix: forget the failed attempt
            for i in items:
                st["seen"].pop(i["id"], None)
                st.get("fails", {}).pop(i["id"], None)
        items = [i for i in items if not seen_has(st, i["id"])]
        if not items:
            done[x["id"]] = {"status": "couldn't open", "at": ISO, "url": x["url"], "v": 2}
            st.setdefault("misses", []).append(f"Inspo link couldn't be opened from the server: {x['url']}")
            continue
        first = dict(items[0], inspoId=x["id"], inspoNote=str(x.get("note", ""))[:300])
        st["queue"] = items[1:] + st.get("queue", [])
        return first
    if st.get("statsDay") != str(TODAY) and (st.get("plan", {}).get("mode") != "topic" or TODAY.toordinal() % 3 == 0):
        text = own_stats(desk)
        st["statsDay"] = str(TODAY)
        if len(text) > 80:
            return {"t": "item", "kind": "stats", "id": f"stats:{TODAY}", "url": "", "title": f"Our own {DESKS[desk]['name']} numbers {TODAY}",
                    "why": "our numbers", "text": text}
    for _ in range(10):                                   # expanding is free; stop at the first readable item
        q = st.setdefault("queue", [])
        if not q:
            fr = st.setdefault("frontier", [])
            if not fr:
                return None
            q.append(fr.pop(0))
        task = q.pop(0)
        if task.get("t") == "item":
            if JUNK.search(task.get("url") or ""):
                continue
            if not seen_has(st, task["id"]):
                return task
            continue
        tk = "task:" + hid(task["t"], task["q"], st.get("week"))
        if seen_has(st, tk):
            continue
        st["seen"][tk] = str(TODAY)
        try:
            found = [i for i in expand(st, desk, task) if not seen_has(st, i["id"])]
        except Exception as e:
            say(desk, f"finder {task['t']} '{task['q'][:60]}' failed: {str(e)[:120]}")
            found = []
        if not found:
            st.setdefault("misses", []).append(f"{task['t']} '{task['q'][:120]}': nothing new found")
        st["queue"] = found + st["queue"]
    return None


# ---------------------------------------------------------------- reading one item with Gemini
def note_prompt(desk, st, item):
    cfg = DESKS[desk]
    p = st.get("plan") or {}
    extra = ""
    if item.get("inspoId"):
        extra = ("\nOMAR PASTED THIS AS INSPIRATION" + (f" with the note: {item['inspoNote']}" if item.get("inspoNote") else "")
                 + ". Explain exactly what to copy from it for his own work (structure, hook, pacing, visuals, wording, pricing, "
                   "page layout...) in whatToCopy, as concrete steps.")
    meta = " | ".join(x for x in [item.get("title", ""), ("by " + item["author"]) if item.get("author") else "",
                                  f"{item['views']:,} views" if item.get("views") else "",
                                  f"{item['secs'] // 60} min {item['secs'] % 60} s" if item.get("secs") else "",
                                  ("published " + item["published"][:10]) if item.get("published") else "", item.get("url", "")] if x)
    return f"""Desk: {cfg['name']}. Standing brief: {cfg['brief']}
This week's focus: {p.get('focus', '')}{(' (Omar topic: ' + p['topic'] + ')') if p.get('topic') else ''}
Source ({item['kind']}): {meta}{extra}

Return ONLY a JSON object:
{{"summary":"3-5 plain sentences: what this source really says or shows",
"who":"who is speaking or writing and why they are credible (name, role, real numbers), or 'unknown'",
"findings":[{{"point":"one specific, usable finding","tag":"PROVEN|EXPERT|OPINION",
"evidence":"the exact number, test, example, or a quote under 15 words from the source","forUs":"how Omar's {cfg['name']} could use it"}}],
"whatToCopy":["concrete thing to copy, only if clearly applicable"],
"followUp":["names of creators, channels, studies or tools this source points to that are worth reading next, max 4"],
"usefulness":1}}
2 to 8 findings. usefulness 1-10 for this desk (strict: generic advice = 3 or less). Never invent numbers, names or links."""


def read_item(desk, st, item, max_calls):
    ask = note_prompt(desk, st, item)
    extra = None
    cleanup = None
    if item["kind"] == "video":
        if not item.get("title"):                             # playlists read without the API have no titles yet
            m = oembed(item["vid"]) or {}
            item["title"], item["author"] = m.get("title", ""), item.get("author") or m.get("author", "")
        text = ""
        if not item.get("secs") or item["secs"] > 180:         # long video: the transcript is cheaper and covers all of it
            text = transcript(item["vid"])
        if len(text) > 800:
            parts = [{"text": ask + "\n\nFULL TRANSCRIPT (auto captions):\n" + text[:120000]}]
            item["read"] = "transcript"
        else:
            parts = [{"file_data": {"file_uri": item["url"]}, "video_metadata": {"end_offset": "1500s"}},
                     {"text": "Watch this video (first 25 minutes at most): look at the hook, structure, pacing, on-screen text, "
                              "visuals and the ending.\n" + ask}]
            extra = {"mediaResolution": "MEDIA_RESOLUTION_LOW"}
            item["read"] = "watched"
    elif item["kind"] in ("tiktok", "social"):
        import viral_refs
        tmp = tempfile.mkdtemp()
        cleanup = tmp
        try:
            part, _ = viral_refs.video_part({"platform": "tiktok", "id": item["ttid"], "url": item["url"]}, tmp)
            parts = [part, {"text": "Watch this video closely: hook, structure, pacing, on-screen text, delivery, ending.\n" + ask}]
            extra = {"mediaResolution": "MEDIA_RESOLUTION_LOW"}
            item["read"] = "watched"
        except Exception as e:
            pv = social_preview(item["url"])
            if not pv:
                raise RuntimeError(f"the site refused the server and showed no public preview ({str(e)[-120:]})")
            item["title"] = item.get("title") or pv["title"]
            parts = [{"text": ask + "\n\nONLY THE PUBLIC PREVIEW COULD BE READ (the video itself was blocked for the server): say so in the "
                              "summary and judge only from the caption and cover image.\nTitle: " + pv["title"] + "\nCaption: " + pv["text"]}]
            if pv.get("image"):
                try:
                    parts.append({"inline_data": {"mime_type": "image/jpeg", "data": __import__("base64").b64encode(fetch(pv["image"], binary=True, limit=600000)).decode()}})
                except Exception:
                    pass
            item["read"] = "preview only"
    else:
        body = item.get("text", "")
        if item["kind"] == "page" and not body:
            body, title, links = page(item["url"])
            item["title"] = item.get("title") or title or item["url"]
            if len(body) < 300:
                raise RuntimeError("page has no readable text (blocked or needs a login)")
            words = set(re.findall(r"[a-z]{5,}", ((st.get("plan") or {}).get("focus", "") + " " + DESKS[desk]["brief"]).lower()))
            host = urllib.parse.urlsplit(item["url"]).netloc
            good = [(t, u) for t, u in links if not SOCIAL.search(u) and (urllib.parse.urlsplit(u).netloc != host or len(words & set(re.findall(r"[a-z]{5,}", t.lower()))) >= 1)
                    and len(words & set(re.findall(r"[a-z]{5,}", t.lower()))) >= 1]
            item["links"] = [u for _, u in good[:4]]
        parts = [{"text": ask + "\n\nSOURCE TEXT:\n" + body[:30000]}]
        for th in (item.get("thumbs") or [])[:4]:                 # channel thumbnails: Gemini sees them
            try:
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": __import__("base64").b64encode(fetch(th, binary=True, limit=400000)).decode()}})
            except Exception:
                pass
        if len(parts) > 1:
            parts.append({"text": "The images above are this channel's top thumbnails: describe what they have in common."})
    last = None
    try:
        for _ in range(max(1, max_calls)):
            try:
                out, _s = G.generate(parts, NOTE_SYSTEM, json_out=True, temperature=0.2, retries=1, gen_extra=extra, lite=True)
                j = G.parse_json(out)
                if isinstance(j, dict) and (j.get("summary") or j.get("findings")):
                    return j
                last = "reply had no summary"
            except G.QuotaOut:
                raise
            except Exception as e:
                last = str(e)[:300]
                if item["kind"] in ("video", "tiktok") and re.search(r"400|INVALID_ARGUMENT|unsupported|private", last, re.I):
                    break
    finally:
        if cleanup:
            shutil.rmtree(cleanup, ignore_errors=True)
    raise RuntimeError(last or "no usable reply")


def save_note(desk, st, item, note):
    tags = {"PROVEN", "EXPERT", "OPINION"}
    fs = []
    for f in (note.get("findings") or [])[:8]:
        if isinstance(f, dict) and f.get("point"):
            f["tag"] = str(f.get("tag", "OPINION")).upper() if str(f.get("tag", "")).upper() in tags else "OPINION"
            fs.append({k: str(f.get(k, ""))[:500] for k in ("point", "tag", "evidence", "forUs")})
    try:
        use = max(1, min(10, int(note.get("usefulness") or 3)))
    except (TypeError, ValueError):
        use = 3
    rec = {"desk": desk, "week": st.get("week"), "at": ISO, "date": str(TODAY), "kind": item["kind"], "read": item.get("read", ""),
           "title": item.get("title", ""), "author": item.get("author", ""), "url": item.get("url", ""), "why": item.get("why", ""),
           "views": item.get("views"), "inspoId": item.get("inspoId", ""), "inspoNote": item.get("inspoNote", ""),
           "summary": str(note.get("summary", ""))[:1500], "who": str(note.get("who", ""))[:300], "findings": fs,
           "whatToCopy": [str(x)[:300] for x in (note.get("whatToCopy") or [])][:8], "usefulness": use}
    slug = re.sub(r"[^a-z0-9]+", "-", rec["title"].lower())[:40].strip("-") or item["kind"]
    wjson(os.path.join(ddir(desk), "notes", f"{NOW.astimezone(TZ):%Y-%m-%d-%H%M}-{slug}.json"), rec)
    fr = st.setdefault("frontier", [])                  # links and names this source points to: read later in the week
    for u in item.get("links", [])[:3]:
        fr.append({"t": "link", "q": u, "why": "link in " + (rec["title"][:60] or "a page")})
    for name in (note.get("followUp") or [])[:2]:
        if isinstance(name, str) and 3 < len(name) < 80:
            fr.append({"t": "yt_search", "q": name, "why": "pointed to by " + (rec["title"][:60] or "a source")})
    st["frontier"] = fr[-80:]
    if item.get("inspoId"):
        st.setdefault("inspoDone", {})[item["inspoId"]] = {"status": "studied", "at": ISO, "url": item.get("url"), "title": rec["title"][:120],
                                                           "copy": rec["whatToCopy"][:3]}
    return rec


# ---------------------------------------------------------------- chunk
def chunk(desk):
    cfg = DESKS[desk]
    key, own = pick_key(desk)
    if not key:
        say(desk, f"no key ({cfg['key']} and {cfg['fallback']} both missing): skipped, 0 Gemini calls")
        return
    os.environ["AGENT_JOB"] = "rd-" + desk
    st = dstate(desk)
    st.setdefault("week", week_start_iso())
    st.setdefault("seen", {})
    if LOCAL.weekday() == 6 and LOCAL.hour < 9 and st.get("lastReport") != str(TODAY):
        say(desk, "Sunday before 9 AM: the weekly report goes first")
        return
    ib = inbox()
    topic, inspo = desk_inbox(ib, desk)
    # Omar can queue NEXT week's topic (inbox desks.<desk>.nextTopic): it takes over once the current topic is used up.
    nxt = ((ib.get("desks") or {}).get(desk) or {}).get("nextTopic") or {}
    if isinstance(nxt, dict) and str(nxt.get("text", "")).strip() and nxt.get("at") not in st.get("topicsUsed", []) \
            and (not topic or topic.get("at") in st.get("topicsUsed", [])):
        topic = nxt
    need_plan = not st.get("plan")
    if topic and topic.get("at") != st.get("topicId") and topic.get("at") not in st.get("topicsUsed", []):
        st["topicId"] = topic["at"]
        need_plan = True
        say(desk, f"new topic from Omar: {topic['text'][:100]}")
    use_topic = topic if topic and topic.get("at") == st.get("topicId") and topic.get("at") not in st.get("topicsUsed", []) else None
    # topicId can be saved on a run that then had no Gemini calls left: plan the topic on the next run that has some.
    if use_topic and str((st.get("plan") or {}).get("topic", ""))[:600] != use_topic["text"][:600]:
        need_plan = True
    max_calls, why, used, budget = guard(desk, key, own)
    st["guard"] = {"at": ISO, "used": used, "budget": budget, "own": own, "msg": why}
    say(desk, why)
    if not max_calls:
        save_dstate(desk, st)
        return
    if need_plan:
        try:
            plan(desk, st, use_topic, st.get("lastGaps", ""))
            say(desk, f"this week's focus: {st['plan']['focus'][:120]}")
        except G.QuotaOut as e:
            say(desk, f"stopped: {e}")
            save_dstate(desk, st)
            return
        except Exception as e:
            say(desk, f"!! couldn't plan ({str(e)[:150]}): using the standing brief")
            st["plan"] = {"focus": "standing brief", "why": "planning call failed", "mode": "topic" if use_topic else "auto",
                          "topic": (use_topic or {}).get("text", ""), "at": ISO}
            st["queue"] = [{"t": k, "q": q, "why": "brief"} for k, qs in cfg["seeds"].items() for q in qs]
        max_calls -= 1
        save_dstate(desk, st)
        if max_calls <= 0:
            return
    item = next_item(st, desk, inspo)
    if not item:
        save_dstate(desk, st)
        say(desk, "nothing new to read right now: 0 Gemini calls")
        return
    say(desk, f"reading {item['kind']}: {item.get('title', '')[:80]} {item.get('url', '')}")
    try:
        note = read_item(desk, st, item, max_calls)
    except G.QuotaOut as e:
        st["queue"] = [item] + st.get("queue", [])
        save_dstate(desk, st)
        say(desk, f"stopped: {e}")
        return
    except Exception as e:
        fails = st.setdefault("fails", {})
        fails[item["id"]] = fails.get(item["id"], 0) + 1
        if fails[item["id"]] >= 2 or item["kind"] in ("page", "social"):
            st["seen"][item["id"]] = str(TODAY)
            st.setdefault("misses", []).append(f"couldn't read {item['kind']} {item.get('title') or ''} {item.get('url', '')}: {str(e)[:120]}")
            if item.get("inspoId"):
                st.setdefault("inspoDone", {})[item["inspoId"]] = {"status": "couldn't open", "at": ISO, "url": item.get("url"), "v": 2,
                                                                   "why": str(e)[:160]}
        else:
            st["queue"] = st.get("queue", []) + [item]
        save_dstate(desk, st)
        say(desk, f"!! couldn't read it: {str(e)[:200]}")
        return
    rec = save_note(desk, st, item, note)
    st["seen"][item["id"]] = str(TODAY)
    st["lastNote"] = {"at": ISO, "title": rec["title"][:120], "url": rec["url"], "kind": rec["kind"]}
    st["misses"] = st.get("misses", [])[-60:]
    cut = str(TODAY - datetime.timedelta(days=180))
    st["seen"] = {k: v for k, v in st["seen"].items() if v >= cut}
    save_dstate(desk, st)
    say(desk, f"saved note (usefulness {rec['usefulness']}/10, {len(rec['findings'])} findings)")


# ---------------------------------------------------------------- the Sunday report
def week_notes(desk, week):
    nd = os.path.join(ddir(desk), "notes")
    out = []
    for f in sorted(os.listdir(nd)) if os.path.isdir(nd) else []:
        r = rjson(os.path.join(nd, f))
        if isinstance(r, dict) and r.get("week") == week:
            out.append(r)
    return out


REPORT_SYSTEM = ("You write one section of a weekly research report that Claude (an AI assistant) will read to upgrade Omar's "
                 "automated system. Be specific and dense: real numbers, names, examples. Plain words, no emojis, no hype. "
                 "Use ONLY the notes given. Cite notes with their tag like [N12]. Never write a URL and never invent a source, "
                 "number or name. If the notes don't support something, say so.")


def compact(notes, start=1):
    lines = []
    for n, r in enumerate(notes, start):
        fs = "\n".join(f"   - [{f.get('tag')}] {f.get('point')} (evidence: {f.get('evidence')})" + (f" -> for us: {f['forUs']}" if f.get("forUs") else "")
                       for f in r.get("findings", []))
        lines.append(f"[N{n}] {r.get('kind')} | {r.get('title', '')} | {('by ' + r['author']) if r.get('author') else ''} | "
                     f"{('views ' + format(r['views'], ',')) if r.get('views') else ''} | usefulness {r.get('usefulness')}/10 | why read: {r.get('why')}\n"
                     f"   who: {r.get('who', '')}\n   summary: {r.get('summary', '')}\n{fs}"
                     + (("\n   what to copy: " + "; ".join(r["whatToCopy"])) if r.get("whatToCopy") else ""))
    return "\n".join(lines)


def system_context(desk):
    sm = open(os.path.join(ROOT, "agents", "SYSTEM_MAP.md"), encoding="utf-8").read()
    files = []
    for d in ("skills", "agents/formats", "agents/gemini", "agents/context", "agents/extra"):
        p = os.path.join(ROOT, d)
        if os.path.isdir(p):
            files += [f"{d}/{f}" for f in sorted(os.listdir(p))]
    if desk == "tiktok":   # what the SmartEditor already does, so the desk stops re-pitching zooms/captions/cuts
        try:
            sm += "\n\n" + open(os.path.join(ROOT, "agents", "context", "tiktok-editing.md"), encoding="utf-8").read()
        except OSError:
            pass
    return sm[:45000] + "\n\nFiles Claude can change in the repo: " + ", ".join(files) + (
        "\nAlso: Omar's skills in Claude (content-scripts, trend-ideas, visual-hooks, voiceprint, bounce-theory-videos, "
        "ambient-escape-videos, inspo-builder), the SmartEditor on his laptop (agents/context/tiktok-editing.md), "
        "the Agent HQ site (assets/app.js). data/youtube/bounce_templates.json is generated by the engine (read-only): Bounce lengths, colours and knobs are set per slot through agents/formats/youtube-lineup.md; new templates and upload code live in the private bounce-engine repo.")


def decisions():
    """What Claude/Omar already applied or turned down from earlier Sunday reports, so a desk never re-pitches it."""
    try:
        return open(os.path.join(ROOT, "agents", "context", "research-decisions.md"), encoding="utf-8").read()[:12000]
    except OSError:
        return "(none yet)"


def link_notes(md, notes):
    """[N12] -> [N12](real url). Any other URL in the text that isn't from the notes is removed."""
    urls = {i + 1: r.get("url") for i, r in enumerate(notes)}
    allowed = {norm_url(u) for u in urls.values() if u}
    removed = [0]

    def drop(m):
        u = m.group(0)
        if norm_url(u) in allowed:
            return u
        removed[0] += 1
        return "(link removed: not in this week's notes)"
    md = re.sub(r"https?://[^\s)\]>\"']+", drop, md)
    md = re.sub(r"\[N(\d+)\](?!\()", lambda m: f"[N{m.group(1)}]({urls[int(m.group(1))]})" if urls.get(int(m.group(1))) else m.group(0), md)
    return md, removed[0]


def ask_section(prompt, max_tokens=8192):
    out, _ = G.generate(prompt, REPORT_SYSTEM, temperature=0.35, retries=2, gen_extra={"maxOutputTokens": max_tokens})
    return out.strip()


def kinds_line(notes):
    c = {}
    for r in notes:
        c[r.get("kind")] = c.get(r.get("kind"), 0) + 1
    return ", ".join(f"{k} {n}" for k, n in sorted(c.items(), key=lambda x: str(x[0])))


def report(desk):
    cfg = DESKS[desk]
    st = dstate(desk)
    week = st.get("week") or week_start_iso()
    if st.get("lastReport") == str(TODAY):
        say(desk, "report already written today")
        return True
    notes = sorted(week_notes(desk, week), key=lambda r: (-r.get("usefulness", 0), r.get("at", "")))
    key, own = pick_key(desk)
    G.KEY = key
    os.environ["AGENT_JOB"] = f"rd-{desk}-report"
    p = st.get("plan") or {}
    stats = own_stats(desk)
    head = [f"# {cfg['name']} study desk: weekly report {TODAY}",
            f"Research week {week} to {TODAY}. {len(notes)} sources read "
            f"({kinds_line(notes)}). "
            f"Written by Gemini (free tier) on Omar's server from the notes below; every [N#] links to the real source.",
            "Tags: PROVEN = a test or data with a number. EXPERT = a named practitioner. OPINION = everything else.", "",
            "## 1. Focus and why", f"**Focus:** {p.get('focus', 'standing brief')}",
            f"**Mode:** {'Omar topic: ' + p['topic'] if p.get('mode') == 'topic' else 'auto (the desk picked its own focus)'}",
            f"**Why:** {p.get('why') or 'no reason recorded'}", "", "**Our numbers at report time:**", "```", stats[:3000] or "(none)", "```", ""]
    misses = list(dict.fromkeys(st.get("misses", [])))[-40:]
    if not notes:
        body = ["## 2. Key findings", "Nothing was read this week (no key, quota out every day, or every source failed). "
                "No findings, so no changes are recommended.", "", "## 6. What it couldn't find"] + [f"- {m}" for m in misses]
        md = "\n".join(head + body) + "\n"
        return finish_report(desk, st, md, notes, 0, misses)
    calls = 0
    secs = ["## 2. Key findings"]
    top = notes[:60]
    for i in range(0, len(top), 10):
        batch = top[i:i + 10]
        try:
            secs.append(ask_section(f"""Desk: {cfg['name']}. Focus: {p.get('focus')}.
Write the KEY FINDINGS from these {len(batch)} notes, grouped by theme with '### ' headers. Each finding is a bullet that starts
with **[PROVEN]**, **[EXPERT]** or **[OPINION]**, states the finding in 1-3 sentences with the exact numbers and examples,
says who it comes from, and ends with the note tag(s). Keep every useful detail; long is fine (1,500-3,000 words). Do not write
an introduction or conclusion.

NOTES:
{compact(batch, i + 1)}"""))
            calls += 1
        except G.QuotaOut:
            secs.append(f"(Findings for notes N{i + 1}-N{i + len(batch)} could not be written: the key ran out of quota. See Appendix B.)")
            break
        except Exception as e:
            secs.append(f"(Findings for notes N{i + 1}-N{i + len(batch)} failed: {str(e)[:120]}. See Appendix B.)")
    allf = "\n".join(f"[N{n}] " + " | ".join(f"[{f.get('tag')}] {f.get('point')}" for f in r.get("findings", [])) for n, r in enumerate(notes, 1))[:60000]
    ctx = system_context(desk)
    plans = [
        ("## 3. What the best do that we don't", f"""Desk: {cfg['name']}. Compare what the best creators / brands in these notes do with how
Omar's system works NOW (system map and numbers below). List every real gap: what they do, the proof (tag + [N#]), what we do instead.
Group by theme. Be concrete. 800-2,000 words.

OUR SYSTEM:
{ctx}

OUR NUMBERS:
{stats[:3000]}

ALL FINDINGS:
{allf}"""),
        ("## 4. Concrete changes to make to Omar's system (ordered by impact)", f"""Desk: {cfg['name']}. Write the concrete changes Claude
should make to Omar's system, ordered by expected impact (biggest first). For EACH change: a '### ' title; **Where:** the exact
file / skill / agent prompt / template / site part / editor setting (from the list below); **Change:** exactly what to change,
specific enough to apply; **Evidence:** tags + [N#]; **How to check it worked:** a number to watch; **Safe to apply without
Omar?** yes, or no + why (money, his decision, risky). Nothing that posts, spends or logs in by itself. Up to 12 changes: only
ones that are NOT in our system or in the decisions list below. Fewer good ones beat a full list; if there are only 2, write 2.
A claim that something is missing must be checked against OUR SYSTEM first.

ALREADY APPLIED OR TURNED DOWN (never propose these again, not even reworded, unless new numbers of OURS changed the case):
{decisions()}

OUR SYSTEM:
{ctx}

OUR NUMBERS:
{stats[:3000]}

ALL FINDINGS:
{allf}"""),
        ("## 5. What to film or make next", f"""Desk: {cfg['name']}. From these findings, list 5-10 things Omar's {cfg['name']} should film or
make next (for YouTube desks: videos/templates the server can make; no filming for YouTube; for LinkedAI: content, pages or features).
Each: a '### ' title, the hook or angle, the structure step by step, why (tags + [N#]), and what number would prove it worked.
Obey the house rules in this list (e.g. no begging calls to action, no invented numbers):
{decisions()}

OUR NUMBERS:
{stats[:3000]}

ALL FINDINGS:
{allf}"""),
    ]
    for title, prompt in plans:
        try:
            secs += ["", title, ask_section(prompt)]
            calls += 1
        except G.QuotaOut:
            secs += ["", title, "(Not written: the key ran out of quota. Claude: build this from section 2 and Appendix B.)"]
        except Exception as e:
            secs += ["", title, f"(Not written: {str(e)[:120]}. Claude: build this from section 2 and Appendix B.)"]
    secs += ["", "## 6. What it couldn't find"]
    secs += [f"- {m}" for m in misses] or ["- Nothing failed this week."]
    if p.get("mode") == "topic":
        q = [t for t in st.get("queue", []) if t.get("why") == "topic"]
        secs.append(f"- Omar's topic: {len(q)} topic items were still waiting when the week ended." if q else "- Omar's topic: everything queued for it was read.")
    ins = [r for r in notes if r.get("inspoId")]
    if ins:
        secs += ["", "## Appendix A: Inspo Omar sent"]
        for r in ins:
            n = notes.index(r) + 1
            secs += [f"### [N{n}] {r.get('title') or r.get('url')}", r.get("summary", "")] + [f"- Copy: {c}" for c in r.get("whatToCopy", [])]
    secs += ["", "## Appendix B: Every source read this week (most useful first)"]
    for n, r in enumerate(notes, 1):
        secs.append(f"### [N{n}] {r.get('title') or r.get('url') or 'our own data'}")
        secs.append(" | ".join(x for x in [r.get("kind", ""), ("by " + r["author"]) if r.get("author") else "", f"{r['views']:,} views" if r.get("views") else "",
                                            f"read via {r['read']}" if r.get("read") else "", f"usefulness {r.get('usefulness')}/10", r.get("date", ""), r.get("url") or "our own data"] if x))
        secs.append(r.get("summary", ""))
        secs += [f"- **[{f.get('tag')}]** {f.get('point')} (evidence: {f.get('evidence')})" for f in r.get("findings", [])]
    md = "\n".join(head + secs) + "\n"
    return finish_report(desk, st, md, notes, calls, misses)


def finish_report(desk, st, md, notes, calls, misses):
    md, removed = link_notes(md, notes)
    if removed:
        md += f"\n_{removed} link(s) that weren't in this week's notes were removed automatically._\n"
    rd = os.path.join(ddir(desk), "reports")
    os.makedirs(rd, exist_ok=True)
    open(os.path.join(rd, f"{TODAY}.md"), "w", encoding="utf-8").write(md)
    p = st.get("plan") or {}
    cur, _ = desk_inbox(inbox(), desk)
    nxt = ((inbox().get("desks") or {}).get(desk) or {}).get("nextTopic") or {}
    planned = next((t for t in (cur, nxt) if t and t.get("at") == st.get("topicId")), None)
    # Only tick a topic off when this week's plan was really about it (not when it was set but never planned).
    if p.get("mode") == "topic" and st.get("topicId") and (planned is None or str(p.get("topic", ""))[:600] == str(planned.get("text", ""))[:600]):
        st.setdefault("topicsUsed", []).append(st["topicId"])
    gaps = [m for m in misses][-15:]
    st.update({"lastReport": str(TODAY), "lastGaps": "; ".join(gaps)[:1500], "week": str(TODAY), "plan": None, "misses": [],
               "queue": [t for t in st.get("queue", []) if t.get("why") == "inspo"], "frontier": st.get("frontier", [])[-20:]})
    save_dstate(desk, st)
    say(desk, f"report written: {len(md.split())} words, {len(notes)} sources, {calls} Gemini calls")
    return True


def report_missing():
    for d in DESKS:
        if dstate(d).get("lastReport") != str(TODAY):
            try:
                report(d)
            except Exception as e:
                say(d, f"!! report failed again: {str(e)[:200]}")


# ---------------------------------------------------------------- trading desk: show the lab, pass Omar's topic
LAB_TOPIC = os.path.join(HOME, "trading", "lab_topic.json")
FILLER = re.compile(r"\b(read|watch|study|analy[sz]e|it|fully|full|every|each|all|the|his|her|their|on|youtube|videos?|of|and|"
                    r"please|completely|in|depth|whole|series|from|start|to|finish)\b", re.I)


def trading_topic():
    """Omar's trading topic + inspo -> real YouTube links (free) in ~/research-dept/trading/lab_topic.json for the lab."""
    topic, inspo = desk_inbox(inbox(), "trading")
    tid = hid((topic or {}).get("at", ""), *[x["id"] for x in inspo])
    old = rjson(LAB_TOPIC, {}) or {}
    if not topic and not inspo:
        return old
    if old.get("id") == tid:
        return old
    text = (topic or {}).get("text", "")
    st = {"seen": {}}
    vids, searches = [], []
    for u in re.findall(r"https?://\S+", text) + [x["url"] for x in inspo]:
        try:
            vids += [i for i in expand_link(st, u.rstrip(").,"), "topic") if i.get("kind") == "video"]
        except Exception:
            pass
    q = re.sub(r"\s+", " ", FILLER.sub(" ", re.sub(r"https?://\S+", " ", text))).strip(" ,.")
    if q:
        searches.append(q)
        if not vids:
            try:
                vids += expand_playlist(st, q, "topic")
            except Exception:
                pass
            try:
                vids += expand_yt_search(st, q, "topic", n=6)
            except Exception:
                pass
    seen, out = set(), []
    for v in vids:
        if v["vid"] not in seen:
            seen.add(v["vid"])
            out.append({"id": v["vid"], "url": v["url"], "title": v.get("title", ""), "author": v.get("author", "")})
    j = {"id": tid, "text": text, "setAt": (topic or {}).get("at", ""), "searches": searches, "videos": out[:150],
         "inspo": [x["url"] for x in inspo], "builtAt": ISO}
    wjson(LAB_TOPIC, j)
    print(f"trading topic for the lab: {len(out)} videos, searches {searches}", flush=True)
    return j


def sunday_of(iso_utc):
    try:
        return datetime.datetime.fromisoformat(iso_utc.replace("Z", "+00:00")).astimezone(TZ).date()
    except Exception:
        return TODAY


def trading_reports():
    """Copy the lab's report into data/research-dept/trading/<date>.md + latest.md (no Gemini)."""
    lab = rjson(os.path.join(ROOT, "data", "trading", "lab", "lab.json"), {}) or {}
    rep = os.path.join(ROOT, "data", "trading", "lab", "report.md")
    td = os.path.join(OUT, "trading")
    os.makedirs(td, exist_ok=True)
    if (lab.get("done") or lab.get("reportUrl")) and os.path.exists(rep):
        name = f"{sunday_of(lab.get('endsAt', ''))}.md"
        body = open(rep, encoding="utf-8").read()
        hdr = (f"# Trading desk: Research Lab weekly report (week {lab.get('week')}, focus {lab.get('focus')})\n"
               f"Lab ran {lab.get('startedAt', '')[:10]} to {lab.get('endsAt', '')[:10]}. Written by the trading Research Lab "
               f"(its own service); copied here by the Research Department. Rules marked passed were tested on real past prices.\n\n")
        path = os.path.join(td, name)
        if not os.path.exists(path) or open(path, encoding="utf-8").read() != hdr + body:
            open(path, "w", encoding="utf-8").write(hdr + body)
    return lab


# ---------------------------------------------------------------- publish: reports + progress into the repo (run_rd.sh commits)
def report_list(desk):
    d = os.path.join(OUT, desk)
    out = []
    for f in sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []:
        if re.match(r"\d{4}-\d{2}-\d{2}\.md$", f):
            txt = open(os.path.join(d, f), encoding="utf-8").read()
            w = len(txt.split())
            out.append({"date": f[:-3], "path": f"data/research-dept/{desk}/{f}", "words": w, "pages": max(1, round(w / 500))})
    return out


def publish(trading_sync=False):
    os.makedirs(OUT, exist_ok=True)
    for desk in DESKS:                          # copy reports written on the server into the repo, newest = latest.md
        src = os.path.join(ddir(desk), "reports")
        dst = os.path.join(OUT, desk)
        os.makedirs(dst, exist_ok=True)
        for f in sorted(os.listdir(src)) if os.path.isdir(src) else []:
            a, b = os.path.join(src, f), os.path.join(dst, f)
            if not os.path.exists(b) or open(a, encoding="utf-8").read() != open(b, encoding="utf-8").read():
                shutil.copyfile(a, b)
    try:
        lab = trading_reports()
    except Exception as e:
        print("trading report copy failed:", e, flush=True)
        lab = {}
    try:
        lt = trading_topic()
    except Exception as e:
        print("trading topic failed:", e, flush=True)
        lt = rjson(LAB_TOPIC, {}) or {}
    for desk in ALL:
        reps = report_list(desk)
        if reps:
            shutil.copyfile(os.path.join(ROOT, reps[0]["path"]), os.path.join(OUT, desk, "latest.md"))
    ib = inbox()
    desks, agents = {}, []
    for desk, cfg in DESKS.items():
        st = dstate(desk)
        notes = week_notes(desk, st.get("week") or "")
        kinds = {}
        for r in notes:
            kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
        key, own = pick_key(desk)
        used = G.usage_today(key).get("jobs", {}).get("rd-" + desk, 0) if key else 0
        topic, inspo = desk_inbox(ib, desk)
        p = st.get("plan") or {}
        g = st.get("guard") or {}
        last = (st.get("lastNote") or {}).get("at")
        nxt = LOCAL.replace(minute=cfg["minute"], second=0, microsecond=0)
        if nxt <= LOCAL:
            nxt += datetime.timedelta(hours=1)
        if nxt.hour >= 24 or nxt.hour < 3:
            nxt = nxt.replace(hour=3)
        desks[desk] = {"name": cfg["name"], "weekStart": st.get("week"), "focus": p.get("focus"), "why": p.get("why"), "mode": p.get("mode", "auto"),
                       "topic": p.get("topic", ""), "topicUsed": bool(topic and topic.get("at") in st.get("topicsUsed", [])),
                       "notes": len(notes), "byKind": kinds, "queue": len(st.get("queue", [])), "frontier": len(st.get("frontier", [])),
                       "callsToday": used, "budget": g.get("budget"), "keyName": cfg["key"] if own else (cfg["fallback"] + " (fallback, slower)"),
                       "ownKey": own, "lastNote": st.get("lastNote"), "guard": g.get("msg", ""),
                       "recent": [{"title": r.get("title", "")[:100], "url": r.get("url", ""), "kind": r.get("kind"), "usefulness": r.get("usefulness"),
                                   "date": r.get("date")} for r in sorted(notes, key=lambda r: r.get("at", ""), reverse=True)[:8]],
                       "inspo": st.get("inspoDone", {}), "reports": report_list(desk), "lastReport": st.get("lastReport")}
        working = last and (NOW - datetime.datetime.fromisoformat(last.replace("Z", "+00:00"))).total_seconds() < 3600
        agents.append({"id": desk, "status": "waiting" if not key else ("working" if working else "ok" if notes else "idle"),
                       "doing": (f"Focus: {p.get('focus')}" if p.get("focus") else "Picks its focus on the next chunk")[:160]
                                + f" · {len(notes)} sources this week", "lastRun": last, "nextRun": nxt.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    arch = []
    ld = os.path.join(ROOT, "data", "trading", "lab")
    for f in sorted(os.listdir(ld)) if os.path.isdir(ld) else []:
        if f.startswith("week-") and os.path.exists(os.path.join(ld, f, "report.md")):
            arch.append({"date": f, "path": f"data/trading/lab/{f}/report.md"})
    ttopic, tinspo = desk_inbox(ib, "trading")
    desks["trading"] = {"name": "Trading", "lab": {k: lab.get(k) for k in ("week", "focus", "startedAt", "endsAt", "done", "counts", "log")},
                        "labTopic": {"text": lt.get("text", ""), "videos": len(lt.get("videos", [])), "builtAt": lt.get("builtAt")} if lt else None,
                        "reports": report_list("trading") + arch}
    agents.append({"id": "trading", "status": "ok" if not lab.get("done") else "idle",
                   "doing": (f"Research Lab week {lab.get('week')} ({lab.get('focus')}): {(lab.get('counts') or {}).get('sourcesRead', 0)} sources read"
                             if lab else "Research Lab not started"), "lastRun": lab.get("updatedAt"), "nextRun": lab.get("endsAt")})
    old = rjson(os.path.join(OUT, "state.json"), {}) or {}
    logl = old.get("log", [])
    for desk in DESKS:
        ln = (desks[desk].get("lastNote") or {})
        if ln.get("at") and not any(x.get("t") == ln["at"] and x.get("agent") == DESKS[desk]["name"] for x in logl):
            logl.insert(0, {"t": ln["at"], "agent": DESKS[desk]["name"] + " desk", "msg": f"Read {ln.get('kind')}: {ln.get('title', '')[:90]}"})
    logl = sorted(logl, key=lambda x: x.get("t", ""), reverse=True)[:60]
    wjson(os.path.join(OUT, "state.json"), {"hired": True, "updatedAt": ISO, "agents": agents, "desks": desks, "log": logl})
    print("wrote data/research-dept/state.json", flush=True)


# ---------------------------------------------------------------- status / usage over SSH
def status():
    for desk, cfg in DESKS.items():
        st = dstate(desk)
        key, own = pick_key(desk)
        notes = week_notes(desk, st.get("week") or "")
        p = st.get("plan") or {}
        print(f"{cfg['name']:15} key {'own ' + cfg['key'] if own else (cfg['fallback'] + ' (fallback)' if key else 'MISSING')}  "
              f"week from {st.get('week', '-')}  notes {len(notes)}  queue {len(st.get('queue', []))}  last report {st.get('lastReport', '-')}")
        print(f"    focus: {p.get('focus', '-')}")
        for r in notes[-3:]:
            print(f"    {r.get('date')} {r.get('kind'):8} {r.get('usefulness')}/10  {r.get('title', '')[:80]}")
    lt = rjson(LAB_TOPIC, {}) or {}
    print(f"Trading topic for the lab: {lt.get('text', '-')[:80]} ({len(lt.get('videos', []))} videos)")
    print("Tavily today:", (_counter("tavily.json")[1]), " YouTube API units today:", _counter("ytapi.json")[1].get("total"))


def load_env():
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
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    if cmd == "chunk" and arg in DESKS:
        chunk(arg)
    elif cmd == "plan" and arg in DESKS:
        key, own = pick_key(arg)
        G.KEY = key
        os.environ["AGENT_JOB"] = "rd-" + arg
        st = dstate(arg)
        st.setdefault("week", week_start_iso())
        topic, _ = desk_inbox(inbox(), arg)
        print(json.dumps(plan(arg, st, topic, st.get("lastGaps", "")), indent=1))
        save_dstate(arg, st)
    elif cmd == "report" and arg == "missing":
        report_missing()
    elif cmd == "report" and arg in DESKS:
        report(arg)
    elif cmd == "publish":
        publish(arg == "trading")
    elif cmd == "status":
        status()
    else:
        raise SystemExit(__doc__)
