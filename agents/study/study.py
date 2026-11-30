"""Growth Architect RESEARCH STUDY (3 days, free Gemini only, zero Claude).

Cron runs `study.py chunk` every 20 minutes. Each chunk takes the next task from ~/growth-research/queue.json,
does it with at most 3 Gemini calls, saves the result and exits. Everything resumes from queue.json after a crash.

  study.py init      write the queue (keeps an existing one, so a restart never loses progress)
  study.py chunk     one research chunk (before RESEARCH_END) or one assembly chunk (RESEARCH_END..END)
  study.py finish    final assembly from whatever is saved + zip (8 PM run)
  study.py status    print status.md (rewritten now)

Rules built in: free public sources only, robots.txt checked, 1 request per 5 s per domain, nothing behind a login,
every saved finding has a real source URL and a PROVEN / EXPERT / OPINION tag, links Gemini can't back up are dropped.
"""
import datetime, html, html.parser, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
import urllib.robotparser, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gemini"))
sys.path.insert(0, HERE)
import gemini as G   # noqa: E402
import seed          # noqa: E402

TZ = ZoneInfo("America/Toronto")
R = os.path.expanduser(os.environ.get("STUDY_DIR", "~/growth-research"))
QUEUE, SOURCES, STATUS = f"{R}/queue.json", f"{R}/sources.jsonl", f"{R}/status.md"
STATE, NOTES, FINAL = f"{R}/state.json", f"{R}/notes", f"{R}/final"
PARTS, CODE, TRANS = f"{R}/final/parts", f"{R}/final/code", f"{R}/transcripts"
LOG = os.path.expanduser("~/logs/study.log")
RESEARCH_END = datetime.datetime.fromisoformat(os.environ.get("STUDY_RESEARCH_END", "2026-12-02T16:00")).replace(tzinfo=TZ)
END = datetime.datetime.fromisoformat(os.environ.get("STUDY_END", "2026-12-02T20:00")).replace(tzinfo=TZ)
RESEARCH_KEY = os.environ.get("STUDY_KEY_KIND", "shared") == "research"   # run_study.sh sets it: GEMINI_API_KEY_RESEARCH if set, else shared
KEYID = "research" if RESEARCH_KEY else "shared"                         # budget is tracked per key
DAILY_CAP = int(os.environ.get("STUDY_DAILY_CAP") or ("150" if RESEARCH_KEY else "60"))   # shared key: leave room for the other teams
ASSEMBLY_RESERVE = 40            # calls kept free on the last day for the 4-8 PM assembly
MAX_CALLS = 3                    # per chunk
QUEUE_CAP = 260                  # discovery can never grow the queue past this
CHUNK_SECONDS = 14 * 60          # stop starting new work after this (cron is every 20 min)
UA = "Mozilla/5.0 (compatible; GrowthArchitectResearch/1.0; public research, 1 req/5s; +https://github.com/omarjaradat2006-sudo/agent-hq)"
SKIP_DOMAINS = re.compile(r"(^|\.)(tiktok|facebook|instagram|linkedin|x|twitter|reddit|pinterest|youtube|youtu|quora|"
                          r"vertexaisearch\.cloud\.google)\.(com|be)$")
TAGS = ("PROVEN", "EXPERT", "OPINION")
T0 = time.time()


def now():
    return datetime.datetime.now(TZ)


def qday(t=None):
    """Gemini's free quota resets at 3 AM Toronto: the 'quota day' starts then."""
    return str(((t or now()) - datetime.timedelta(hours=3)).date())


def next_reset(t=None):
    t = t or now()
    r = t.replace(hour=3, minute=5, second=0, microsecond=0)
    return r if r > t else r + datetime.timedelta(days=1)


def rjson(p, d=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:
        return d


def wjson(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def say(m):
    print(f"{time.strftime('%F %T')} study: {m}", flush=True)


def logline(m):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(f"{now():%F %H:%M} {m}\n")


# ---------------- queue + state ----------------
def order(tasks):
    w = [t for t in tasks if t["study"] == "website"]
    a = [t for t in tasks if t["study"] != "website"]
    mixed = []
    for i in range(max(len(w), len(a))):
        mixed += w[i:i + 1] + a[i:i + 1]
    return sorted(mixed, key=lambda t: t["priority"])     # stable: keeps the website/ads alternation inside each priority


def init():
    for d in (R, NOTES, PARTS, CODE, TRANS, os.path.dirname(LOG)):
        os.makedirs(d, exist_ok=True)
    q = rjson(QUEUE)
    if q and q.get("tasks"):
        say(f"queue already exists ({len(q['tasks'])} tasks): resuming")
        return q
    tasks = []
    for t in order(seed.tasks()):
        t.update(status="todo", attempts=0, rate_limited=0)
        tasks.append(t)
    q = {"created": now().isoformat(), "tasks": tasks}
    wjson(QUEUE, q)
    st = rjson(STATE, {}) or {}
    st.setdefault("started", now().isoformat())
    wjson(STATE, st)
    say(f"queue written: {len(tasks)} tasks")
    return q


def load():
    q = rjson(QUEUE) or init()
    st = rjson(STATE, {}) or {}
    st.setdefault("calls", {}); st.setdefault("errors", []); st.setdefault("unreachable", {}); st.setdefault("domains", {})
    st.setdefault("chunks", 0); st.setdefault("assembly", {})
    for t in q["tasks"]:              # a chunk that crashed mid-task: put the task back (its attempt is already counted)
        if t.get("status") == "running":
            t["status"] = "todo"
    return q, st


def save(q, st):
    wjson(QUEUE, q)
    st["errors"] = st["errors"][-60:]
    wjson(STATE, st)


def ckey():
    return f"{KEYID} {qday()}"


def used_today(st):
    return st["calls"].get(ckey(), 0)


def calls_allowed(st):
    """How many calls this chunk may use (0-3). The day's budget is spread evenly from the 3 AM reset to the end of the
    window (a small burst allowed), it drops to 1 call per chunk once 80% is used, and stops at the cap."""
    t = now()
    if st.get("backoff_until") and t.isoformat() < st["backoff_until"]:
        return 0
    used = used_today(st)
    if t >= RESEARCH_END:                                  # assembly: whatever is left today, 2 big calls per chunk max
        return max(0, min(2, DAILY_CAP - used))
    start = next_reset(t) - datetime.timedelta(days=1, minutes=5)       # today's 3:00 AM
    end = start + datetime.timedelta(days=1)
    usable = DAILY_CAP
    if qday() == qday(RESEARCH_END):                       # last day: keep calls for the 4-8 PM assembly
        usable, end = max(0, DAILY_CAP - ASSEMBLY_RESERVE), RESEARCH_END
    frac = min(1.0, max(0.02, (t - start) / (end - start)))
    bucket = int(usable * frac + MAX_CALLS - used)
    n = min(MAX_CALLS, bucket, usable - used)
    if used >= 0.8 * usable:
        n = min(n, 1)
    return max(0, n)


class RateLimited(Exception):
    pass


class GeminiBusy(RateLimited):
    """Gemini down/overloaded/unreachable (not a quota hit): retry the same task next chunk, attempts not used up."""


class Budget:
    def __init__(self, st, allowed):
        self.st, self.left, self.used = st, allowed, 0

    def ask(self, prompt, system=None, search=False, json_out=True, **kw):
        if self.left <= 0:
            raise RateLimited("chunk call budget used")
        if self.used:
            time.sleep(15)          # stay far below the per-minute limit
        self.left -= 1; self.used += 1
        self.st["calls"][ckey()] = self.st["calls"].get(ckey(), 0) + 1
        wjson(STATE, self.st)
        try:
            return G.generate(prompt, system, search=search, json_out=json_out and not search, retries=1, **kw)
        except RuntimeError as e:
            if "429" in str(e):
                raise RateLimited(str(e)[:200])
            if re.search(r"No Gemini Flash model|All Gemini models failed", str(e)) and "HTTP 400" not in str(e):
                raise GeminiBusy(str(e)[:200])
            raise


# ---------------- polite HTTP ----------------
_robots = {}


def host(u):
    return (urllib.parse.urlsplit(u).hostname or "").lower().removeprefix("www.")


def _get(url, timeout=25, accept="text/html,*/*", maxbytes=3_000_000):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.geturl(), r.headers.get("Content-Type", ""), r.read(maxbytes)


def wait_domain(st, h):
    last = st["domains"].get(h, 0)
    gap = time.time() - last
    if gap < 5:
        time.sleep(5 - gap)
    st["domains"][h] = time.time()


def robots_ok(st, url):
    h = host(url)
    if h not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        base = f"{urllib.parse.urlsplit(url).scheme}://{urllib.parse.urlsplit(url).netloc}"
        try:
            wait_domain(st, h)
            _, _, _, body = _get(base + "/robots.txt", timeout=15, accept="text/plain")
            rp.parse(body.decode("utf-8", "ignore").splitlines())
        except urllib.error.HTTPError as e:
            rp.parse([] if e.code >= 404 or e.code < 400 else ["User-agent: *", "Disallow: /"])   # 401/403 = keep out
        except Exception:
            rp.parse([])
        _robots[h] = rp
    return _robots[h].can_fetch("GrowthArchitectResearch", url)


class _Text(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.out, self.skip, self.title, self.date = [], 0, "", ""
        self._in_title = False

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ("script", "style", "noscript", "svg", "template"):
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "meta" and not self.date and (a.get("property") or a.get("name") or "") in (
                "article:published_time", "og:updated_time", "date", "publish-date", "article:modified_time"):
            self.date = (a.get("content") or "")[:10]
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "tr", "br", "div"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg", "template") and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, d):
        if self._in_title:
            self.title += d
        elif not self.skip:
            self.out.append(d)


def fetch_page(st, url):
    """Public page -> (final_url, title, date, text) or None. Checks robots.txt and rate limits per domain."""
    h = host(url)
    if not h or SKIP_DOMAINS.search(h):
        return None
    if not robots_ok(st, url):
        st["unreachable"][url] = "robots.txt disallows"
        return None
    wait_domain(st, h)
    try:
        code, final, ctype, body = _get(url)
    except Exception as e:
        st["unreachable"][url] = f"fetch failed: {str(e)[:80]}"
        return None
    if "html" not in ctype and "text" not in ctype:
        return None
    p = _Text()
    try:
        p.feed(body.decode("utf-8", "ignore"))
    except Exception:
        return None
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    if len(text) < 800 or re.search(r"(sign in|log in) to (continue|view)|enable javascript", text[:2000], re.I) and len(text) < 3000:
        st["unreachable"][url] = "login wall or JavaScript-only page"
        return None
    return final, html.unescape(p.title.strip())[:200], p.date, text[:45000]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def resolve(url, hops=4):
    """Gemini grounding gives vertexaisearch redirect links: follow them by hand to the real page."""
    op = urllib.request.build_opener(_NoRedirect)
    for _ in range(hops):
        try:
            op.open(urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD"), timeout=15)
            return url
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location")
            if e.code in (301, 302, 303, 307, 308) and loc:
                url = urllib.parse.urljoin(url, loc)
                continue
            return url
        except Exception:
            return url
    return url


def norm(u):
    s = urllib.parse.urlsplit((u or "").strip())
    return (host(u) + s.path.rstrip("/")).lower()


def yt_id(u):
    m = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})", u or "")
    return m.group(1) if m else None


# ---------------- saving ----------------
def known_sources():
    s = set()
    try:
        for line in open(SOURCES, encoding="utf-8"):
            try:
                s.add(norm(json.loads(line)["url"]))
            except Exception:
                pass
    except FileNotFoundError:
        pass
    return s


def add_source(url, title, kind, task, extra=None):
    with open(SOURCES, "a", encoding="utf-8") as f:
        f.write(json.dumps({"url": url, "title": title, "type": kind, "task": task["id"], "study": task["study"],
                            "topic": task["topic"], "at": now().isoformat(timespec="minutes"), **(extra or {})}, ensure_ascii=False) + "\n")


def save_notes(task, items, default_url=None, via=None):
    """Write each finding to notes/<topic>/<id>.json. Findings without a real source URL or a valid tag are dropped."""
    d = os.path.join(NOTES, task["topic"])
    os.makedirs(d, exist_ok=True)
    n = len([f for f in os.listdir(d) if f.startswith(task["id"] + "-")])
    kept = 0
    for it in items or []:
        if not isinstance(it, dict):
            continue
        url = it.get("source_url") or default_url
        tag = str(it.get("tag", "")).upper().strip()
        finding = str(it.get("finding") or "").strip()
        if not url or not url.startswith("http") or tag not in TAGS or len(finding) < 15:
            continue
        n += 1; kept += 1
        note = {"id": f"{task['id']}-{n}", "study": task["study"], "topic": task["topic"], "task": task["id"], "subtopic": task["q"],
                "finding": finding, "detail": it.get("detail"), "numbers": it.get("numbers"), "tag": tag,
                "who": it.get("who"), "source_url": url, "source_title": it.get("source_title"),
                "source_date": it.get("source_date"), "date_collected": now().isoformat(timespec="minutes"), "via": via}
        for k in ("examples", "code", "licence", "timestamp", "category", "ad", "repo", "stars", "pushed", "reuse_ok", "prompt"):
            if it.get(k) not in (None, "", []):
                note[k] = it[k]
        wjson(os.path.join(d, note["id"] + ".json"), note)
    return kept


TAG_RULE = ("Tag every finding: PROVEN = backed by data or a test (A/B test, study, benchmark, platform data) with the numbers; "
            "EXPERT = said by a named professional, agency or company (put the name in \"who\"); OPINION = anything else. "
            "Never invent numbers, names, quotes or links. If you are not sure something is real, leave it out.")
SYSTEM = ("You are a meticulous research assistant for Growth Architect, an AI that builds Shopify stores and makes "
          "Higgsfield AI video ads. You only report what your sources actually say. " + TAG_RULE)


def finding_schema(extra=""):
    return ('{"findings": [{"finding": "one clear sentence a designer/ad maker can act on", "detail": "how / exact numbers / context", '
            '"numbers": "exact figures from the source or null", "tag": "PROVEN|EXPERT|OPINION", "who": "named expert/company or null", '
            '"source_url": "the exact page URL", "source_title": "...", "source_date": "YYYY-MM or null"' + extra + '}]}')


# ---------------- task handlers ----------------
def h_search(task, st, B):
    extra = ', "examples": [{"name": "store/brand", "url": "https://..."}]' if task["topic"] == "design-by-category" else ""
    extra += ', "code": "short working snippet if the source gives one", "licence": "licence of the library/code"' if task["topic"] == "interactive" else ""
    text, src = B.ask(f"Research this using Google Search and the best public sources (studies, platform docs, named experts, "
                      f"agency case studies, real examples): {task['q']}\n\nReturn ONLY JSON: " + finding_schema(extra) +
                      "\nGive 5-10 findings. source_url must be a page you actually used.", SYSTEM, search=True, temperature=0.3)
    real = []
    for title, u in src:
        ru = resolve(u)
        if ru and "vertexaisearch" not in ru:
            real.append((title, ru))
    rnorm = {norm(u): u for _, u in real}
    rhosts = {}
    for _, u in real:
        rhosts.setdefault(host(u), u)
    try:
        data = G.parse_json(text)
    except Exception:
        data = {}
    items, dropped = [], 0
    for it in (data.get("findings") or []) if isinstance(data, dict) else []:
        u = it.get("source_url") or ""
        if norm(u) in rnorm:
            it["source_url"] = rnorm[norm(u)]
        elif host(u) in rhosts:
            it["source_url"] = rhosts[host(u)]            # same site Google grounded the answer on
        elif real and len(real) == 1:
            it["source_url"] = real[0][1]
        else:
            dropped += 1; continue
        if it.get("examples"):                               # example stores must be named on a grounded source
            it["examples"] = [e for e in it["examples"] if isinstance(e, dict) and e.get("url") and
                              (host(e["url"]) in rhosts or host(e["url"]) in json.dumps(real).lower() or host(e["url"]) in text.lower())]
        items.append(it)
    kept = save_notes(task, items, via="gemini-search")
    for title, u in real:
        add_source(u, title, "web", task, {"via": "grounding"})
    did = [f"search: {kept} findings, {len(real)} grounded sources, {dropped} unsourced dropped"]
    # read up to 2 of the real pages in full (better, exact findings)
    seen = known_sources()
    reads = 0
    for title, u in real:
        if B.left <= 0 or reads >= 2 or time.time() - T0 > CHUNK_SECONDS:
            break
        if norm(u) in seen and reads == 0 and len(real) > 2:
            continue
        page = fetch_page(st, u)
        if not page:
            continue
        final, ptitle, pdate, ptext = page
        t2, _ = B.ask(f"Topic: {task['q']}\nPage: {final}\nTitle: {ptitle}\nPublished: {pdate or 'unknown'}\n\n"
                      f"Extract ONLY what this page says that is useful for the topic. Exact numbers, named experts, "
                      f"real example stores/ads (with URLs that appear in the page), code patterns.\nReturn ONLY JSON: "
                      + finding_schema(extra) + f"\nEvery source_url is {final}. Max 8 findings; return {{\"findings\": []}} if nothing useful."
                      f"\n\nPAGE TEXT:\n{ptext}", SYSTEM, temperature=0.2)
        try:
            items = G.parse_json(t2).get("findings") or []
        except Exception:
            items = []
        for it in items:
            it["source_url"] = final
            it.setdefault("source_title", ptitle); it["source_date"] = it.get("source_date") or pdate or None
            if it.get("examples"):
                it["examples"] = [e for e in it["examples"] if isinstance(e, dict) and e.get("url") and host(e["url"]) in ptext.lower() + final]
        k = save_notes(task, items, final, via="page-read")
        add_source(final, ptitle, "web", task, {"via": "page-read", "findings": k})
        reads += 1
        did.append(f"read {host(final)}: {k}")
    return did


def oembed(url):
    try:
        _, _, _, b = _get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe=""), timeout=15, accept="application/json")
        return json.loads(b)
    except urllib.error.HTTPError as e:
        return False if e.code in (400, 401, 404) else None   # False = video doesn't exist / private
    except Exception:
        return None                                            # couldn't check (YouTube blocks some servers)


def h_yt_find(task, st, B, q):
    mode = task.get("mode")
    want = ("YouTube videos that break down or compile REAL high-performing product video ads (TikTok / Meta / YouTube ads) "
            "shot by shot, ideally with results or a named source such as TikTok Top Ads" if mode == "ads" else
            "YouTube videos (talks, tutorials, breakdowns, case studies) by named designers, agencies, creators or experts")
    text, src = B.ask(f"Use Google Search to find 3-5 {want} about: {task['q']}. Prefer videos under 25 minutes, from the last 2 years, "
                      f"with real substance. Return ONLY JSON: {{\"videos\": [{{\"url\": \"https://www.youtube.com/watch?v=...\", "
                      f"\"title\": \"...\", \"channel\": \"...\", \"why\": \"...\"}}]}}", SYSTEM, search=True, temperature=0.3)
    grounded = {yt_id(resolve(u)) for _, u in src} - {None}
    try:
        vids = G.parse_json(text).get("videos") or []
    except Exception:
        vids = []
    have = {t.get("video") for t in q["tasks"]}
    added = 0
    for v in vids:
        vid = yt_id(v.get("url") if isinstance(v, dict) else "")
        if not vid or vid in have or added >= 3 or len(q["tasks"]) >= QUEUE_CAP:
            continue
        url = f"https://www.youtube.com/watch?v={vid}"
        ok = True if vid in grounded else oembed(url)
        if ok is False:
            continue                                 # YouTube says it doesn't exist: a made-up link
        q["tasks"].append({"id": f"{task['id']}-v{vid}", "study": task["study"], "topic": task["topic"], "kind": "yt_watch",
                           "q": task["q"], "priority": task["priority"], "video": vid, "url": url, "mode": mode,
                           "title": (ok.get("title") if isinstance(ok, dict) else None) or v.get("title"),
                           "channel": (ok.get("author_name") if isinstance(ok, dict) else None) or v.get("channel"),
                           "checked": "grounded" if vid in grounded else ("oembed" if ok else "unverified (Gemini watch will confirm)"),
                           "status": "todo", "attempts": 0, "rate_limited": 0, "added_by": task["id"]})
        have.add(vid); added += 1
    return [f"found {added} videos to watch"]


def transcript(vid):
    yd = shutil.which("yt-dlp") or os.path.expanduser("~/bounce-venv/bin/yt-dlp")
    if not os.path.exists(yd):
        return None
    try:
        subprocess.run([yd, "-q", "--no-warnings", "--skip-download", "--write-auto-subs", "--write-subs", "--sub-langs", "en.*",
                        "--sub-format", "vtt", "-o", f"{TRANS}/{vid}.%(ext)s", f"https://www.youtube.com/watch?v={vid}"],
                       capture_output=True, timeout=90)
    except Exception:
        return None
    got = [f for f in os.listdir(TRANS) if f.startswith(vid)]
    return got[0] if got else None


AD_SCHEMA = ('{"video_ok": true, "speaker": "named presenter/channel or null", "ads": [{"brand": "...", "product": "...", "category": "...", '
             '"timestamp": "m:ss where the ad starts in this video", "length_s": 0, "platform": "TikTok/Meta/YouTube/unknown", '
             '"performance_claim": "what the video says about its results, exact, or null", '
             '"hook_0_3s": "exactly what happens in the first 3 seconds", "hook_type": "...", "structure": "problem-solution/UGC/demo/before-after/unboxing/listicle/other", '
             '"shots": [{"t": "0-1.5s", "shot": "shot size + camera move + what is on screen", "text": "on-screen text or null"}], '
             '"transitions": "...", "captions_text_style": "...", "sound": "...", "end_card_cta": "...", "why_it_works": "...", '
             '"tag": "PROVEN if results data is given, EXPERT if a named pro explains it, else OPINION"}], '
             '"findings": [{"finding": "...", "detail": "...", "numbers": null, "tag": "PROVEN|EXPERT|OPINION", "who": "...", "timestamp": "m:ss"}]}')


def h_yt_watch(task, st, B):
    vid, url = task["video"], task["url"]
    tr = transcript(vid)
    part = {"file_data": {"file_uri": url}, "video_metadata": {"start_offset": "0s", "end_offset": "1200s"}}
    if task.get("mode") == "ads":
        ask = (f"Watch this YouTube video ({url}). It should show or break down real product video ads. For EVERY distinct ad shown, "
               f"give a shot-by-shot breakdown. Only describe what you actually see and hear. Return ONLY JSON: {AD_SCHEMA}\n"
               f"If the video is not about real product ads, return {{\"video_ok\": false, \"ads\": [], \"findings\": []}}.")
    else:
        ask = (f"Watch this YouTube video ({url}). Topic: {task['q']}. Extract the specific, actionable lessons (exact settings, numbers, "
               f"prompts, techniques, examples). Name the speaker if they say who they are. Return ONLY JSON: "
               '{"video_ok": true, "speaker": "...", "title": "...", "findings": [{"finding": "...", "detail": "...", "numbers": null, '
               '"tag": "PROVEN|EXPERT|OPINION", "who": "...", "timestamp": "m:ss", "prompt": "exact prompt text if one is shown, else null"}]}'
               "\nIf it is off-topic, return {\"video_ok\": false, \"findings\": []}.")
    try:
        text, _ = B.ask([part, {"text": ask}], SYSTEM, temperature=0.3, gen_extra={"mediaResolution": "MEDIA_RESOLUTION_LOW"})
    except RuntimeError as e:
        if re.search(r"HTTP 400|HTTP 403|not found|private|unavailable", str(e), re.I):
            task["attempts"] = 9                                   # video can't be watched: don't retry
            st["unreachable"][url] = "Gemini could not open this video"
        raise
    d = G.parse_json(text)
    if not d.get("video_ok", True):
        add_source(url, task.get("title") or "", "youtube", task, {"off_topic": True})
        return ["video was off-topic"]
    who = d.get("speaker") or task.get("channel")
    items = []
    for f in d.get("findings") or []:
        f["source_url"] = url + (f"&t={ts_secs(f.get('timestamp'))}s" if ts_secs(f.get("timestamp")) else "")
        f.setdefault("who", who); f["source_title"] = task.get("title") or d.get("title")
        items.append(f)
    for a in d.get("ads") or []:
        if not isinstance(a, dict) or not a.get("shots"):
            continue
        items.append({"finding": f"Ad breakdown: {a.get('brand') or 'unnamed brand'} - {a.get('product') or ''} ({a.get('structure') or 'ad'})",
                      "detail": a.get("why_it_works"), "numbers": a.get("performance_claim"), "tag": a.get("tag", "OPINION").split()[0].upper(),
                      "who": who, "ad": a, "category": a.get("category"), "timestamp": a.get("timestamp"),
                      "source_url": url + (f"&t={ts_secs(a.get('timestamp'))}s" if ts_secs(a.get("timestamp")) else ""),
                      "source_title": task.get("title")})
    k = save_notes(task, items, url, via="gemini-watched")
    add_source(url, task.get("title") or d.get("title") or "", "youtube", task, {"speaker": who, "findings": k, "transcript": tr,
                                                                                 "ads": len(d.get("ads") or [])})
    return [f"watched {vid}: {k} notes" + (f", {len(d.get('ads') or [])} ads" if task.get("mode") == "ads" else "")]


def ts_secs(t):
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d+):(\d{2})\s*", str(t or ""))
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def gh(path, accept="application/vnd.github+json"):
    hd = {"User-Agent": UA, "Accept": accept}
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if tok:
        hd["Authorization"] = "Bearer " + tok
    req = urllib.request.Request("https://api.github.com/" + path, headers=hd)
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read(400_000)
    return b.decode("utf-8", "ignore") if "raw" in accept else json.loads(b)


REUSE = {"MIT", "Apache-2.0"}


def h_github(task, st, B):
    repos = []
    names = task.get("repos") or []
    if task.get("search"):
        try:
            res = gh("search/repositories?" + urllib.parse.urlencode({"q": task["search"], "sort": "stars", "per_page": 8}))
            names = [r["full_name"] for r in res.get("items", [])]
        except Exception as e:
            return [f"github search failed: {e}"]
    for n in names[:8]:
        try:
            r = gh(f"repos/{n}")
            time.sleep(1)
            try:
                readme = gh(f"repos/{n}/readme", "application/vnd.github.raw")[:5000]
            except Exception:
                readme = ""
            lic = (r.get("license") or {}).get("spdx_id") or "none"
            repos.append({"repo": r["full_name"], "url": r["html_url"], "stars": r["stargazers_count"], "licence": lic,
                          "pushed": r["pushed_at"][:10], "archived": r.get("archived"), "description": r.get("description"),
                          "readme": readme})
        except Exception as e:
            st["unreachable"][f"https://github.com/{n}"] = f"GitHub API: {str(e)[:80]}"
    if not repos:
        return ["no repos reachable"]
    judged = {}
    if B.left > 0:
        brief = [{k: v for k, v in r.items()} for r in repos]
        text, _ = B.ask(f"Topic: {task['q']} (for building high-converting Shopify / e-commerce stores). Judge these GitHub repos ONLY "
                        f"from the facts and README text given. Return ONLY JSON: {{\"repos\": [{{\"repo\": \"owner/name\", \"quality\": 1-10, "
                        f"\"what_it_is\": \"...\", \"best_for\": \"...\", \"watch_out\": \"...\"}}]}}\n\n" + json.dumps(brief)[:60000],
                        SYSTEM, temperature=0.2)
        try:
            judged = {j["repo"].lower(): j for j in G.parse_json(text).get("repos", []) if isinstance(j, dict) and j.get("repo")}
        except Exception:
            judged = {}
    items = []
    for r in repos:
        j = judged.get(r["repo"].lower(), {})
        items.append({"finding": f"{r['repo']}: {j.get('what_it_is') or r['description'] or ''}".strip(),
                      "detail": f"Best for: {j.get('best_for', '?')}. Watch out: {j.get('watch_out', '?')}. Quality {j.get('quality', '?')}/10 (Gemini's judgement of the README)."
                                + (" ARCHIVED." if r["archived"] else ""),
                      "numbers": f"{r['stars']} stars, last push {r['pushed']}, licence {r['licence']} (GitHub API)",
                      "tag": "PROVEN", "who": "GitHub API", "source_url": r["url"], "source_title": r["repo"], "source_date": r["pushed"][:7],
                      "repo": r["repo"], "stars": r["stars"], "pushed": r["pushed"], "licence": r["licence"],
                      "reuse_ok": r["licence"] in REUSE, "quality": j.get("quality")})
        add_source(r["url"], r["repo"], "github", task, {"stars": r["stars"], "licence": r["licence"]})
    for it in items:
        it["detail"] = (it["detail"] or "") + ("" if it["reuse_ok"] else " Code may NOT be reused (licence not MIT/Apache-2.0); learn patterns only.")
    k = save_notes(task, items, via="github-api")
    return [f"github: {k} repos ({sum(i['reuse_ok'] for i in items)} reusable)"]


def h_discover(task, st, B, q):
    have = [t["q"][:90] for t in q["tasks"] if t["topic"] == task["topic"]]
    text, _ = B.ask(f"We are researching '{task['topic']}' for {'Shopify store websites' if task['study'] == 'website' else 'AI (Higgsfield) product video ads'}. "
                    f"Already planned:\n- " + "\n- ".join(have) + "\n\nUse Google Search to find up to 6 IMPORTANT subtopics we are missing "
                    "(new techniques, new tools/models released recently, key studies, top experts). Return ONLY JSON: "
                    '{"new": [{"q": "a precise research question", "kind": "search or yt_find"}]}', SYSTEM, search=True, temperature=0.5)
    try:
        new = G.parse_json(text).get("new") or []
    except Exception:
        new = []
    added = 0
    for i, n in enumerate(new[:6]):
        if not isinstance(n, dict) or not n.get("q") or len(q["tasks"]) >= QUEUE_CAP:
            continue
        kind = n.get("kind") if n.get("kind") in ("search", "yt_find") else "search"
        q["tasks"].append({"id": f"{task['id']}-n{i+1}", "study": task["study"], "topic": task["topic"], "kind": kind, "q": str(n["q"])[:300],
                           "priority": 3, "status": "todo", "attempts": 0, "rate_limited": 0, "added_by": task["id"]})
        added += 1
    return [f"discovery added {added} tasks"]


def h_probe(task, st, B):
    out = []
    for u in task.get("urls", []):
        if not robots_ok(st, u):
            st["unreachable"][u] = "robots.txt disallows"; out.append(f"{host(u)}: robots"); continue
        page = fetch_page(st, u)
        if page:
            add_source(page[0], page[1], "web", task, {"probe": "reachable"})
            out.append(f"{host(u)}: reachable")
        else:
            st["unreachable"].setdefault(u, "login wall or JavaScript-only page")
            out.append(f"{host(u)}: walled")
    return out


HANDLERS = {"search": (h_search, 3), "yt_find": (h_yt_find, 1), "yt_watch": (h_yt_watch, 1), "github": (h_github, 1),
            "discover": (h_discover, 1), "probe": (h_probe, 0)}


def next_task(q, allowed):
    t_now = now().isoformat()
    for t in sorted(q["tasks"], key=lambda t: (t["priority"], t.get("kind") == "discover")):
        if t["status"] != "todo" or (t.get("not_before") and t["not_before"] > t_now):
            continue
        need = HANDLERS[t["kind"]][1]
        if need == 0 or allowed >= 1:
            return t
    return None


def research_chunk(q, st):
    allowed = calls_allowed(st)
    B = Budget(st, allowed)
    did = []
    while time.time() - T0 < CHUNK_SECONDS:
        t = next_task(q, B.left)
        if not t:
            break
        fn, _ = HANDLERS[t["kind"]]
        t["status"] = "running"; t["attempts"] += 1; t["started"] = now().isoformat(timespec="minutes")
        save(q, st)
        try:
            res = fn(t, st, B, q) if t["kind"] in ("yt_find", "discover") else fn(t, st, B)
            t["status"] = "done"; t["done_at"] = now().isoformat(timespec="minutes"); t["result"] = "; ".join(res)[:300]
            did.append(f"{t['id']}: {t['result']}")
        except RateLimited as e:
            t["status"] = "todo"; t["attempts"] -= 1; t["rate_limited"] = t.get("rate_limited", 0) + 1
            if isinstance(e, GeminiBusy):
                st["backoff_until"] = (now() + datetime.timedelta(minutes=20)).isoformat()
                st["errors"].append(f"{now():%m-%d %H:%M} Gemini unavailable on {t['id']} ({str(e)[:90]}); retrying next chunk")
                did.append(f"{t['id']}: Gemini unavailable, retry next chunk")
            elif "chunk call budget" not in str(e):
                st["rl_strikes"] = st.get("rl_strikes", 0) + 1
                wait = next_reset() if st["rl_strikes"] >= 3 else now() + datetime.timedelta(minutes=60 * st["rl_strikes"])
                st["backoff_until"] = min(wait, next_reset()).isoformat()
                st["errors"].append(f"{now():%m-%d %H:%M} 429 on {t['id']}; backing off until {st['backoff_until'][11:16]}")
                did.append(f"{t['id']}: Gemini 429, backing off")
            save(q, st)
            break
        except Exception as e:
            t["status"] = "failed" if t["attempts"] >= 3 else "todo"
            t["error"] = str(e)[:300]
            t["not_before"] = (now() + datetime.timedelta(minutes=40)).isoformat()
            st["errors"].append(f"{now():%m-%d %H:%M} {t['id']} ({t['attempts']}/3): {str(e)[:160]}")
            did.append(f"{t['id']}: error {str(e)[:100]}")
        save(q, st)
        if B.used and B.left <= 0:
            break
    if B.used and not any("429" in d for d in did):
        st["rl_strikes"] = 0
    return did, B.used, allowed


# ---------------- assembly (4-8 PM on the last day) ----------------
def all_notes():
    out = []
    for root, _, files in os.walk(NOTES):
        for f in files:
            if f.endswith(".json"):
                n = rjson(os.path.join(root, f))
                if n:
                    out.append(n)
    return out


RANK = {"PROVEN": 0, "EXPERT": 1, "OPINION": 2}


def brief_notes(notes, topics, limit=110000):
    sel = [n for n in notes if n["topic"] in topics]
    sel.sort(key=lambda n: (RANK.get(n["tag"], 3), n["topic"]))
    out, size = [], 0
    for n in sel:
        d = {k: n.get(k) for k in ("finding", "detail", "numbers", "tag", "who", "source_url", "examples", "code", "licence", "ad", "prompt", "reuse_ok", "category") if n.get(k)}
        s = json.dumps(d, ensure_ascii=False)
        if size + len(s) > limit:
            break
        out.append(s); size += len(s)
    return "\n".join(out), len(sel), len(out)


ASM_RULES = ("Write in plain, direct English for a non-technical founder AND precise enough for an AI to follow. Use ONLY the findings "
             "given (JSON lines). Keep the source link after every rule as [PROVEN](url) / [EXPERT](url) / [OPINION](url). Never invent "
             "numbers, links or names. Where findings disagree, say so. Where there is no sourced finding, write 'No sourced data found'. "
             "Return Markdown only, no preamble.")

PARTS_PLAN = [  # (name, file, topics, instruction)
    ("ws-rules", "website", ["conversion", "speed-seo-a11y", "experts", "pro-extra"],
     "## Rules with exact numbers\nA numbered list of hard rules for a Shopify store build with exact numbers (speed budgets, CWV thresholds, sizes, counts, timings)."),
    ("ad-hooks", "ads", ["ad-structure", "ad-breakdowns", "targeting"],
     "## Hooks (50+)\nAt least 50 concrete 0-3 second hooks grouped by hook type, each one line, written so they can be adapted to any product. "
     "Base them on the hook patterns in the findings and ad breakdowns (cite the ad/finding they come from)."),
    ("report", "report", ["*"], "REPORT"),
    ("ws-category", "website", ["design-by-category", "experts"],
     "## Per-category style guide\nFor each store category: layout, colour palette, fonts, photo style, theme starting point, and real example stores (links)."),
    ("ad-concepts", "ads", ["targeting", "ad-breakdowns", "ad-structure", "pro-extra"],
     "## Concepts per category\nFor each product category and price point: the best ad concepts and script structures, audience, and why."),
    ("ws-interactive", "website", ["interactive", "github"],
     "## Interactive patterns\nFor each technique (3D viewer, scroll animation, parallax, hover, video hero, sticky add-to-cart, quick view, configurator, carousel, smooth scroll): "
     "when to use it, the library and its licence (only MIT/Apache code may be reused), a short code snippet, and mobile performance rules. "
     "Then a ranked table of the best repos/themes (stars, licence, last push, reuse yes/no)."),
    ("ad-higgsfield", "ads", ["higgsfield", "comparison"],
     "## Higgsfield model and preset guide\nModels and what each is for, camera/motion presets, image-to-video vs text-to-video, start/end frames, product-consistency tricks, "
     "credit costs, failure modes and fixes, API/MCP. Then 'When another model beats Higgsfield' (Kling, Veo, Runway, Seedance, Sora)."),
    ("ad-prompts", "ads", ["prompts", "higgsfield"],
     "## Prompt library\nPrompts per category and per shot type (hero, macro, rotating, lifestyle, UGC handheld, unboxing, before/after, end card) in precise cinematic "
     "language: shot size, camera move, lens, light, motion, negatives. Mark which prompts were taken from a source and which are templates built from sourced rules."),
    ("ws-sections", "website", ["design-by-category", "conversion", "interactive"],
     "## Section library\nThe sections a high-converting store uses (announcement bar, hero, social proof, featured collection, PDP blocks, bundles, reviews, FAQ, "
     "email capture, footer...), each with purpose, layout, copy rules and sourced numbers."),
    ("ad-pacing", "ads", ["ad-structure", "ad-breakdowns"],
     "## Pacing and edit rules\nShot lengths, cut timing, transitions/swipes, sound, length per platform.\n\n## Text rules\nOverlay size, safe zones, word counts, captions, end cards."),
    ("ws-checklists", "website", ["conversion", "speed-seo-a11y"],
     "## Conversion checklist\nA tick-box checklist.\n\n## Validation checklist\nA tick-box checklist to check a finished build (speed, SEO, accessibility, mobile, Shopify limits)."),
    ("ad-checks", "ads", ["ad-breakdowns", "ad-structure", "higgsfield"],
     "## Shot-by-shot breakdowns\nA table of every real ad breakdown in the findings (brand, category, link, hook, structure, length, why it works).\n\n"
     "## Final checks\nA tick-box checklist before an ad is delivered."),
]
DEMOS = [("scroll-reveal-lenis", "Scroll reveal animations with IntersectionObserver + Lenis smooth scroll (Lenis is MIT)"),
         ("model-viewer-3d", "3D product viewer with Google model-viewer (Apache-2.0): AR button, hotspots, auto-rotate, poster; use the public sample "
                             "https://modelviewer.dev/shared-assets/models/Astronaut.glb"),
         ("swiper-gallery", "Product image gallery with Swiper (MIT): main slider + thumbs, zoom on tap"),
         ("sticky-atc", "Mobile sticky add-to-cart bar that appears when the main buy button scrolls out of view (vanilla JS)"),
         ("video-hero", "Video hero with poster, muted autoplay, prefers-reduced-motion fallback and good LCP (vanilla)"),
         ("quick-view", "Quick view modal on product cards using the native <dialog> element (vanilla)"),
         ("hover-parallax", "Product card hover image swap + CSS scroll-driven parallax with a fallback (vanilla CSS)"),
         ("configurator", "Colour / size / engraving product configurator with live price and preview (vanilla)")]


def asm_part(name, notes, B):
    plan = {p[0]: p for p in PARTS_PLAN}[name]
    _, fileof, topics, instr = plan
    if name == "report":
        w, nw, _ = brief_notes(notes, {n["topic"] for n in notes if n["study"] == "website"}, 55000)
        a, na, _ = brief_notes(notes, {n["topic"] for n in notes if n["study"] == "ads"}, 55000)
        st = rjson(STATE, {})
        unreach = "\n".join(f"- {u}: {why}" for u, why in list(st.get("unreachable", {}).items())[:40])
        text, _ = B.ask(f"{ASM_RULES}\nWrite REPORT.md, a 10-minute read for Omar: '# Growth Architect research study: report', a 3-line summary, "
                        f"'## Top 15 website findings' (numbered, each 1-2 sentences + tag link), '## Top 15 ad findings', '## What surprised us', "
                        f"'## What we could not reach' (use the list below honestly, plus anything the findings show was missing), "
                        f"'## How much we trust this' (count of PROVEN vs EXPERT vs OPINION). Prefer PROVEN, then EXPERT.\n\n"
                        f"UNREACHABLE:\n{unreach}\n\nWEBSITE FINDINGS ({nw}):\n{w}\n\nAD FINDINGS ({na}):\n{a}", SYSTEM, json_out=False, temperature=0.3)
    else:
        b, total, used = brief_notes(notes, set(topics))
        text, _ = B.ask(f"{ASM_RULES}\nWrite this section of the {'website' if fileof == 'website' else 'ad'} standards library:\n{instr}\n\n"
                        f"FINDINGS ({used} of {total}):\n{b}", SYSTEM, json_out=False, temperature=0.3)
    text = re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", text.strip())
    open(f"{PARTS}/{name}.md", "w", encoding="utf-8").write(text + "\n")
    return f"wrote {name}"


def asm_demos(pair, notes, B):
    ctx, _, _ = brief_notes(notes, {"interactive", "github"}, 40000)
    spec = "\n".join(f"- {n}.html: {d}" for n, d in pair)
    text, _ = B.ask("Write single-file HTML demos for an e-commerce store (one product, made-up brand 'Demo Co'). Each file: complete <!DOCTYPE html> "
                    "page, inline CSS/JS, CDN libraries only from jsdelivr/unpkg with pinned versions, mobile-first, accessible (labels, alt, focus, "
                    "prefers-reduced-motion), no external images except https://picsum.photos placeholders. First line inside <head> must be an HTML comment "
                    "stating the licence of every library used (MIT / Apache-2.0 only) and 'Demo code: MIT'. No GSAP (its licence is not MIT). "
                    f"Use the research notes below for the best-practice rules.\nFiles:\n{spec}\n\nReturn ONLY JSON: "
                    '{"files": [{"name": "x.html", "html": "<!DOCTYPE html>..."}]}\n\nNOTES:\n' + ctx, SYSTEM, temperature=0.4)
    files = G.parse_json(text).get("files") or []
    wrote = 0
    for f in files:
        nm = re.sub(r"[^a-z0-9.-]", "", str(f.get("name", "")).lower())
        if nm.endswith(".html") and "<html" in str(f.get("html", "")).lower():
            open(f"{CODE}/{nm}", "w", encoding="utf-8").write(f["html"]); wrote += 1
    return f"wrote {wrote} demos"


def chromium():
    for c in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        p = shutil.which(c)
        if p:
            return p
    for p in ("/snap/bin/chromium",):
        if os.path.exists(p):
            return p
    return None


def validate_code():
    rows, ch = [], chromium()
    for f in sorted(os.listdir(CODE)):
        if not f.endswith(".html"):
            continue
        p = f"{CODE}/{f}"
        src = open(p, encoding="utf-8").read()
        ok_parse = True
        try:
            hp = html.parser.HTMLParser(); hp.feed(src); hp.close()
            ok_parse = "<html" in src.lower() and "</html>" in src.lower()
        except Exception:
            ok_parse = False
        lic = bool(re.search(r"<!--[^>]*licen[cs]e", src, re.I | re.S))
        load = "chromium not installed on the server"
        if ch:
            try:
                r = subprocess.run([ch, "--headless", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=6000", "--enable-logging=stderr",
                                    "--v=0", "--dump-dom", "file://" + p], capture_output=True, text=True, timeout=60)
                errs = re.findall(r"Uncaught [^\n\"]{0,120}", r.stderr)
                load = ("loads OK" if r.returncode == 0 and "<body" in r.stdout else f"failed (exit {r.returncode})") + \
                       (f"; JS errors: {'; '.join(errs[:2])}" if errs else "")
            except Exception as e:
                load = f"failed: {str(e)[:60]}"
        rows.append(f"| {f} | {'yes' if ok_parse else 'NO'} | {'yes' if lic else 'NO'} | {load} |")
    open(f"{CODE}/VALIDATION.md", "w").write("# Demo checks\n\n| file | parses | licence comment | headless Chromium |\n|---|---|---|---|\n" + "\n".join(rows) + "\n")
    return len(rows)


def fallback_section(notes, topics, title):
    sel = sorted([n for n in notes if n["topic"] in topics], key=lambda n: (RANK.get(n["tag"], 3), n["topic"]))
    lines = [f"## {title} (raw sourced findings: the AI write-up for this section didn't finish)"]
    for n in sel[:80]:
        num = f" ({n['numbers']})" if n.get("numbers") else ""
        lines.append(f"- {n['finding']}{num} [{n['tag']}]({n['source_url']})")
    return "\n".join(lines) if sel else f"## {title}\nNo sourced data found."


def build_final():
    """Always produce usable files from whatever exists (Gemini parts where written, sourced raw findings otherwise)."""
    notes = all_notes()
    os.makedirs(FINAL, exist_ok=True)
    part = lambda n: open(f"{PARTS}/{n}.md", encoding="utf-8").read() if os.path.exists(f"{PARTS}/{n}.md") else None
    head = ("<!-- Built by the Growth Architect research study from {n} sourced findings ({d}). Tags: PROVEN = data/test, "
            "EXPERT = named pro, OPINION = everything else. -->\n").format(n=len(notes), d=now().strftime("%Y-%m-%d %H:%M"))
    ws = [head, "# Website standards library (website-prompt-architect)\n"]
    for nm, title, tops in [("ws-rules", "Rules with exact numbers", ["conversion", "speed-seo-a11y"]),
                            ("ws-category", "Per-category style guide", ["design-by-category"]),
                            ("ws-sections", "Section library", ["conversion", "design-by-category"]),
                            ("ws-interactive", "Interactive patterns", ["interactive", "github"]),
                            ("ws-checklists", "Conversion + validation checklists", ["conversion", "speed-seo-a11y", "experts", "pro-extra"])]:
        ws.append(part(nm) or fallback_section(notes, tops, title))
    demos = sorted(f for f in os.listdir(CODE) if f.endswith(".html")) if os.path.isdir(CODE) else []
    if demos:
        ws.append("## Working demos\n" + "\n".join(f"- code/{d}" for d in demos) + "\nSee code/VALIDATION.md for the checks.")
    open(f"{FINAL}/website-standards.md", "w", encoding="utf-8").write("\n\n".join(ws) + "\n")
    ad = [head, "# Ad standards library (higgsfield-ad-architect)\n"]
    for nm, title, tops in [("ad-concepts", "Concepts per category", ["targeting"]), ("ad-hooks", "Hooks", ["ad-structure"]),
                            ("ad-pacing", "Pacing, edit and text rules", ["ad-structure"]), ("ad-higgsfield", "Higgsfield model/preset guide", ["higgsfield", "comparison"]),
                            ("ad-prompts", "Prompt library", ["prompts"]), ("ad-checks", "Breakdowns + final checks", ["ad-breakdowns"])]:
        ad.append(part(nm) or fallback_section(notes, tops, title))
    open(f"{FINAL}/ad-standards.md", "w", encoding="utf-8").write("\n\n".join(ad) + "\n")
    st = rjson(STATE, {}) or {}
    rep = part("report")
    if not rep:
        cnt = {t: sum(n["tag"] == t for n in notes) for t in TAGS}
        rep = (f"# Growth Architect research study: report (automatic version)\n\n{len(notes)} sourced findings: {cnt}.\n\n"
               + fallback_section([n for n in notes if n["study"] == "website"], {n["topic"] for n in notes}, "Website findings").replace("\n- ", "\n1. ", 15)
               + "\n\n" + fallback_section([n for n in notes if n["study"] == "ads"], {n["topic"] for n in notes}, "Ad findings"))
    unreach = st.get("unreachable", {})
    if unreach:
        rep += "\n\n## Appendix: every page the study could not read\n" + "\n".join(f"- {u}: {w}" for u, w in unreach.items())
    open(f"{FINAL}/REPORT.md", "w", encoding="utf-8").write(rep + "\n")
    write_references(notes)
    if demos:
        validate_code()
    zp = f"{R}/final.zip"
    with zipfile.ZipFile(zp + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(FINAL):
            for f in files:
                full = os.path.join(root, f)
                z.write(full, os.path.join("final", os.path.relpath(full, FINAL)))
    os.replace(zp + ".tmp", zp)
    return len(notes)


def write_references(notes):
    srcs = {}
    try:
        for line in open(SOURCES, encoding="utf-8"):
            try:
                s = json.loads(line)
            except Exception:
                continue
            if s.get("off_topic") or s.get("probe"):
                continue
            k = norm(s["url"])
            e = srcs.setdefault(k, {**s, "uses": 0})
            e["uses"] += 1
            e["title"] = e.get("title") or s.get("title")
    except FileNotFoundError:
        pass
    cnt = {}
    for n in notes:
        k = norm(re.sub(r"[&?]t=\d+s$", "", n["source_url"]))
        cnt[k] = cnt.get(k, 0) + 1
    out = ["# References\n", "Every link below was opened by the study (web page fetched, video watched by Gemini, repo read from the GitHub API) "
           "or cited by Google Search grounding. Sorted by how many findings came from it.\n"]
    stores = {}
    for n in notes:
        for e in n.get("examples") or []:
            if isinstance(e, dict) and e.get("url"):
                stores.setdefault(n.get("subtopic", "")[:70], {})[e["url"]] = e.get("name") or host(e["url"])
    if stores:
        out.append("## Example stores (by category)")
        for cat, d in stores.items():
            out.append(f"**{cat}**: " + ", ".join(f"[{nm}]({u})" for u, nm in list(d.items())[:10]))
    ads = [n for n in notes if n.get("ad")]
    if ads:
        out.append("\n## Ads broken down shot by shot")
        for n in ads:
            a = n["ad"]
            out.append(f"- [{a.get('brand') or 'ad'} - {a.get('product') or ''}]({n['source_url']}) ({a.get('category') or '?'}, {a.get('structure') or '?'}) [{n['tag']}]")
    groups = {"github": "Repos", "youtube": "Videos", "web": "Articles and pages"}
    for typ, title in groups.items():
        rows = [s for s in srcs.values() if s.get("type") == typ]
        for study in ("website", "ads"):
            sel = sorted([s for s in rows if s.get("study") == study], key=lambda s: -cnt.get(norm(s["url"]), 0))
            sel = [s for s in sel if cnt.get(norm(s["url"]), 0) or typ == "github"][:60]
            if sel:
                out.append(f"\n## {title} ({'websites' if study == 'website' else 'ads'})")
                for s in sel:
                    extra = f" - {s.get('stars')} stars, {s.get('licence')}" if typ == "github" else ""
                    out.append(f"- [{(s.get('title') or host(s['url']))[:100]}]({s['url']}) ({s['topic']}, {cnt.get(norm(s['url']), 0)} findings){extra}")
    open(f"{FINAL}/references.md", "w", encoding="utf-8").write("\n".join(out) + "\n")


def assembly_chunk(st):
    a = st["assembly"]
    did = []
    if not a.get("fallback"):
        build_final(); a["fallback"] = True; did.append("first full set of files written (raw sourced findings)")
    allowed = calls_allowed(st)
    B = Budget(st, min(allowed, 2))        # 2 big calls per chunk: keeps far below the per-minute token limit
    notes = all_notes()
    jobs = [("part", p[0]) for p in PARTS_PLAN] + [("demos", i) for i in range(0, len(DEMOS), 2)]
    for kind, key in jobs:
        jid = f"{kind}:{key}"
        if a.get(jid) == "done" or a.get(jid + ":tries", 0) >= 2:
            continue
        if B.left <= 0 or time.time() - T0 > CHUNK_SECONDS or now() >= END - datetime.timedelta(minutes=3):
            break
        a[jid + ":tries"] = a.get(jid + ":tries", 0) + 1
        try:
            r = asm_part(key, notes, B) if kind == "part" else asm_demos(DEMOS[key:key + 2], notes, B)
            a[jid] = "done"; did.append(r)
        except RateLimited as e:
            a[jid + ":tries"] -= 1
            st["errors"].append(f"{now():%m-%d %H:%M} assembly 429: {str(e)[:100]}"); did.append("429, will retry next chunk")
            if "chunk call budget" not in str(e):
                st["backoff_until"] = (now() + datetime.timedelta(minutes=20)).isoformat()
            break
        except Exception as e:
            st["errors"].append(f"{now():%m-%d %H:%M} assembly {jid}: {str(e)[:150]}"); did.append(f"{jid} failed")
        wjson(STATE, st)
    build_final()
    left = [j for j in (f"{k}:{v}" for k, v in jobs) if st["assembly"].get(j) != "done"]
    did.append(f"final folder rebuilt, {len(jobs) - len(left)}/{len(jobs)} write-ups done")
    return did, B.used


# ---------------- status ----------------
def write_status(q, st, force=False, quiet=False):
    last = st.get("last_status")
    if not force and last and now() - datetime.datetime.fromisoformat(last) < datetime.timedelta(hours=6):
        return
    tasks = q["tasks"]
    c = lambda s: sum(t["status"] == s for t in tasks)
    notes = all_notes()
    by = {}
    for n in notes:
        k = f"{n['study']}/{n['topic']}"
        by.setdefault(k, {t: 0 for t in TAGS})[n["tag"]] += 1
    done_times = sorted(t["done_at"] for t in tasks if t.get("done_at"))
    recent = [d for d in done_times if d >= (now() - datetime.timedelta(hours=24)).isoformat()[:16]]
    left = c("todo") + c("running")
    per_hour = len(recent) / 24 if recent else 0
    eta = (now() + datetime.timedelta(hours=left / per_hour)).strftime("%a %b %d %I:%M %p") if per_hour else "unknown yet"
    phase = "research" if now() < RESEARCH_END else ("assembly" if now() < END else "finished")
    lines = [f"# Growth research study: status ({now():%a %b %d %I:%M %p} Toronto)", "",
             f"- Phase: **{phase}** (research until Wed Dec 2 4:00 PM, assembly 4-8 PM)",
             f"- Tasks: {c('done')} done, {left} left, {c('failed')} failed, {len(tasks)} total (cap {QUEUE_CAP})",
             f"- Findings saved: {len(notes)} (PROVEN {sum(n['tag']=='PROVEN' for n in notes)}, EXPERT {sum(n['tag']=='EXPERT' for n in notes)}, OPINION {sum(n['tag']=='OPINION' for n in notes)})",
             f"- Gemini calls today (quota day from 3 AM): {st['calls'].get(st.get('key', KEYID) + ' ' + qday(), 0)} of {st.get('cap', DAILY_CAP)} ({st.get('key', KEYID)} key)",
             f"- Backing off until: {st['backoff_until'][:16]}" if st.get("backoff_until") and st["backoff_until"] > now().isoformat() else "- Rate limits: none active",
             f"- ETA to finish the queue at the current pace: {eta} (anything not done by 4 PM Wed is skipped)",
             "", "## Findings by topic", "| topic | PROVEN | EXPERT | OPINION |", "|---|---|---|---|"]
    lines += [f"| {k} | {v['PROVEN']} | {v['EXPERT']} | {v['OPINION']} |" for k, v in sorted(by.items())]
    lines += ["", "## Gemini calls per quota day"] + [f"- {d}: {n}" for d, n in sorted(st["calls"].items())]
    lines += ["", "## Recent errors"] + ([f"- {e}" for e in st["errors"][-12:]] or ["- none"])
    lines += ["", f"## Unreachable pages ({len(st['unreachable'])})"] + [f"- {u}: {w}" for u, w in list(st["unreachable"].items())[-15:]]
    open(STATUS, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    if quiet:
        return
    st["last_status"] = now().isoformat()
    logline(f"STATUS {phase}: {c('done')}/{len(tasks)} tasks done, {len(notes)} findings, {used_today(st)} Gemini calls today, ETA {eta}")


# ---------------- entry points ----------------
def chunk():
    q, st = load()
    t = now()
    if t >= END:
        return finish()
    st["chunks"] += 1
    st["key"], st["cap"] = KEYID, DAILY_CAP
    if t >= RESEARCH_END:
        did, used = assembly_chunk(st)
        allowed = used
    else:
        did, used, allowed = research_chunk(q, st)
        if allowed == 0 and not did:
            did = [f"no Gemini calls allowed right now ({used_today(st)}/{DAILY_CAP} used today"
                   + (f", backing off until {st['backoff_until'][11:16]}" if st.get("backoff_until") and st["backoff_until"] > t.isoformat() else "") + ")"]
    save(q, st)
    write_status(q, st)
    save(q, st)
    msg = f"chunk {st['chunks']}: {used} call(s), {used_today(st)}/{DAILY_CAP} today | " + (" | ".join(did) or "nothing to do")
    say(msg); logline(msg[:400])


def finish():
    q, st = load()
    n = build_final()
    st["finished"] = now().isoformat()
    save(q, st)
    write_status(q, st, force=True)
    save(q, st)
    open(f"{R}/FINISHED", "w").write(now().isoformat() + "\n")      # run_study.sh removes the cron lines when it sees this
    logline(f"FINISHED: {n} findings, final folder + {R}/final.zip ready")
    say(f"finished: {n} findings; {R}/final.zip")


def status():
    """Read-only for queue/state (a chunk may be running): only status.md is rewritten."""
    q, st = load()
    write_status(q, st, force=True, quiet=True)
    print(open(STATUS, encoding="utf-8").read())


if __name__ == "__main__":
    {"init": init, "chunk": chunk, "finish": finish, "status": status}[sys.argv[1] if len(sys.argv) > 1 else "chunk"]()
