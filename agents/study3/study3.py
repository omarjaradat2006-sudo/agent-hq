"""Growth Architect RESEARCH STUDY, ROUND 3 (48 hours, free Gemini only, zero Claude).

Goal: what makes a product video ad DRIVE SALES (not just look good), and how a store owner films and edits it on a phone.
Gaps: (1) 40+ ads with real evidence they sold -> winning-formulas.md, (2) phone filming kits per category -> filming-kits.md,
(3) editing phone clips into ads -> phone-edit-recipe.md, (4) AI footage vs real -> ai-vs-real.md, (5) what UGC creators,
agencies and AI ad tools charge -> pricing.md. Plus REPORT.md and references.md, zipped to ~/growth-research/round3.zip.

  study3.py init | chunk | finish | status | stoptime     (cron runs `chunk` every 20 minutes; see run_study3.sh)

Fixes from round 2, built in:
- The write-up always gets its Gemini calls: research stops spending Gemini calls on the quota day the write-up runs in (it
  only does free fetching then), the write-up starts at hour 36 (12 hours, ~36 chunks), a "quota out" during the write-up
  waits 30 minutes instead of until tomorrow, every write-up step is retried, and code-built versions of every file exist
  from the first write-up chunk on.
- Tags are set by code from where the evidence came from: big studies / platforms reporting their own numbers = PROVEN;
  anything learned from a YouTube video = EXPERT at most; what this study saw itself (Ad Library run length, a price on a
  vendor's page) = OBSERVED; a page repeating someone else's number = EXPERT at most.
- An ad only counts for a category when its product matches that category's keywords; otherwise it is "other".
"""
import base64, datetime, html, html.parser, json, os, re, shutil, statistics, subprocess, sys, time, urllib.error, urllib.parse
import urllib.request, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gemini"))
sys.path.insert(0, HERE)
import gemini as G     # noqa: E402
import sources as S    # noqa: E402

TZ = ZoneInfo("America/Toronto")
R2 = os.path.expanduser(os.environ.get("STUDY2_DIR", "~/growth-research/round2"))
R = os.path.expanduser(os.environ.get("STUDY3_DIR", "~/growth-research/round3"))
QUEUE, STATE, STATUS, SOURCES = f"{R}/queue.json", f"{R}/state.json", f"{R}/status.md", f"{R}/sources.jsonl"
NOTES, WORK = f"{R}/notes", f"{R}/work"
PARTS, BACKUP, MEDIA = f"{WORK}/parts", f"{WORK}/backup", f"{WORK}/media"
SEEN = f"{WORK}/seen_urls.txt"
LOG = os.path.expanduser("~/logs/study3.log")
OUTPUTS = ["REPORT.md", "winning-formulas.md", "filming-kits.md", "phone-edit-recipe.md", "ai-vs-real.md", "pricing.md", "references.md"]
ZIP = os.path.join(os.path.dirname(R), "round3.zip")

HOURS, RESEARCH_HOURS = float(os.environ.get("STUDY3_HOURS", "48")), float(os.environ.get("STUDY3_RESEARCH_HOURS", "36"))
RESEARCH_KEY = os.environ.get("STUDY_KEY_KIND", "shared") == "research"
KEYID = "research" if RESEARCH_KEY else "shared"
DAILY_CAP = int(os.environ.get("STUDY3_DAILY_CAP") or ("150" if RESEARCH_KEY else "75"))
MAX_CALLS = 3
CHUNK_SECONDS = 14 * 60
UA = "Mozilla/5.0 (compatible; GrowthArchitectResearch/3.0; public research, 1 req/5s; +https://github.com/omarjaradat2006-sudo/agent-hq)"
UA_TOKEN = "growtharchitectresearch"
SOCIAL = re.compile(r"(^|\.)(tiktok|facebook|instagram|linkedin|x|twitter|reddit|pinterest|youtube|youtu|quora)\.(com|be)$")
SOCIAL_OK = ("ads.tiktok.com", "business.tiktok.com", "support.tiktok.com", "newsroom.tiktok.com")   # public help / business pages only
PROMO = re.compile(r"(\b\d{1,2}\s?%\s?off\b|\bsale\b|\bdiscount|\bbogo\b|buy one,? get|free gift|coupon|promo code|use code|\bcode [A-Z0-9]{3,}"
                   r"|save \$?\d+|black friday|cyber monday|limited[- ]time (offer|deal)|clearance|\bdeals?\b|% off)", re.I)
PLACEHOLDER = re.compile(r"(example\.(com|org)|verified\.com|yourstore|your-store|placeholder|domain\.com|website\.com|link\.com|url\.com)", re.I)
TAGS = ("PROVEN", "EXPERT", "OPINION", "OBSERVED")
T0 = time.time()
WEIGHTS = {1: 70, 2: 50, 3: 10, 4: 8, 5: 10}         # expected Gemini calls per gap: the scheduler keeps gaps in step
GAP_NAMES = {1: "Sales-driving ad formulas", 2: "Phone filming kits", 3: "Editing phone clips into ads", 4: "AI footage vs real",
             5: "Pricing benchmarks"}
CATS = {c[0]: c for c in S.CATEGORIES}

# ---------------- time + files ----------------
def now():
    return datetime.datetime.now(TZ)


def qday(t=None):
    """Gemini's free quota day starts at 3 AM Toronto (midnight Pacific)."""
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
    print(f"{time.strftime('%F %T')} study3: {m}", flush=True)


def logline(m):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a") as f:
        f.write(f"{now():%F %H:%M} {m}\n")


def window(st):
    start = datetime.datetime.fromisoformat(st["started"])
    return start, start + datetime.timedelta(hours=RESEARCH_HOURS), start + datetime.timedelta(hours=HOURS)


def fmt(t):
    return t.strftime("%a %b %d %-I:%M %p")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")[:60]


# ---------------- links we have actually seen ----------------
def host(u):
    return (urllib.parse.urlsplit(u or "").hostname or "").lower().removeprefix("www.")


def yt_id(u):
    m = re.search(r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([\w-]{11})", u or "")
    return m.group(1) if m else None


def lnorm(u):
    u = (u or "").strip().rstrip(".,;:'\"")
    v = yt_id(u)
    if v:
        return "yt:" + v
    s = urllib.parse.urlsplit(u)
    return host(u) + s.path.rstrip("/").lower()


_seen = None


def seen():
    global _seen
    if _seen is None:
        _seen = set()
        try:
            _seen = {l.strip() for l in open(SEEN, encoding="utf-8") if l.strip()}
        except FileNotFoundError:
            pass
    return _seen


def mark_seen(*urls):
    s, new = seen(), []
    for u in urls:
        if u and str(u).startswith("http"):
            k = lnorm(u)
            if k and k not in s:
                s.add(k); new.append(k)
    if new:
        os.makedirs(WORK, exist_ok=True)
        with open(SEEN, "a", encoding="utf-8") as f:
            f.write("\n".join(new) + "\n")


def add_source(url, title, kind, gap, extra=None):
    with open(SOURCES, "a", encoding="utf-8") as f:
        f.write(json.dumps({"url": url, "title": title, "type": kind, "gap": gap, "at": now().isoformat(timespec="minutes"),
                            **(extra or {})}, ensure_ascii=False) + "\n")


# ---------------- polite HTTP with a wildcard-aware robots.txt ----------------
class Robots:
    def __init__(self, text=None, allow_all=False, deny_all=False):
        self.groups, self.allow_all, self.deny_all = [], allow_all, deny_all
        cur, last_agent = None, False
        for line in (text or "").splitlines():
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            k, v = [x.strip() for x in line.split(":", 1)]
            k = k.lower()
            if k == "user-agent":
                if cur is None or not last_agent:
                    cur = {"agents": [], "rules": [], "delay": None}
                    self.groups.append(cur)
                cur["agents"].append(v.lower()); last_agent = True
            elif cur is not None:
                last_agent = False
                if k in ("allow", "disallow"):
                    cur["rules"].append((k == "allow", v))
                elif k == "crawl-delay":
                    try:
                        cur["delay"] = float(v)
                    except ValueError:
                        pass

    def group(self):
        for g in self.groups:
            if any(a != "*" and a in UA_TOKEN for a in g["agents"]):
                return g
        for g in self.groups:
            if "*" in g["agents"]:
                return g
        return None

    def delay(self):
        g = self.group()
        return min(20.0, g["delay"]) if g and g["delay"] else 0

    @staticmethod
    def _match(pat, path):
        rx = re.escape(pat).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        return re.match(rx, path) is not None

    def can(self, url):
        if self.deny_all:
            return False
        if self.allow_all:
            return True
        g = self.group()
        if not g:
            return True
        s = urllib.parse.urlsplit(url)
        path = (s.path or "/") + (("?" + s.query) if s.query else "")
        best_len, best_allow = -1, True
        for allow, pat in g["rules"]:
            if not pat:
                continue
            if self._match(pat, path) and (len(pat) > best_len or (len(pat) == best_len and allow)):
                best_len, best_allow = len(pat), allow
        return best_allow


_robots, _last_hit = {}, {}


class Blocked(Exception):
    pass


def _http(url, accept="text/html,*/*", maxbytes=3_000_000, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.geturl(), r.headers.get("Content-Type", ""), r.read(maxbytes)


def wait_host(h, extra=0):
    gap = time.time() - _last_hit.get(h, 0)
    need = max(5.0, extra)
    if gap < need:
        time.sleep(need - gap)
    _last_hit[h] = time.time()


def block(st, url, why):
    """Log a site that refused us once; it is never retried for the rest of the study."""
    h = host(url)
    if h and h not in st["blocked"]:
        st["blocked"][h] = f"{now():%m-%d %H:%M} {why} ({url[:120]})"
        logline(f"BLOCKED {h}: {why}")


def robots_for(st, url):
    h = host(url)
    if h not in _robots:
        base = f"{urllib.parse.urlsplit(url).scheme}://{urllib.parse.urlsplit(url).netloc}"
        wait_host(h)
        try:
            _, _, _, body = _http(base + "/robots.txt", accept="text/plain", maxbytes=500_000, timeout=15)
            _robots[h] = Robots(body.decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                _robots[h] = Robots(deny_all=True)
            elif e.code in (429, 503):
                block(st, url, f"robots.txt answered HTTP {e.code}")
                _robots[h] = Robots(deny_all=True)
            else:
                _robots[h] = Robots(allow_all=True)
        except Exception as e:
            block(st, url, f"unreachable: {str(e)[:60]}")
            _robots[h] = Robots(deny_all=True)
    return _robots[h]


CHALLENGE = re.compile(r"cf-chl|challenge-platform|captcha|access denied|attention required|are you a robot|"
                       r"request blocked|unusual traffic|bot protection|enable cookies to continue", re.I)


def get(st, url, accept="text/html,*/*", maxbytes=3_000_000, binary=False):
    """Polite public GET -> (final_url, content_type, text|bytes) or None. Never retries a host that blocked us."""
    h = host(url)
    if not h or h in st["blocked"]:
        return None
    if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK) and not (h == "tiktok.com" and "/business/" in url):
        return None
    rb = robots_for(st, url)
    if h in st["blocked"]:
        return None
    if not rb.can(url):
        st["unreachable"][url] = "robots.txt disallows"
        return None
    wait_host(h, rb.delay())
    try:
        code, final, ctype, body = _http(url, accept, maxbytes)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429, 503):
            block(st, url, f"HTTP {e.code}")
        else:
            st["unreachable"][url] = f"HTTP {e.code}"
        return None
    except Exception as e:
        st["unreachable"][url] = f"fetch failed: {str(e)[:80]}"
        return None
    if binary:
        mark_seen(url, final)
        return final, ctype, body
    text = body.decode("utf-8", "ignore")
    if len(text) < 6000 and CHALLENGE.search(text[:6000]):
        block(st, url, "bot check / challenge page")
        return None
    mark_seen(url, final)
    return final, ctype, text


class Page(html.parser.HTMLParser):
    """Visible text + title + date + links (with the heading each link sits under)."""

    def __init__(self, base):
        super().__init__()
        self.base, self.out, self.skip, self.title, self.date = base, [], 0, "", ""
        self.links, self._t, self._h, self.heading, self._a = [], False, None, "", None

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag in ("script", "style", "noscript", "svg", "template"):
            self.skip += 1
        if tag == "title":
            self._t = True
        if tag in ("h1", "h2", "h3"):
            self._h = []
        if tag == "meta" and not self.date and (a.get("property") or a.get("name") or "") in (
                "article:published_time", "og:updated_time", "date", "publish-date", "article:modified_time"):
            self.date = (a.get("content") or "")[:10]
        if tag == "a" and a.get("href"):
            self._a = [urllib.parse.urljoin(self.base, a["href"]), []]
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "tr", "br", "div", "section"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "svg", "template") and self.skip:
            self.skip -= 1
        if tag == "title":
            self._t = False
        if tag in ("h1", "h2", "h3") and self._h is not None:
            self.heading = " ".join("".join(self._h).split())[:120]; self._h = None
        if tag == "a" and self._a:
            self.links.append((self._a[0], " ".join("".join(self._a[1]).split())[:80], self.heading)); self._a = None

    def handle_data(self, d):
        if self._t:
            self.title += d
        elif not self.skip:
            self.out.append(d)
            if self._h is not None:
                self._h.append(d)
            if self._a:
                self._a[1].append(d)


def parse_page(raw, base):
    p = Page(base)
    try:
        p.feed(raw)
    except Exception:
        pass
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return {"title": html.unescape(p.title.strip())[:200], "date": p.date, "text": text, "links": p.links}


def read_page(st, url, minlen=800):
    """Fetch + parse a public article. Links found inside it count as 'seen' (they appeared in a fetched page)."""
    g = get(st, url)
    if not g or ("html" not in g[1] and "text" not in g[1]):
        return None
    final, _, raw = g
    p = parse_page(raw, final)
    if len(p["text"]) < minlen:
        st["unreachable"][url] = "JavaScript-only or empty page"
        return None
    mark_seen(*[l[0] for l in p["links"]])
    p["url"] = final
    return p


def sitemap_locs(st, url, depth=0, hint=None, cap=6000):
    """All <loc> URLs of a sitemap (follows a sitemap index one level, child sitemaps filtered by `hint`)."""
    g = get(st, url, accept="application/xml,text/xml,*/*", maxbytes=8_000_000)
    if not g:
        return []
    locs = [html.unescape(x.strip()) for x in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", g[2])]
    if "<sitemapindex" in g[2][:3000] and depth == 0:
        out = []
        for c in locs:
            if hint and not hint(c):
                continue
            out += sitemap_locs(st, c, 1, None, cap - len(out))
            if len(out) >= cap or time.time() - T0 > CHUNK_SECONDS - 120:
                break
        return out[:cap]
    return locs[:cap]


# ---------------- searches (Tavily capped, then free backups) ----------------
def tavily_today(st):
    return st["tavily"].get(qday(), 0)


def web_search(st, q, n=8):
    """Tavily first while the study is under 15 a day (and the shared 30 cap allows), then Mojeek/Bing.
    DuckDuckGo is skipped: it blocks the server."""
    res, used = [], "none"
    if os.environ.get("TAVILY_API_KEY") and tavily_today(st) < S.TAVILY_PER_DAY:
        st["tavily"][qday()] = tavily_today(st) + 1           # the credit is spent even if nothing useful comes back
        wjson(STATE, st)
        try:
            res = G._engine_tavily(q); used = "tavily"
        except Exception as e:
            st["errors"].append(f"{now():%m-%d %H:%M} tavily: {str(e)[:100]}")
    if not res:
        for name, fn in (("mojeek", G._engine_mojeek), ("bing", G._engine_bing)):
            try:
                res = [r for r in G._relevant(q, fn(q)) if r[1].startswith("http")]
            except Exception:
                res = []
            if res:
                used = name; break
    mark_seen(*[r[1] for r in res])
    st.setdefault("searches", []).append(f"{now():%m-%d %H:%M} [{used}] {q} -> {len(res)}")
    return res[:n], used


def yt_search(st, q, n=8, duration=None, free_first=False):
    """[{id,title,channel,secs,views}] from the YouTube Data API (YOUTUBE_API_KEY), else yt-dlp search (free, no key).
    free_first: try yt-dlp first (saves the API quota the other teams share)."""
    out, key = [], os.environ.get("YOUTUBE_API_KEY")
    if free_first:
        out = _ytdlp_search(st, q, n)
        if out:
            mark_seen(*[f"https://www.youtube.com/watch?v={v['id']}" for v in out])
            return out
    if key:
        try:
            p = {"part": "snippet", "type": "video", "maxResults": n, "q": q, "relevanceLanguage": "en", "safeSearch": "strict", "key": key}
            if duration:
                p["videoDuration"] = duration
            _, _, _, b = _http("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(p), "application/json", 2_000_000)
            ids = [i["id"]["videoId"] for i in json.loads(b).get("items", []) if i.get("id", {}).get("videoId")]
            st["yt_units"][qday()] = st["yt_units"].get(qday(), 0) + 100
            if ids:
                _, _, _, b = _http("https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(
                    {"part": "snippet,contentDetails,statistics", "id": ",".join(ids), "key": key}), "application/json", 2_000_000)
                st["yt_units"][qday()] += 1
                for v in json.loads(b).get("items", []):
                    d = v["contentDetails"]["duration"]
                    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d)
                    secs = sum(int(x or 0) * k for x, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0
                    out.append({"id": v["id"], "title": v["snippet"]["title"], "channel": v["snippet"]["channelTitle"],
                                "secs": secs, "views": int(v.get("statistics", {}).get("viewCount", 0) or 0)})
        except Exception as e:
            st["errors"].append(f"{now():%m-%d %H:%M} YouTube API: {str(e)[:100]}")
    if not out:
        out = _ytdlp_search(st, q, n)
    mark_seen(*[f"https://www.youtube.com/watch?v={v['id']}" for v in out])
    return out


def _ytdlp_search(st, q, n):
    out = []
    if True:
        yd = shutil.which("yt-dlp") or os.path.expanduser("~/bounce-venv/bin/yt-dlp")
        if os.path.exists(yd):
            try:
                r = subprocess.run([yd, "--flat-playlist", "-J", "--no-warnings", f"ytsearch{n}:{q}"], capture_output=True, text=True, timeout=90)
                for e in (json.loads(r.stdout or "{}").get("entries") or []):
                    if e.get("id"):
                        out.append({"id": e["id"], "title": e.get("title") or "", "channel": e.get("channel") or e.get("uploader") or "",
                                    "secs": int(e.get("duration") or 0), "views": int(e.get("view_count") or 0)})
            except Exception as e:
                st["errors"].append(f"{now():%m-%d %H:%M} yt-dlp search: {str(e)[:100]}")
    return out


# ---------------- queue + state ----------------
def T(id, gap, kind, priority=1, **kw):
    return {"id": id, "gap": gap, "kind": kind, "priority": priority, "status": "todo", "attempts": 0, **kw}


def seed_tasks():
    out = [T("g1-tiktok-index", 1, "tt_index", 0)]
    for cid, *_ in S.CATEGORIES:
        out.append(T(f"g1-adlibrary-{cid}", 1, "meta_lib", 0, cat=cid))
    for q in S.EVIDENCE_YT:
        out.append(T(f"g1-yt-{slug(q)}", 1, "yt_search", 0, q=q, mode="evidence", take=3, duration="medium"))
    for q in S.CASE_SEARCHES:
        out.append(T(f"g1-search-{slug(q)}", 1, "search", 1, q=q, mode="case", take=2))
    for q in S.FILM_YT:
        out.append(T(f"g2-yt-{slug(q)}", 2, "yt_search", 0, q=q, mode="film", take=2, duration="medium"))
    for cid, label, kws, brands, filmq in S.CATEGORIES:
        out.append(T(f"g2-yt-film-{cid}", 2, "yt_search", 0, q=filmq, mode="film", take=1, duration="medium", cat=cid))
        for b in brands[:5]:
            out.append(T(f"g2-brand-{cid}-{slug(b)}", 2, "yt_search", 0, q=f"{b} ad", mode="brand", brand=b, cat=cid, take=1,
                         duration="short", free_first=True))
    for q in S.EDIT_YT:
        out.append(T(f"g3-yt-{slug(q)}", 3, "yt_search", 0, q=q, mode="edit", take=2, duration="medium"))
    for q in S.EDIT_SEARCHES:
        out.append(T(f"g3-search-{slug(q)}", 3, "search", 1, q=q, mode="edit", take=2))
    out.append(T("g4-read-policies", 4, "read", 1, urls=S.AI_PAGES, mode="ai"))
    for q in S.AI_SEARCHES:
        out.append(T(f"g4-search-{slug(q)}", 4, "search", 1, q=q, mode="ai", take=2))
    for q in S.AI_YT:
        out.append(T(f"g4-yt-{slug(q)}", 4, "yt_search", 0, q=q, mode="ai", take=2, duration="medium"))
    pages = [u for _, u in S.PRICING_PAGES]
    for i in range(0, len(pages), 2):
        out.append(T(f"g5-pricing-{i // 2 + 1}", 5, "read", 1, urls=pages[i:i + 2], mode="pricing"))
    for q in S.PRICING_SEARCHES:
        out.append(T(f"g5-search-{slug(q)}", 5, "search", 1, q=q, mode="pricing", take=2))
    return out


def fresh_state():
    return {"started": now().isoformat(timespec="seconds"), "calls": {}, "gap_calls": {}, "tavily": {}, "yt_units": {},
            "errors": [], "blocked": {}, "unreachable": {}, "chunks": 0, "assembly": {}, "imported": {}, "searches": [],
            "tt": {"rendered": 0, "failed": 0, "videos": 0}}


def init():
    for d in (R, NOTES, WORK, PARTS, BACKUP, MEDIA, os.path.dirname(LOG)):
        os.makedirs(d, exist_ok=True)
    st = rjson(STATE) or fresh_state()
    q = rjson(QUEUE)
    if q and q.get("tasks"):
        say(f"queue already exists ({len(q['tasks'])} tasks): resuming")
        wjson(STATE, st)
        return q
    q = {"created": now().isoformat(), "tasks": seed_tasks()}
    st["imported"] = import_round2()
    wjson(QUEUE, q); wjson(STATE, st)
    say(f"queue written: {len(q['tasks'])} starting tasks; round 2 import: {st['imported']}")
    return q


def load():
    q = rjson(QUEUE) or init()
    st = rjson(STATE) or fresh_state()
    for k, v in fresh_state().items():
        st.setdefault(k, v)
    for t in q["tasks"]:
        if t.get("status") == "running":          # a chunk that crashed mid-task: put it back
            t["status"] = "todo"
    return q, st


def save(q, st):
    wjson(QUEUE, q)
    st["errors"] = st["errors"][-80:]
    st["searches"] = st["searches"][-80:]
    wjson(STATE, st)


def backup(q, st):
    """Hourly copy of the queue + state (the files themselves are saved after every task)."""
    h = now().strftime("%Y%m%d%H")
    if st.get("last_backup") != h:
        os.makedirs(BACKUP, exist_ok=True)
        for p in (QUEUE, STATE):
            if os.path.exists(p):
                shutil.copy(p, f"{BACKUP}/{os.path.basename(p)}.{h}")
        for old in sorted(os.listdir(BACKUP))[:-24]:
            os.remove(os.path.join(BACKUP, old))
        st["last_backup"] = h


def add_task(q, t):
    if any(x["id"] == t["id"] for x in q["tasks"]):
        return False
    q["tasks"].append(t)
    return True


# ---------------- tags (set by code, from where the evidence came from) ----------------
def named(x):
    x = str(x or "").strip()
    return bool(x) and x.lower() not in ("null", "none", "unknown", "n/a", "the author", "author", "anonymous")


def host_in(h, hosts):
    return any(h == x or h.endswith("." + x) for x in hosts)


def tag_for(n, kind):
    """kind = 'video' (learned from a YouTube video: EXPERT at most), 'observed' (this study saw it itself), 'platform'
    (a platform's own numbers, e.g. TikTok Creative Center stats) or 'page' (a web page: PROVEN only for its own numbers
    from a big study / platform host or the people who ran it; repeating someone else = EXPERT at most)."""
    nums = re.search(r"\d", str(n.get("numbers") or ""))
    if kind == "observed":
        return "OBSERVED"
    if kind == "platform":
        return "PROVEN" if nums else "OBSERVED"
    if kind == "video":
        return "EXPERT" if named(n.get("who")) else "OPINION"
    h = host(n.get("source_url"))
    cited = str(n.get("cited_source") or "")
    stem = h.split(".")[-2] if "." in h else h
    cites_other = named(cited) and stem not in cited.lower().replace(" ", "") and str(n.get("who") or "").lower() not in cited.lower()
    own_test = n.get("first_party") is True and str(n.get("method") or "").strip() and named(n.get("who"))
    if nums and not cites_other and (host_in(h, S.PROVEN_HOSTS) or own_test):
        return "PROVEN"
    return "EXPERT" if named(n.get("who")) or host_in(h, S.PROVEN_HOSTS) else "OPINION"


# ---------------- categories (a sample only counts where its PRODUCT fits) ----------------
def kw_hits(cid, text):
    t = " " + str(text or "").lower() + " "
    return sum(1 for k in CATS[cid][2] if re.search(r"(?<![a-z])" + re.escape(k) + r"(e?s)?(?![a-z])", t))


def classify(product_text, claimed=None):
    """The category whose product keywords match what the product IS (not the brand, not Gemini's label). 'other' if none."""
    claimed = claimed if claimed in CATS else None
    if claimed and kw_hits(claimed, product_text) >= 1:
        return claimed
    scores = {c: kw_hits(c, product_text) for c in CATS}
    best = max(scores, key=scores.get)
    return best if scores[best] >= 1 else "other"


# ---------------- round 2 import (re-use its ads, its edit findings and its skip lists) ----------------
R2_CAT = {"beauty": "beauty", "fashion": "apparel", "apparel": "apparel", "supplements": "supplements", "tech": "tech", "home": "home",
          "sports": "sports", "jewelry": "jewelry", "food": "food", "pets": "pets"}


def import_round2():
    got = {"ads": 0, "ads_with_claims": 0, "edit_findings": 0, "skip_urls": 0}
    skip = set(rjson(f"{R2}/work/r1_skip.json", []) or [])
    try:
        for line in open(f"{R2}/sources.jsonl", encoding="utf-8"):
            try:
                s = json.loads(line)
            except Exception:
                continue
            if s.get("type") in ("youtube", "web"):
                skip.add(lnorm(s["url"]))
    except FileNotFoundError:
        pass
    got["skip_urls"] = len(skip)
    wjson(f"{WORK}/skip.json", sorted(skip))
    for root, _, files in os.walk(f"{R2}/notes"):
        for f in files:
            n = rjson(os.path.join(root, f))
            if not n or not str(n.get("source_url", "")).startswith("http") or PLACEHOLDER.search(n["source_url"]):
                continue
            if n.get("ad") and len(n["ad"].get("shots") or []) >= 2:
                a = n["ad"]
                prod = " ".join(str(a.get(k) or "") for k in ("product", "structure"))
                cat = classify(prod, R2_CAT.get(str(a.get("category") or "").lower().split("/")[0].strip()))
                claim = a.get("result_claim")
                ev = {"type": "video claim (round 2)", "detail": claim} if claim and re.search(r"\d", str(claim)) else None
                ad = {"brand": a.get("brand"), "product": a.get("product"), "product_description": a.get("product"), "length_s": a.get("length_s"),
                      "platform": a.get("platform"), "hook_type": a.get("hook_type"), "first_line": (a.get("hook_0_3s") or {}).get("audio")
                      if isinstance(a.get("hook_0_3s"), dict) else None, "hook_0_3s": a.get("hook_0_3s"), "structure_steps": [a.get("structure")] if a.get("structure") else [],
                      "shots": a["shots"], "captions": a.get("captions"), "sound": a.get("sound"), "end_card": a.get("end_card"),
                      "why_it_sold": a.get("why_it_works"), "start": a.get("start")}
                save_note(1, cat, {"ad": ad, "category": cat, "evidence": ev, "who": n.get("who"), "source_url": n["source_url"],
                                   "source_title": n.get("source_title"), "via": "round 2 gemini-watched", "round": 2,
                                   "tag": tag_for({"who": n.get("who"), "numbers": claim}, "video") if ev else "OPINION"})
                got["ads"] += 1; got["ads_with_claims"] += bool(ev)
            elif n.get("gap") == 5 and n.get("finding"):
                kind = "video" if yt_id(n["source_url"]) else "page"
                save_note(3, "round2", {k: n.get(k) for k in ("finding", "detail", "numbers", "method", "who", "first_party", "cited_source",
                                                               "source_url", "source_title")} | {"via": "round 2", "round": 2, "tag": tag_for(n, kind)})
                got["edit_findings"] += 1
            mark_seen(n["source_url"])
    return got


# ---------------- notes ----------------
def save_note(gap, sub, n):
    d = os.path.join(NOTES, f"g{gap}", slug(sub))
    os.makedirs(d, exist_ok=True)
    i = len(os.listdir(d)) + 1
    n = {**n, "gap": gap, "sub": sub, "id": f"g{gap}-{slug(sub)}-{i}", "collected": n.get("collected") or now().isoformat(timespec="minutes")}
    wjson(os.path.join(d, f"{i:03d}.json"), n)
    return n


def all_notes(gap=None):
    out = []
    root = os.path.join(NOTES, f"g{gap}") if gap else NOTES
    for r, _, files in os.walk(root):
        for f in sorted(files):
            if f.endswith(".json"):
                n = rjson(os.path.join(r, f))
                if n:
                    out.append(n)
    return out


def ads(gap=1, evidence_only=False):
    seen_k, out = set(), []
    for n in sorted(all_notes(gap), key=lambda n: n.get("round", 3), reverse=True):
        if not n.get("ad"):
            continue
        a = n["ad"]
        k = (slug(a.get("brand")), slug(a.get("product")), yt_id(n["source_url"]) or n["source_url"])
        if k in seen_k:
            continue
        seen_k.add(k)
        if evidence_only and not n.get("evidence"):
            continue
        out.append(n)
    return out


def evidence_count(cat=None):
    return sum(1 for n in ads(1, True) if cat is None or n.get("category") == cat)


def examples(cat):
    return [n for n in ads(2) if n.get("category") == cat]


def progress(name):
    if name == "evidence":
        return evidence_count()
    if name.startswith("examples-"):
        return len(examples(name.split("-", 1)[1]))
    return 0


# ---------------- Gemini budget ----------------
class RateLimited(Exception):
    pass


class GeminiBusy(RateLimited):
    pass


def ckey():
    return f"{KEYID} {qday()}"


def used_today(st):
    return st["calls"].get(ckey(), 0)


def writeup_day(st):
    """True during research on the quota day the write-up runs in: research then only does free fetching so the write-up
    gets that whole day's Gemini quota (round 2's write-up starved)."""
    _, rend, _ = window(st)
    return now() < rend and qday() == qday(rend)


def calls_allowed(st):
    if st.get("backoff_until") and now().isoformat() < st["backoff_until"]:
        return 0
    if writeup_day(st):
        return 0
    return max(0, min(MAX_CALLS, DAILY_CAP - used_today(st)))


class Budget:
    def __init__(self, st, allowed, writeup=False):
        self.st, self.left, self.used, self.heavy, self.writeup = st, allowed, 0, False, writeup

    def ask(self, gap, prompt, system=None, json_out=True, heavy=False, lite=True, temperature=0.3, **kw):
        if self.left <= 0:
            raise RateLimited("chunk call budget used")
        if self.used:
            time.sleep(40 if (heavy or self.heavy) else 15)     # video calls are big: stay under the per-minute token limit
        self.left -= 1; self.used += 1; self.heavy = heavy
        st = self.st
        st["calls"][ckey()] = st["calls"].get(ckey(), 0) + 1
        st["gap_calls"][str(gap)] = st["gap_calls"].get(str(gap), 0) + 1
        wjson(STATE, st)
        try:
            text, _ = G.generate(prompt, system, search=False, json_out=json_out, temperature=temperature, retries=1, lite=lite, **kw)
            return text
        except G.QuotaOut as e:
            # research: wait for the 3 AM reset. write-up: try again in 30 min (another model or key may have room)
            st["backoff_until"] = ((now() + datetime.timedelta(minutes=30)) if self.writeup else next_reset()).isoformat()
            raise RateLimited(str(e)[:200])
        except RuntimeError as e:
            if "429" in str(e):
                raise RateLimited(str(e)[:200])
            if re.search(r"No Gemini Flash model|All Gemini models failed", str(e)) and "HTTP 400" not in str(e):
                raise GeminiBusy(str(e)[:200])
            raise


SYSTEM = ("You are a meticulous research assistant for Growth Architect (an AI that makes product video ads for Shopify stores). "
          "Report ONLY what the given page, video or data actually shows. Never invent numbers, names, quotes, stats or links. "
          "If unsure, leave it out.")
FINDING = ('{"page": 1, "finding": "one clear sentence someone can act on", "detail": "how / context", '
           '"numbers": "exact figures from the source or null", "method": "how the source got it: own test of N ads, A/B test, survey of '
           'N people, platform data, official policy, price list... or null if it is just an opinion", '
           '"who": "named author or organisation that ran it or said it, or null", "first_party": true if THIS source\'s own '
           'authors/organisation ran the test or own the data, false if they repeat someone else, "cited_source": "who they cite, or null"')
AD3 = ('{"brand": "...", "product": "...", "product_description": "plain words: what the product physically is", '
       '"category": "one of: ' + ", ".join(CATS) + ', other", "start": "m:ss where the ad starts in this video, or 0:00", '
       '"length_s": 0, "platform": "TikTok / Meta / YouTube / unknown", '
       '"evidence": "EXACTLY what the source says proves it sold (e.g. ran 9 months in the Meta Ad Library, $2M spend, 3.1x ROAS), or null", '
       '"hook_type": "question / bold claim / problem callout / demo-first / social proof / curiosity / before-after / other", '
       '"first_line": "the exact first words spoken or on screen", "structure_steps": ["ordered from: hook, problem, agitation, demo, '
       'proof, benefits, offer, CTA, other"], "offer_at_s": "seconds when a price/offer first appears, or null", "offer_text": "exact or null", '
       '"voiceover": "what the voice says (key lines exact)", "talent": "UGC creator / founder / model / voice only / none", '
       '"captions": "burned-in caption style or none", "cta_wording": "exact CTA words or null", '
       '"shots": [{"start_s": 0.0, "end_s": 1.5, "shot": "shot size + angle + subject + action", "camera": "handheld / tripod / gimbal / '
       'top-down...", "transition_in": "cut / swipe / whip / zoom / match cut / jump cut", "text_on_screen": "exact words or null"}], '
       '"sound": "voiceover / music / trending audio / sfx", "end_card": {"present": true, "length_s": 0, "content": "..."}, '
       '"filmed_on_phone_likely": true, "why_it_sold": "..."}')


# ---------------- rendering JavaScript pages (headless Chromium, same robots + politeness rules) ----------------
def chromium():
    for c in ("chromium", "chromium-browser", "google-chrome"):
        p = shutil.which(c)
        if p:
            return p
    return "/snap/bin/chromium" if os.path.exists("/snap/bin/chromium") else None


def render(st, url):
    ch, h = chromium(), host(url)
    if not ch or not h or h in st["blocked"]:
        return None
    rb = robots_for(st, url)
    if h in st["blocked"] or not rb.can(url):
        st["unreachable"].setdefault(url, "robots.txt disallows")
        return None
    wait_host(h, rb.delay())
    try:
        r = subprocess.run([ch, "--headless=new", "--no-sandbox", "--disable-gpu", "--mute-audio", "--hide-scrollbars",
                            "--virtual-time-budget=15000", f"--user-agent={UA}", "--dump-dom", url], capture_output=True, text=True, timeout=120)
        raw = r.stdout or ""
    except Exception as e:
        st["unreachable"][url] = f"render failed: {str(e)[:60]}"
        return None
    p = parse_page(raw, url)
    if len(p["text"]) < 1500 and CHALLENGE.search(raw[:200000]):
        block(st, url, "bot check / challenge page (rendered)")
        return None
    if len(p["text"]) < 200:
        st["unreachable"][url] = "rendered page empty"
        return None
    mark_seen(url, *[l[0] for l in p["links"]])
    p["url"], p["raw"] = url, raw
    return p


def read_any(st, url, minlen=600):
    """Plain fetch first; JavaScript-only pages (pricing pages, TikTok) are rendered with headless Chromium."""
    p = read_page(st, url, minlen)
    if p:
        return p
    if "JavaScript" in st["unreachable"].get(url, "") or "HTTP 40" not in st["unreachable"].get(url, "x"):
        if host(url) not in st["blocked"]:
            p = render(st, url)
            if p and len(p["text"]) >= minlen // 2:
                return p
    return None


# ---------------- GAP 1: TikTok Creative Center + Ad Library + case studies ----------------
def h_tt_index(t, st, B, q):
    """TikTok's public business sitemaps (robots.txt allows everything): top-ad pages, success stories, help-center articles."""
    urls = []
    for sm in S.TT_SITEMAPS:
        urls += sitemap_locs(st, sm, cap=20000)
    help_urls = sitemap_locs(st, S.TT_HELP_SITEMAP, cap=20000)
    top = sorted({u for u in urls if re.search(r"creativecenter/(?:inspiration/)?topads/\d+", u)})
    if len(top) < 10:                                       # not in the sitemap: render the public top-ads list
        p = render(st, S.TT_TOPADS_LIST)
        if p:
            top += sorted({l[0] for l in p["links"] if re.search(r"topads/\d+", l[0])})
    stories = [u for u in urls if any(w in u for w in S.CASE_URL_WORDS) and "topads" not in u and "/en" in u]
    made = 0
    for u in top[:S.TT_TOPADS_MAX]:
        made += add_task(q, T(f"g1-ttad-{re.search(r'topads/(\d+)', u).group(1)}", 1, "tt_ad", 1, url=u, until=("evidence", 60)))
    by_cat = {}
    for u in stories:
        c = classify(urllib.parse.urlsplit(u).path.replace("-", " ").replace("/", " "))
        if c != "other" and len(by_cat.setdefault(c, [])) < 2:
            by_cat[c].append(u)
    for c, us in by_cat.items():
        made += add_task(q, T(f"g1-story-{c}", 1, "read", 1, urls=us, mode="case"))
    for gap, words in S.HELP_WORDS.items():
        picks = [u for u in help_urls if "/en" in u and any(w in u.lower() for w in words)][:4]
        for i in range(0, len(picks), 2):
            made += add_task(q, T(f"g{gap}-tthelp-{i // 2 + 1}", gap, "read", 1, urls=picks[i:i + 2], mode="edit" if gap == 3 else "ai"))
    wjson(f"{WORK}/tiktok_index.json", {"topads": top[:200], "stories": stories[:300], "help": len(help_urls)})
    return [f"TikTok: {len(top)} top-ad pages, {len(stories)} success stories, {len(help_urls)} help pages; {made} tasks"]


def mp4s(raw):
    out = []
    for u in re.findall(r"https?:[^\"'\s<>]+?\.mp4[^\"'\s<>]*", html.unescape(raw.replace("\\u002F", "/").replace("\\/", "/"))):
        if u not in out:
            out.append(u)
    for u in re.findall(r"<video[^>]+src=\"([^\"]+)\"", raw):
        u = html.unescape(u)
        if u.startswith("http") and u not in out:
            out.insert(0, u)
    return out[:3]


def video_part(st, urls, name):
    for u in urls:
        g = get(st, u, accept="video/mp4,*/*", maxbytes=18_000_000, binary=True)
        if g and len(g[2]) > 50_000 and len(g[2]) < 18_000_000:
            p = f"{MEDIA}/{name}.mp4"
            os.makedirs(MEDIA, exist_ok=True)
            open(p, "wb").write(g[2])
            st["tt"]["videos"] += 1
            return {"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(g[2]).decode()}}
    return None


def stats_on_page(stats, text):
    """Keep only stats whose value really appears in the rendered page text."""
    out, low = {}, text.lower()
    for k, v in (stats or {}).items():
        v = str(v or "").strip()
        if v and v.lower() not in ("null", "none") and re.search(r"\d", v) and v.lower() in low:
            out[k] = v
    return out


def h_tt_ad(t, st, B, q):
    if progress("evidence") >= 60 or st["tt"]["failed"] >= 5 and st["tt"]["rendered"] == 0:
        t["skipped"] = True
        return ["skipped (enough evidence ads, or TikTok won't render on this server)"]
    p = render(st, t["url"])
    if not p:
        st["tt"]["failed"] += 1
        return ["top-ad page did not render"]
    st["tt"]["rendered"] += 1
    vid = video_part(st, mp4s(p["raw"]), t["id"])
    parts = ([vid] if vid else []) + [{"text": "This is a TikTok Creative Center TOP AD page (TikTok lists it as a top-performing ad). "
              + ("The ad video is attached: break it down shot by shot. " if vid else "The video could not be downloaded: fill only "
                 "what the page text shows, shots = []. ")
              + "Copy the page's stats EXACTLY as written (CTR, likes, comments, shares, budget, objective, industry, region, period). "
              f"Return ONLY JSON: {{\"ad\": {AD3}, \"stats\": {{\"ctr\": \"...\", \"likes\": \"...\", \"comments\": \"...\", \"shares\": \"...\", "
              "\"budget\": \"...\", \"objective\": \"...\", \"industry\": \"...\", \"region\": \"...\", \"period\": \"...\"}}\n\nPAGE TEXT:\n"
              + p["text"][:8000]}]
    d = G.parse_json(B.ask(1, parts, SYSTEM, heavy=bool(vid)))
    a = d.get("ad") or {}
    if not isinstance(a, dict) or not (a.get("product") or a.get("brand")):
        return ["no ad found on the page"]
    stats = stats_on_page(d.get("stats"), p["text"])
    a["shots"] = clean_shots(a.get("shots"))
    a["no_video"] = not vid
    cat = classify(f"{a.get('product')} {a.get('product_description')} {stats.get('industry', '')}", a.get("category"))
    n = {"ad": a, "category": cat, "evidence": {"type": "TikTok Creative Center top ad", "stats": stats}, "numbers": json.dumps(stats) if stats else None,
         "who": "TikTok Creative Center", "source_url": t["url"], "source_title": p["title"], "via": "rendered + gemini", "round": 3}
    n["tag"] = tag_for(n, "platform")
    save_note(1, cat, n)
    add_source(t["url"], p["title"], "tiktok-topad", 1, {"category": cat, "video": bool(vid)})
    return [f"top ad: {a.get('brand')} / {a.get('product')} -> {cat}, {len(a['shots'])} shots, stats {list(stats)}"]


def h_meta_lib(t, st, B, q):
    """Meta Ad Library through Meta's official API (facebook.com's robots.txt blocks crawling the Ad Library pages). Needs a
    free META_AD_LIBRARY_TOKEN in ~/.agent-hq.env; commercial ads are only in the API for ads shown in the EU."""
    tok = os.environ.get("META_AD_LIBRARY_TOKEN")
    if not tok:
        t["skipped"] = True
        return ["no META_AD_LIBRARY_TOKEN: Ad Library skipped"]
    cat, found = t["cat"], []
    for brand in CATS[cat][3][:4]:
        p = {"search_terms": brand, "ad_type": "ALL", "ad_active_status": "ALL", "ad_reached_countries": json.dumps(["FR", "DE", "IE", "NL", "ES", "IT"]),
             "fields": "id,page_name,ad_delivery_start_time,ad_delivery_stop_time,ad_creative_bodies,ad_creative_link_titles,"
                       "ad_creative_link_captions,ad_creative_link_descriptions,eu_total_reach", "limit": "60", "access_token": tok}
        try:
            time.sleep(5)
            _, _, _, b = _http("https://graph.facebook.com/v21.0/ads_archive?" + urllib.parse.urlencode(p), "application/json", 4_000_000, 40)
            rows = json.loads(b).get("data") or []
        except Exception as e:                                   # never log the URL: it holds the token
            st["errors"].append(f"{now():%m-%d %H:%M} Ad Library {brand}: {type(e).__name__} {getattr(e, 'code', '')}")
            continue
        key = slug(brand).replace("-", "")
        for r in rows:
            if key not in slug(r.get("page_name")).replace("-", "") or not r.get("ad_delivery_start_time"):
                continue
            start = datetime.datetime.fromisoformat(r["ad_delivery_start_time"][:10])
            stop = datetime.datetime.fromisoformat(r["ad_delivery_stop_time"][:10]) if r.get("ad_delivery_stop_time") else datetime.datetime.now()
            days = (stop - start).days
            if days >= 30 and r.get("ad_creative_bodies"):
                found.append({"id": r["id"], "brand": brand, "page": r.get("page_name"), "days": days, "start": r["ad_delivery_start_time"][:10],
                              "active": not r.get("ad_delivery_stop_time"), "body": r["ad_creative_bodies"][0][:1500],
                              "title": (r.get("ad_creative_link_titles") or [None])[0], "cta_caption": (r.get("ad_creative_link_captions") or [None])[0],
                              "reach": r.get("eu_total_reach")})
    found.sort(key=lambda x: -x["days"])
    keep, per = [], {}
    for f in found:
        if per.get(f["brand"], 0) < 2:
            keep.append(f); per[f["brand"]] = per.get(f["brand"], 0) + 1
    keep = keep[:6]
    for f in keep:
        mark_seen(f"https://www.facebook.com/ads/library/?id={f['id']}")
    wjson(f"{WORK}/adlibrary-{cat}.json", keep)
    if keep:
        add_task(q, T(f"g1-adlib-analyse-{cat}", 1, "meta_analyse", 1, cat=cat))
    return [f"Ad Library {cat}: {len(found)} ads ran 30+ days, kept {len(keep)}"]


def h_meta_analyse(t, st, B, q):
    rows = rjson(f"{WORK}/adlibrary-{t['cat']}.json", []) or []
    if not rows:
        return ["nothing to analyse"]
    d = G.parse_json(B.ask(1, "These are real Meta ads that ran 30+ days (long runs usually mean they sold). Only the ad COPY is "
                              "available (no video). For each, by id: hook_type, structure_steps (from: hook, problem, agitation, demo, proof, "
                              "benefits, offer, CTA), where the offer/price appears in the copy (first line / middle / end / none), offer_text "
                              "(exact or null), cta_wording (exact or null), product_description (plain words: what the product is), why_it_sold. "
                              "Return ONLY JSON: {\"ads\": [{\"id\": \"...\", \"hook_type\": \"...\", \"structure_steps\": [], \"offer_position\": "
                              "\"...\", \"offer_text\": null, \"cta_wording\": null, \"product_description\": \"...\", \"why_it_sold\": \"...\"}]}\n\n"
                              + json.dumps(rows, ensure_ascii=False)[:40000], SYSTEM))
    by = {str(x.get("id")): x for x in d.get("ads") or [] if isinstance(x, dict)}
    kept = 0
    for r in rows:
        x = by.get(str(r["id"]), {})
        first = (r["body"].strip().splitlines() or [""])[0][:200]
        cat = classify(f"{x.get('product_description')} {r.get('title') or ''}", t["cat"])
        ad = {"brand": r["brand"], "product": r.get("title"), "product_description": x.get("product_description"), "platform": "Meta",
              "first_line": first, "hook_type": x.get("hook_type"), "structure_steps": x.get("structure_steps") or [],
              "offer_position": x.get("offer_position"), "offer_text": x.get("offer_text"), "cta_wording": x.get("cta_wording") or r.get("cta_caption"),
              "copy": r["body"], "shots": [], "no_video": True, "why_it_sold": x.get("why_it_sold")}
        n = {"ad": ad, "category": cat, "evidence": {"type": "Meta Ad Library long run", "days": r["days"], "start": r["start"],
             "still_active": r["active"], "eu_reach": r.get("reach")}, "who": "Meta Ad Library", "via": "Ad Library API",
             "source_url": f"https://www.facebook.com/ads/library/?id={r['id']}", "source_title": f"{r.get('page')} ad", "round": 3}
        n["tag"] = "OBSERVED"
        save_note(1, cat, n); kept += 1
        add_source(n["source_url"], n["source_title"], "ad-library", 1, {"days": r["days"]})
    return [f"Ad Library {t['cat']}: {kept} long-running ads analysed"]


# ---------------- reading pages ----------------
READ_ASK = {
    "case": "Topic: real product video ads and the SALES results they got (brand, agency or platform case studies). For every ad or "
            "campaign with numbers, fill \"ads\" (the ad schema; evidence = the exact result numbers and who reported them) and add general "
            "lessons to \"findings\".",
    "edit": "Topic: editing short product video ads: hook first frame, cut timing, captions, music/sound, voiceover vs talking head, end "
            "cards, safe zones (exact pixels/percentages), video specs. Extract exact rules and numbers.",
    "ai": "Topic: AI-generated footage in ads vs real footage: platform AI-label rules (TikTok, Meta: what must be labelled, how, what "
          "happens if not), and data on trust, performance or sales of AI vs real ads. Set \"sub\" to one of: tiktok-rules, meta-rules, "
          "trust-data, performance-data, other.",
    "pricing": "Topic: what this vendor/report charges for video ads. Fill \"prices\" with EVERY plan or rate exactly as written; add any "
               "data on what UGC creators or agencies charge per video to \"findings\" (with numbers).",
}


def h_read(t, st, B, q):
    pages = [p for p in (read_any(st, u) for u in t["urls"]) if p]
    if not pages:
        return ["no page readable"]
    extra = {"case": f', "ads": [{AD3}]', "ai": "", "edit": "",
             "pricing": ', "prices": [{"page": 1, "vendor": "...", "plan": "...", "price": "exact as written", "per": "month / video / '
                        'year / credit pack", "videos_or_credits_included": "...", "what_you_get": "...", "price_per_video": "only if the page '
                        'states it or it is plain arithmetic of stated numbers, else null"}]'}[t["mode"]]
    sub = ', "sub": "..."' if t["mode"] == "ai" else ""
    body = "\n\n".join(f"=== PAGE {i + 1}: {p['url']} | {p['title']} | published {p['date'] or 'unknown'} ===\n{p['text'][:18000]}"
                       for i, p in enumerate(pages))
    d = G.parse_json(B.ask(t["gap"], f"{READ_ASK[t['mode']]}\nReturn ONLY JSON: {{\"findings\": [{FINDING}{sub}}}]{extra}}}\nMax 8 "
                                      f"findings per page; empty lists if a page has nothing useful.\n\n{body}", SYSTEM))
    kept = 0
    alltext = " ".join(p["text"].lower() for p in pages)

    def page_of(x):
        try:
            return pages[int(x.get("page") or 1) - 1]
        except (ValueError, IndexError, TypeError):
            return pages[0]
    for f in d.get("findings") or []:
        if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
            continue
        p = page_of(f)
        n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "method": f.get("method"), "who": f.get("who"),
             "first_party": f.get("first_party") is True, "cited_source": f.get("cited_source"), "source_url": p["url"],
             "source_title": p["title"], "date": p["date"] or None, "via": "page-read", "round": 3}
        if n["numbers"] and not any(x in alltext for x in re.findall(r"\d[\d.,]*", str(n["numbers"]))[:1]):
            n["numbers"] = None                                     # a number that isn't on the page is dropped
        n["tag"] = tag_for(n, "page")
        save_note(t["gap"], f.get("sub") if t["mode"] == "ai" and f.get("sub") else t["mode"], n); kept += 1
    for a in (d.get("ads") or []) if t["mode"] == "case" else []:
        if not isinstance(a, dict) or not a.get("evidence") or not re.search(r"\d", str(a["evidence"])):
            continue
        p = page_of(a)
        a["shots"] = clean_shots(a.get("shots"))
        a["no_video"] = True
        cat = classify(f"{a.get('product')} {a.get('product_description')}", a.get("category"))
        n = {"ad": a, "category": cat, "evidence": {"type": "case study", "detail": a["evidence"]}, "numbers": a["evidence"],
             "who": a.get("brand") or p["title"], "first_party": True, "method": "case study results", "source_url": p["url"],
             "source_title": p["title"], "via": "page-read", "round": 3}
        n["tag"] = tag_for(n, "page")
        save_note(1, cat, n); kept += 1
    for pr in (d.get("prices") or []) if t["mode"] == "pricing" else []:
        if not isinstance(pr, dict) or not re.search(r"\d", str(pr.get("price"))):
            continue
        if re.sub(r"\s", "", str(pr["price"]).lower())[:12] not in re.sub(r"\s", "", alltext):
            continue                                                # only prices really written on the page
        p = page_of(pr)
        own = any(host(p["url"]) == host(u) for _, u in S.PRICING_PAGES)
        n = {**pr, "source_url": p["url"], "source_title": p["title"], "seen_on": now().strftime("%Y-%m-%d"), "round": 3,
             "who": pr.get("vendor"), "numbers": pr.get("price")}
        n["tag"] = "OBSERVED" if own else tag_for({**n, "first_party": False}, "page")
        save_note(5, "prices", n); kept += 1
    for p in pages:
        add_source(p["url"], p["title"], "web", t["gap"], {"mode": t["mode"]})
    return [f"read {len(pages)} page(s): {kept} notes"]


def h_search(t, st, B, q):
    res, used = web_search(st, t["q"])
    skip = set(rjson(f"{WORK}/skip.json", []) or [])
    keep = []
    for title, url, _ in res:
        h = host(url)
        if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK) and not (h == "tiktok.com" and "/business/" in url):
            continue
        if lnorm(url) in skip:
            continue
        keep.append(url)
    keep = keep[:t.get("take", 2)]
    if keep:
        add_task(q, T(t["id"] + "-read", t["gap"], "read", 1, urls=keep, mode=t["mode"]))
    return [f"search [{used}]: {len(res)} results, {len(keep)} to read"]


# ---------------- YouTube ----------------
def h_yt_search(t, st, B, q):
    if t["mode"] == "brand" and len(examples(t["cat"])) >= S.EXAMPLES_PER_CATEGORY:
        t["skipped"] = True
        return [f"{t['cat']} already has {S.EXAMPLES_PER_CATEGORY} example ads"]
    vids = yt_search(st, t["q"], 8, t.get("duration"), t.get("free_first", False))
    skip = set(rjson(f"{WORK}/skip.json", []) or [])
    have = {x.get("video") for x in q["tasks"]}
    ok = []
    for v in sorted(vids, key=lambda v: -v["views"]):
        if f"yt:{v['id']}" in skip or v["id"] in have or not v["secs"]:
            continue
        if t["mode"] == "brand":
            if v["secs"] > 120 or slug(t["brand"]).replace("-", "") not in slug(v["channel"]).replace("-", ""):
                continue                                  # the brand's OWN channel, a real ad length
        elif v["secs"] > 25 * 60 or v["secs"] < 45:
            continue
        ok.append(v)
    until = {"evidence": ("evidence", 60), "brand": (f"examples-{t.get('cat')}", S.EXAMPLES_PER_CATEGORY)}.get(t["mode"])
    for v in ok[:t.get("take", 2)]:
        add_task(q, T(f"{t['id']}-v{v['id']}", t["gap"], "yt_watch", 1, video=v["id"], url=f"https://www.youtube.com/watch?v={v['id']}",
                      mode=t["mode"], title=v["title"], channel=v["channel"], secs=v["secs"], views=v["views"], until=until,
                      cat=t.get("cat"), brand=t.get("brand")))
    return [f"{len(vids)} videos found, {min(len(ok), t.get('take', 2))} queued to watch"]


def ts_secs(t):
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d+):(\d{2})\s*", str(t or ""))
    return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else 0


def clean_shots(shots):
    return [s for s in shots or [] if isinstance(s, dict) and isinstance(s.get("start_s"), (int, float))
            and isinstance(s.get("end_s"), (int, float)) and s["end_s"] > s["start_s"]]


TOPICS = {"film": "how a store owner or UGC creator films product videos and b-roll ON A PHONE: each shot (angle, distance, light, "
                  "movement, length, what to say), phone settings, lighting, stabilising, props, filming UGC",
          "edit": "editing raw phone clips into product ads: hook first frame, cut timing, captions style, music/sound, voiceover vs "
                  "talking head, end cards, platform safe zones, apps and exact settings",
          "ai": "AI-generated footage/avatars in ads vs real footage: results, trust, when AI helps or hurts sales, platform label rules"}


def h_yt_watch(t, st, B, q):
    url = t["url"]
    if t.get("until") and progress(t["until"][0]) >= t["until"][1]:
        t["skipped"] = True
        return [f"target reached ({t['until'][0]}), not watched"]
    end = 120 if t["mode"] == "brand" else 900
    part = {"file_data": {"file_uri": url}, "video_metadata": {"start_offset": "0s", "end_offset": f"{end}s"}}
    if t["mode"] == "evidence":
        ask = (f"Watch this YouTube video ({url}). It should show or break down real product video ads that SOLD (long-running ads, ads "
               "with spend/ROAS/sales numbers). For EVERY distinct real product ad shown (max 6) give a full breakdown, shot times "
               "measured from the start of that ad. \"evidence\" must be what the video actually says about results (null if nothing). "
               f"Return ONLY JSON: {{\"video_ok\": true, \"speaker\": \"named presenter/channel or null\", \"ads\": [{AD3}]}}\nIf it is "
               "not about real product ads, return {\"video_ok\": false, \"ads\": []}.")
    elif t["mode"] == "brand":
        ask = (f"Watch this YouTube video ({url}), a product ad from the brand's own channel. Break it down shot by shot. evidence = null. "
               f"Return ONLY JSON: {{\"video_ok\": true, \"ads\": [{AD3}]}}\nIf it is not a product ad, return {{\"video_ok\": false, \"ads\": []}}.")
    else:
        ask = (f"Watch this YouTube video ({url}). Topic: {TOPICS[t['mode']]}. Extract specific, actionable lessons with exact settings, "
               "numbers and names. Return ONLY JSON: {\"video_ok\": true, \"speaker\": \"named person/channel or null\", \"findings\": "
               "[{\"finding\": \"...\", \"detail\": \"...\", \"numbers\": null, \"timestamp\": \"m:ss\", \"category\": \"one of: "
               + ", ".join(CATS) + " or all\"}]}\nIf it is off-topic, return {\"video_ok\": false, \"findings\": []}.")
    try:
        text = B.ask(t["gap"], [part, {"text": ask}], SYSTEM, heavy=True, gen_extra={"mediaResolution": "MEDIA_RESOLUTION_LOW"})
    except RateLimited:
        raise
    except RuntimeError as e:
        if re.search(r"HTTP 400|HTTP 403|not found|private|unavailable", str(e), re.I):
            t["attempts"] = 9
            st["unreachable"][url] = "Gemini could not open this video"
        raise
    d = G.parse_json(text)
    if not d.get("video_ok", True):
        add_source(url, t.get("title") or "", "youtube", t["gap"], {"off_topic": True})
        return ["video was off-topic"]
    who = d.get("speaker") or t.get("channel")
    kept = 0
    if t["mode"] in ("evidence", "brand"):
        for a in d.get("ads") or []:
            if not isinstance(a, dict):
                continue
            a["shots"] = clean_shots(a.get("shots"))
            if len(a["shots"]) < 2:
                continue
            a["length_s"] = a.get("length_s") or a["shots"][-1]["end_s"]
            if t["mode"] == "brand":
                a["brand"] = t["brand"]
            text_p = f"{a.get('product')} {a.get('product_description')}"
            cat = classify(text_p, t.get("cat") if t["mode"] == "brand" else a.get("category"))
            ev = a.get("evidence") if t["mode"] == "evidence" and a.get("evidence") and re.search(
                r"\d|month|week|year|long[- ]running|still running|best[- ]selling", str(a["evidence"]), re.I) else None
            n = {"ad": a, "category": cat, "evidence": {"type": "video claim", "detail": ev} if ev else None, "numbers": ev,
                 "who": who if t["mode"] == "evidence" else t.get("channel"),
                 "source_url": url + (f"&t={ts_secs(a.get('start'))}s" if ts_secs(a.get("start")) else ""),
                 "source_title": t.get("title"), "via": "gemini-watched", "round": 3, "mode": t["mode"]}
            n["tag"] = tag_for(n, "video") if ev else "OBSERVED" if t["mode"] == "brand" else "OPINION"
            save_note(1 if t["mode"] == "evidence" else 2, cat, n); kept += 1
    else:
        gap = {"film": 2, "edit": 3, "ai": 4}[t["mode"]]
        for f in d.get("findings") or []:
            if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
                continue
            c = f.get("category") if f.get("category") in CATS else (t.get("cat") or "all")
            n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "who": who, "category": c,
                 "source_title": t.get("title"), "via": "gemini-watched", "round": 3,
                 "source_url": url + (f"&t={ts_secs(f.get('timestamp'))}s" if ts_secs(f.get("timestamp")) else "")}
            n["tag"] = tag_for(n, "video")
            save_note(gap, t["mode"] if gap != 2 else f"film-{c}", n); kept += 1
    add_source(url, t.get("title") or "", "youtube", t["gap"], {"speaker": who, "notes": kept, "mode": t["mode"], "views": t.get("views")})
    return [f"watched {t['video']}: {kept} {'ads' if t['mode'] in ('evidence', 'brand') else 'findings'}"]


HANDLERS = {"tt_index": (h_tt_index, 0), "tt_ad": (h_tt_ad, 1), "meta_lib": (h_meta_lib, 0), "meta_analyse": (h_meta_analyse, 1),
            "read": (h_read, 1), "search": (h_search, 0), "yt_search": (h_yt_search, 0), "yt_watch": (h_yt_watch, 1)}


# ---------------- scheduler ----------------
def deps_ok(t, q):
    if not t.get("after"):
        return True
    st_of = {x["id"]: x["status"] for x in q["tasks"]}
    return all(st_of.get(a) in ("done", "failed", "skipped", None) for a in t["after"])


def next_task(q, st, allowed, paused=()):
    t_now = now().isoformat()
    ready = [t for t in q["tasks"] if t["status"] == "todo" and t["id"] not in paused and not (t.get("not_before") and t["not_before"] > t_now)
             and deps_ok(t, q) and (HANDLERS[t["kind"]][1] == 0 or allowed >= 1)]
    if not ready:
        return None
    p = min(t["priority"] for t in ready)
    ready = [t for t in ready if t["priority"] == p]
    if p == 0:
        return ready[0]
    share = lambda g: st["gap_calls"].get(str(g), 0) / WEIGHTS[g]          # the gap furthest behind its share goes next
    g = min({t["gap"] for t in ready}, key=lambda g: (share(g), g))
    return next(t for t in ready if t["gap"] == g)


def research_chunk(q, st):
    allowed = calls_allowed(st)
    B = Budget(st, allowed)
    did, paused = [], set()
    while time.time() - T0 < CHUNK_SECONDS:
        t = next_task(q, st, B.left, paused)
        if not t:
            break
        fn, _ = HANDLERS[t["kind"]]
        t["status"] = "running"; t["attempts"] += 1; t["started"] = now().isoformat(timespec="minutes")
        save(q, st)
        try:
            res = fn(t, st, B, q)
            if t.pop("again", False):
                t["status"] = "todo"; t["attempts"] -= 1; paused.add(t["id"])
            else:
                t["status"] = "skipped" if t.pop("skipped", False) else "done"
                t["done_at"] = now().isoformat(timespec="minutes")
            t["result"] = "; ".join(res)[:300]
            did.append(f"{t['id']}: {t['result']}")
        except RateLimited as e:
            t["status"] = "todo"; t["attempts"] -= 1
            if isinstance(e, GeminiBusy):
                st["backoff_until"] = (now() + datetime.timedelta(minutes=20)).isoformat()
                did.append(f"{t['id']}: Gemini unavailable, retry next chunk")
            elif "chunk call budget" not in str(e):
                if not st.get("backoff_until") or st["backoff_until"] < now().isoformat():
                    st["rl_strikes"] = st.get("rl_strikes", 0) + 1
                    wait = now() + datetime.timedelta(minutes=40 * st["rl_strikes"])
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
    if B.used and not any("429" in d for d in did):
        st["rl_strikes"] = 0
    return did, B.used, allowed




# ---------------- write-up (hours 36-48): 9 Gemini jobs, each retried; code-built files always exist ----------------
RULES = ("Write plain, direct English for a non-technical store owner, precise enough for an AI to follow. Use ONLY the data given. "
         "Put the source link after every sourced rule as [PROVEN](url) / [EXPERT](url) / [OPINION](url) / [OBSERVED](url) using the tag "
         "given. PROVEN = a real test/study/platform data with a number from the people who ran it; EXPERT = a named source (all YouTube "
         "advice is EXPERT at most); OBSERVED = what this study saw itself; OPINION = the rest. Never invent numbers, names, brands or "
         "links. Where there is no sourced data write 'No sourced data found' with no link. Never make a discount the hook. Return "
         "Markdown only, no preamble.")


def brief(notes, keys=("finding", "detail", "numbers", "tag", "who", "source_url", "sub", "category"), limit=60000):
    order = {"PROVEN": 0, "OBSERVED": 1, "EXPERT": 2, "OPINION": 3}
    notes = sorted(notes, key=lambda n: (order.get(n.get("tag"), 4), str(n.get("sub", ""))))
    out, size = [], 0
    for n in notes:
        s = json.dumps({k: n.get(k) for k in keys if n.get(k) not in (None, "", [])}, ensure_ascii=False)
        if size + len(s) > limit:
            break
        out.append(s); size += len(s)
    return "\n".join(out)


def ad_brief(n, shots=True):
    a = n["ad"]
    d = {"brand": a.get("brand"), "product": a.get("product"), "category": n.get("category"), "evidence": n.get("evidence"),
         "tag": n.get("tag"), "link": n["source_url"], "length_s": a.get("length_s"), "hook_type": a.get("hook_type"),
         "first_line": a.get("first_line"), "structure": a.get("structure_steps"), "offer_at_s": a.get("offer_at_s"),
         "offer_text": a.get("offer_text"), "cta": a.get("cta_wording"), "talent": a.get("talent"), "voiceover": str(a.get("voiceover") or "")[:300],
         "captions": a.get("captions"), "phone": a.get("filmed_on_phone_likely"), "why": a.get("why_it_sold")}
    if shots:
        d["shots"] = [f"{s['start_s']}-{s['end_s']}s {s.get('shot')} ({s.get('camera') or ''})" for s in a.get("shots", [])[:14]]
    return d


def clean_md(t):
    return re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", (t or "").strip()) + "\n"


def asm_formulas(i, B):
    ev = [ad_brief(n, False) for n in ads(1, True)]
    text = B.ask(1, f"{RULES}\nFrom these real ads WITH evidence they sold, write 6-10 named ad formulas. For each: '## <Formula name>' "
                    "then **When to use it** (product types, price points, cold vs warm audience), **Structure** (the beats with seconds, e.g. "
                    "Hook 0-3 s > Problem 3-6 s > Demo...), **Where the price/offer goes**, **Template** (a fill-in-the-blanks script: first "
                    "line, voiceover lines, on-screen text, shot list, CTA wording), **Evidence** (which ads below follow it: brand + link + "
                    "tag, and how many). A formula needs at least 2 ads. Hooks must work without a discount. End with '## Patterns across all "
                    f"winners' (5-8 bullet rules with counts, e.g. '27 of 41 ads show the product in the first 2 s').\n\nADS:\n"
                    + json.dumps(ev, ensure_ascii=False)[:90000], SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/formulas.md", "w", encoding="utf-8").write(clean_md(text))
    return "winning formulas"


def asm_kits(i, B):
    cats = S.CATEGORIES[i:i + 3]
    data = []
    for cid, label, *_ in cats:
        data.append({"category": cid, "label": label,
                     "filming_tips": [{k: n.get(k) for k in ("finding", "detail", "numbers", "tag", "source_url")} for n in all_notes(2)
                                      if n.get("finding") and n.get("category") in (cid, "all")][:40],
                     "brand_example_ads": [ad_brief(n) for n in examples(cid)][:4],
                     "winning_ads_in_category": [ad_brief(n) for n in ads(1, True) if n.get("category") == cid][:6]})
    text = B.ask(2, f"{RULES}\nWrite a phone filming kit for EACH category below: '## <label>' then '### The shots to film yourself' "
                    "(8-12 numbered shots; each: what it shows, angle, distance, light, movement, length in seconds, what to say if anything; "
                    "base them on the example and winning ads' real shots and the filming tips), '### Phone setup' (settings, light, "
                    "stabilising, props), '### How UGC creators film it', '### Example ads' (the brand_example_ads and winning ads: brand, "
                    "link, one line on what to copy). Keep every link exactly as given.\n\n" + json.dumps(data, ensure_ascii=False)[:90000],
                 SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/kits-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return f"filming kits {', '.join(c[0] for c in cats)}"


def asm_edit(i, B):
    rows, _ = ad_stats()
    text = B.ask(3, f"{RULES}\nWrite a recipe for turning raw phone clips into a product ad, in the order an editor works: '## 1. Pick the "
                    "hook first frame', '## 2. Cut timing', '## 3. Captions', '## 4. Music and sound', '## 5. Voiceover vs talking head', "
                    "'## 6. End card', '## 7. Safe zones (TikTok, Reels)', '## 8. Export settings'. One rule per line with its number. Use the "
                    "MEASURED table (cite it as [MEASURED](#measured-on-real-ads)) and the sourced findings.\n\nMEASURED:\n"
                    + (stats_md(rows) if rows else "none") + "\n\nFINDINGS:\n" + brief(all_notes(3)), SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/edit.md", "w", encoding="utf-8").write(clean_md(text))
    return "edit recipe"


def asm_ai(i, B):
    text = B.ask(4, f"{RULES}\nWrite 'AI footage vs real footage' for a store owner: '## The short answer' (3 lines), '## When AI footage "
                    "helps sales', '## When it hurts', '## TikTok's AI-label rules', '## Meta's AI-label rules', '## What the trust and "
                    "performance data says', '## Safe way to mix AI and real footage'. Platform rules only from the findings.\n\nFINDINGS:\n"
                    + brief(all_notes(4)), SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/ai.md", "w", encoding="utf-8").write(clean_md(text))
    return "ai vs real"


def asm_pricing(i, B):
    prices = [{k: n.get(k) for k in ("vendor", "plan", "price", "per", "videos_or_credits_included", "what_you_get", "price_per_video",
                                     "tag", "source_url", "seen_on")} for n in all_notes(5) if n.get("price")]
    text = B.ask(5, f"{RULES}\nWrite pricing benchmarks for video ads: '## The short answer' (typical price per video for UGC creators, "
                    "agencies and AI tools, only from the data), '## AI ad tools' (Creatify, Arcads, HeyGen, Higgsfield and the others in "
                    "the data: plans, what a plan gets you, price per video where stated or plain arithmetic of stated numbers, marked "
                    "'(calculated)'), '## UGC creators', '## UGC marketplaces and agencies' (how they package it), '## What this means for "
                    "Growth Architect's pricing' (3-5 bullet observations, no invented numbers).\n\nPRICES:\n"
                    + json.dumps(prices, ensure_ascii=False)[:50000] + "\n\nFINDINGS:\n" + brief([n for n in all_notes(5) if n.get("finding")]),
                 SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/pricing.md", "w", encoding="utf-8").write(clean_md(text))
    return "pricing"


def asm_report(i, B):
    summ = summary()
    parts_txt = "\n\n".join(filter(None, (part("formulas.md"), (part("edit.md") or "")[:6000], (part("ai.md") or "")[:5000],
                                          (part("pricing.md") or "")[:5000])))
    text = B.ask(1, f"{RULES}\nWrite REPORT.md for Omar, readable in 10 minutes: '# Growth Architect study, round 3: report', a 3-line "
                    "summary, '## Top 10 rules for ads that sell' (numbered, each with its tag link), '## What we found' (one short section "
                    "per gap), '## What is still missing and why' (honest: blocked sites, targets not reached, no sourced data), "
                    "'## How much to trust this' (tag counts and what they mean). Use the SUMMARY numbers exactly.\n\n"
                    f"SUMMARY: {json.dumps(summ, ensure_ascii=False)[:15000]}\n\nWRITTEN PARTS:\n{parts_txt[:50000]}\n\nTOP FINDINGS:\n"
                    + brief([n for n in all_notes() if n.get("finding")], limit=25000), SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/report.md", "w", encoding="utf-8").write(clean_md(text))
    return "report"


ASM_JOBS = [("formulas", 0), ("kits", 0), ("kits", 3), ("kits", 6), ("edit", 0), ("ai", 0), ("pricing", 0), ("report", 0)]
ASM_FN = {"formulas": asm_formulas, "kits": asm_kits, "edit": asm_edit, "ai": asm_ai, "pricing": asm_pricing, "report": asm_report}
ASM_TRIES = 4


def assembly_chunk(st):
    a = st["assembly"]
    did = []
    if not a.get("fallback"):
        build_final(st); a["fallback"] = True; did.append("first full set of files written from saved notes")
    B = Budget(st, calls_allowed(st), writeup=True)
    _, _, end = window(st)
    for kind, key in ASM_JOBS:
        jid = f"{kind}:{key}"
        if a.get(jid) == "done" or a.get(jid + ":tries", 0) >= ASM_TRIES:
            continue
        if kind == "report" and any(a.get(f"{k}:{v}") != "done" and a.get(f"{k}:{v}:tries", 0) < ASM_TRIES
                                    for k, v in ASM_JOBS if k != "report") and now() < end - datetime.timedelta(hours=2):
            continue                       # the report goes last (but is written in the final 2 hours no matter what)
        if B.left <= 0 or time.time() - T0 > CHUNK_SECONDS or now() >= end - datetime.timedelta(minutes=4):
            break
        a[jid + ":tries"] = a.get(jid + ":tries", 0) + 1
        try:
            did.append(ASM_FN[kind](key, B)); a[jid] = "done"
        except RateLimited as e:
            a[jid + ":tries"] -= 1
            st["errors"].append(f"{now():%m-%d %H:%M} write-up waiting: {str(e)[:100]}"); did.append("rate limit, retry next chunk")
            if "chunk call budget" not in str(e) and not st.get("backoff_until", "") > now().isoformat():
                st["backoff_until"] = (now() + datetime.timedelta(minutes=20)).isoformat()
            break
        except Exception as e:
            st["errors"].append(f"{now():%m-%d %H:%M} write-up {jid} try {a[jid + ':tries']}: {str(e)[:150]}"); did.append(f"{jid} failed")
        wjson(STATE, st)
    build_final(st)
    left = [j for j in (f"{k}:{v}" for k, v in ASM_JOBS) if a.get(j) != "done"]
    did.append(f"outputs rebuilt, {len(ASM_JOBS) - len(left)}/{len(ASM_JOBS)} write-ups done")
    return did, B.used


# ---------------- building the outputs (always works; Gemini parts where written) ----------------
def part(name):
    p = f"{PARTS}/{name}"
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def head(title):
    return (f"# {title}\n\n<!-- Growth Architect research study, round 3. Built {now():%Y-%m-%d %H:%M} Toronto from saved notes. "
            "Tags: PROVEN = a real test/study/platform data with a number from the people who ran it; EXPERT = a named source (YouTube "
            "advice is EXPERT at most); OBSERVED/MEASURED = what this study saw or measured itself; OPINION = everything else. -->\n")


def raw_findings(notes, empty="No sourced data found."):
    if not notes:
        return empty
    order = {"PROVEN": 0, "OBSERVED": 1, "EXPERT": 2, "OPINION": 3}
    notes = sorted(notes, key=lambda n: order.get(n.get("tag"), 4))
    return "\n".join(f"- {n['finding']}" + (f" ({n['numbers']})" if n.get("numbers") else "") + f" [{n['tag']}]({n['source_url']})"
                     for n in notes[:80])


def ad_md(i, n):
    a = n["ad"]
    ev = n.get("evidence") or {}
    evs = "; ".join(f"{k}: {v}" for k, v in ev.items() if v not in (None, "", {}) and k != "type")
    hk = a.get("hook_0_3s") if isinstance(a.get("hook_0_3s"), dict) else {}
    lines = [f"### {i}. {a.get('brand') or 'Unnamed brand'}: {a.get('product') or ''}",
             f"- Link: [{(n.get('source_title') or 'source')[:80]}]({n['source_url']})" + (" (round 2)" if n.get("round") == 2 else ""),
             f"- Evidence it sold: {ev.get('type') or 'none'}" + (f" ({evs})" if evs else "") + f" [{n.get('tag')}]({n['source_url']})",
             f"- Length: {a.get('length_s') or '?'} s | Platform: {a.get('platform') or '?'} | Talent: {a.get('talent') or '?'}",
             f"- Hook: {a.get('hook_type') or '?'}; first line: \"{a.get('first_line') or hk.get('audio') or hk.get('visual') or '?'}\""
             + (" **(relies on a discount: don't reuse as a hook)**" if PROMO.search(str(a.get("first_line") or "")) else ""),
             f"- Structure: {' > '.join(str(x) for x in a.get('structure_steps') or []) or '?'}",
             f"- Price/offer: {('at ' + str(a.get('offer_at_s')) + ' s: ') if a.get('offer_at_s') not in (None, 'null') else ''}"
             f"{a.get('offer_text') or a.get('offer_position') or 'not shown'}",
             f"- Voice: {str(a.get('voiceover') or '?')[:400]}", f"- Captions: {a.get('captions') or '?'} | CTA: {a.get('cta_wording') or '?'}"]
    if a.get("copy"):
        lines.append(f"- Ad copy (first 300 characters): {a['copy'][:300]!r}")
    if a.get("shots"):
        rows = ["| # | time | length | shot | camera | transition | text on screen |", "|---|---|---|---|---|---|---|"]
        for j, s in enumerate(a["shots"], 1):
            rows.append(f"| {j} | {s['start_s']}-{s['end_s']} s | {round(s['end_s'] - s['start_s'], 1)} s | {str(s.get('shot') or '').replace('|', '/')} | "
                        f"{s.get('camera') or ''} | {s.get('transition_in') or ''} | {str(s.get('text_on_screen') or '').replace('|', '/')} |")
        lines.append("\n" + "\n".join(rows) + "\n")
    elif a.get("no_video"):
        lines.append("- Shot list: not available (no video could be watched for this ad)")
    ec = a.get("end_card") or {}
    lines.append(f"- End card: {ec.get('content') or 'none'}" + (f" ({ec.get('length_s')} s)" if ec.get("length_s") else ""))
    lines.append(f"- Why it sold: {a.get('why_it_sold') or '?'}\n")
    return "\n".join(lines)


def build_formulas():
    E = ads(1, True)
    by = {}
    for n in E:
        by.setdefault(n.get("category") or "other", []).append(n)
    evc = {}
    for n in E:
        k = (n.get("evidence") or {}).get("type") or "?"
        evc[k] = evc.get(k, 0) + 1
    out = [head("Winning ad formulas"),
           f"Based on {len(E)} real ads with evidence they sold ({', '.join(f'{k}: {v}' for k, v in evc.items()) or 'none'}). An ad is "
           "filed under a category only when its product actually belongs there; the rest are under 'other'.\n",
           part("formulas.md") or "## Formulas\nThe written formulas didn't finish. The evidence ads are below.\n",
           "\n# The evidence: every ad, by category\n"]
    i = 0
    for cid in list(CATS) + ["other"]:
        ns = by.get(cid, [])
        out.append(f"## {CATS[cid][1] if cid in CATS else 'Other / mixed'} ({len(ns)})\n" + ("" if ns else "No sourced data found.\n"))
        for n in ns:
            i += 1
            out.append(ad_md(i, n))
    if len(E) < 40:
        out.append(f"\n**Only {len(E)} of the 40 target ads with sales evidence were found** (see REPORT.md for why).")
    return "\n".join(out) + "\n"


def build_kits():
    out = [head("Phone filming kits"), "For each category: the shots to film yourself, phone setup, how UGC creators film it, and real "
           "brand ads to learn from (taken from the brands' own YouTube channels; the product was checked to match the category).\n"]
    written = "\n\n".join(filter(None, (part(f"kits-{i}.md") for i in (0, 3, 6))))
    secs = {m.group(1).strip().lower(): m.group(2).strip() for m in re.finditer(r"(?ms)^##\s+(.+?)\n(.*?)(?=^##\s|\Z)", written)}
    for cid, label, *_ in S.CATEGORIES:
        body = secs.get(label.lower()) or next((v for k, v in secs.items() if label.split(" ")[0].lower() in k), None)
        ex = examples(cid)
        out.append(f"## {label}\n")
        out.append(body or ("The written kit didn't finish. Filming tips found for this category:\n" +
                            raw_findings([n for n in all_notes(2) if n.get("finding") and n.get("category") in (cid, "all")])))
        out.append("### Real brand ads (watched by this study) [OBSERVED]\n" + ("\n".join(
            f"- [{n['ad'].get('brand')}: {n['ad'].get('product') or 'ad'}]({n['source_url']}): {n['ad'].get('length_s')} s, "
            f"{len(n['ad'].get('shots') or [])} shots, hook \"{n['ad'].get('first_line') or '?'}\", "
            f"{'looks filmed on a phone' if n['ad'].get('filmed_on_phone_likely') else 'studio-style'}" for n in ex[:4])
            if ex else "No sourced data found."))
    return "\n\n".join(out) + "\n"


def ad_stats():
    A = [n["ad"] for n in ads(1) + ads(2) if len(n["ad"].get("shots") or []) >= 2]
    if not A:
        return None, []
    lens = [a["length_s"] for a in A if isinstance(a.get("length_s"), (int, float)) and a["length_s"] > 0]
    shot_lens, first, cuts3, words, trans, endcard, endlen, capt, offer = [], [], [], [], {}, 0, [], 0, []
    for a in A:
        sh = a["shots"]
        d = [s["end_s"] - s["start_s"] for s in sh]
        shot_lens += d
        first.append(d[0])
        cuts3.append(sum(1 for s in sh[1:] if s["start_s"] < 3))
        for s in sh:
            tx = s.get("text_on_screen")
            if tx and str(tx).lower() not in ("null", "none"):
                words.append(len(str(tx).split()))
            v = str(s.get("transition_in") or "").lower().split("/")[0].strip()[:20]
            if v and v not in ("null", "none"):
                trans[v] = trans.get(v, 0) + 1
        ec = a.get("end_card") or {}
        if ec.get("present") or (ec.get("content") and ec.get("present") is not False):
            endcard += 1
            if isinstance(ec.get("length_s"), (int, float)) and ec["length_s"] > 0:
                endlen.append(ec["length_s"])
        if a.get("captions") and not re.search(r"\bno\b|none|null", str(a["captions"]), re.I):
            capt += 1
        try:
            if a.get("offer_at_s") not in (None, "null") and float(a["offer_at_s"]) >= 0 and a.get("length_s"):
                offer.append(float(a["offer_at_s"]) / float(a["length_s"]))
        except (TypeError, ValueError):
            pass
    med = lambda x: round(statistics.median(x), 1) if x else None
    qq = lambda x, p: round(sorted(x)[int(p * (len(x) - 1))], 1) if x else None
    top = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda x: -x[1])[:6]) or "n/a"
    rows = [("Ads measured (round 2 + round 3)", len(A)), ("Ad length, median (middle half)", f"{med(lens)} s ({qq(lens, .25)}-{qq(lens, .75)} s)"),
            ("Shot length, median (middle half)", f"{med(shot_lens)} s ({qq(shot_lens, .25)}-{qq(shot_lens, .75)} s)"),
            ("First shot length, median", f"{med(first)} s"), ("Cuts inside the first 3 s, median", med(cuts3)),
            ("Words per on-screen text, median (90th pct)", f"{med(words)} ({qq(words, .9)})"), ("Transitions (shots)", top(trans)),
            ("Burned-in captions", f"{capt} of {len(A)} ads"), ("End card", f"{endcard} of {len(A)} ads, median {med(endlen)} s"),
            ("Offer/price first appears, median", f"{round(med(offer) * 100) if offer else '?'}% of the way through ({len(offer)} ads show one)")]
    return rows, A


def stats_md(rows):
    return ("<a id=\"measured-on-real-ads\"></a>\n| measure | value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in rows) +
            "\n\nMEASURED by this study (rounds 2 and 3): Gemini watched each ad and timed every shot (about +/- 0.5 s). Our own sample "
            "of real ads, not an industry benchmark.")


def build_edit():
    rows, _ = ad_stats()
    return (head("Phone edit recipe") + "\n" + (part("edit.md") or ("## Sourced findings (the written recipe didn't finish)\n" + raw_findings(all_notes(3))))
            + "\n\n## Measured on real ads\n" + (stats_md(rows) if rows else "No ads were measured.") + "\n")


def build_ai():
    return head("AI footage vs real footage") + "\n" + (part("ai.md") or ("## Findings (the write-up didn't finish)\n" + raw_findings(all_notes(4)))) + "\n"


def build_pricing():
    prices = [n for n in all_notes(5) if n.get("price")]
    table = ["| vendor | plan | price | per | included | price per video | seen |", "|---|---|---|---|---|---|---|"]
    for n in sorted(prices, key=lambda n: str(n.get("vendor"))):
        table.append(f"| [{n.get('vendor') or host(n['source_url'])}]({n['source_url']}) | {n.get('plan') or ''} | {n['price']} | {n.get('per') or ''} | "
                     f"{str(n.get('videos_or_credits_included') or '')[:60]} | {n.get('price_per_video') or ''} | {n.get('seen_on')} [{n.get('tag')}] |")
    return (head("Pricing benchmarks: what video ads cost") + "\n" + (part("pricing.md") or "## Summary\nThe written summary didn't finish; the "
            "raw prices are below.") + "\n\n## Every price we saw\nCopied from the vendors' own public pricing pages on the date shown "
            "(OBSERVED). Prices change: check before quoting.\n\n" + ("\n".join(table) if prices else "No sourced data found.") +
            "\n\n## Other pricing findings\n" + raw_findings([n for n in all_notes(5) if n.get("finding")]) + "\n")


def summary():
    st = rjson(STATE, {}) or {}
    q = rjson(QUEUE, {"tasks": []})
    tag = lambda ns: {t: sum(n.get("tag") == t for n in ns) for t in TAGS}
    E = ads(1, True)
    return {"evidence_ads": len(E), "evidence_ads_by_category": {c: evidence_count(c) for c in list(CATS) + ["other"]},
            "evidence_types": {k: sum(((n.get("evidence") or {}).get("type") == k) for n in E) for k in
                               {(n.get("evidence") or {}).get("type") for n in E}},
            "example_ads_by_category": {c: len(examples(c)) for c in CATS}, "filming_findings": len([n for n in all_notes(2) if n.get("finding")]),
            "edit_findings": len(all_notes(3)), "ai_findings": len(all_notes(4)), "prices": len([n for n in all_notes(5) if n.get("price")]),
            "tags": tag([n for n in all_notes() if n.get("tag")]), "tiktok_creative_center": st.get("tt"),
            "meta_ad_library": "used" if os.environ.get("META_AD_LIBRARY_TOKEN") else "no token (facebook.com blocks crawlers; the API needs a token)",
            "blocked_sites": st.get("blocked", {}), "gemini_calls": st.get("calls", {}), "tavily_searches": st.get("tavily", {}),
            "tasks": {s: sum(t["status"] == s for t in q["tasks"]) for s in ("done", "todo", "failed", "skipped")},
            "imported_from_round2": st.get("imported"), "links_removed_by_check": st.get("links_removed")}


def build_report():
    s = summary()
    rep = part("report.md") or ("# Growth Architect study, round 3: report (automatic version, the written report didn't finish)\n\n"
                                + "\n".join(f"- {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in s.items() if k != "blocked_sites"))
    extra = ["\n## Numbers (from the study's own files)", f"- Ads with sales evidence: {s['evidence_ads']} by category {s['evidence_ads_by_category']}",
             f"- Evidence types: {s['evidence_types']}", f"- Brand example ads per category: {s['example_ads_by_category']}",
             f"- Findings: filming {s['filming_findings']}, editing {s['edit_findings']}, AI vs real {s['ai_findings']}; prices seen {s['prices']}",
             f"- Tags: {s['tags']}", f"- TikTok Creative Center: {s['tiktok_creative_center']} | Meta Ad Library: {s['meta_ad_library']}",
             f"- Gemini calls: {s['gemini_calls']} | Tavily searches: {s['tavily_searches']}",
             f"- Links removed by the final link check: {s['links_removed_by_check'] or 0}"]
    if s["blocked_sites"]:
        extra.append("\n## Sites that refused this server (logged once, never retried)\n" + "\n".join(f"- {h}: {w}" for h, w in s["blocked_sites"].items()))
    return rep.rstrip() + "\n" + "\n".join(extra) + "\n"


def build_references():
    rows = {}
    try:
        for line in open(SOURCES, encoding="utf-8"):
            try:
                s = json.loads(line)
            except Exception:
                continue
            if not s.get("off_topic"):
                rows.setdefault(lnorm(s["url"]), s)
    except FileNotFoundError:
        pass
    out = [head("References"), "Every link below was opened by the study (page fetched or rendered, video watched by Gemini, Ad Library "
           "record returned by Meta's API) or, for round-2 items, by round 2.\n"]
    for gap in range(1, 6):
        g = [s for s in rows.values() if s.get("gap") == gap]
        g += [{"url": n["source_url"], "title": n.get("source_title")} for n in all_notes(gap) if n.get("round") == 2]
        uniq = {}
        for s in g:
            uniq.setdefault(lnorm(s["url"]), s)
        if uniq:
            out.append(f"## {GAP_NAMES[gap]} ({len(uniq)})\n" + "\n".join(f"- [{(s.get('title') or host(s['url']))[:100]}]({s['url']})" for s in uniq.values()))
    return "\n\n".join(out) + "\n"


MDLINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
BARE = re.compile(r"(?<![(\[])\bhttps?://[^\s)>\]|`'\"]+")


def link_check(text):
    """Remove every link that never appeared in a fetched page, API result or search result, and every placeholder link."""
    s, removed = seen(), [0]

    def ok(u):
        return not PLACEHOLDER.search(u) and lnorm(u) in s

    def md(m):
        if ok(m.group(2)):
            return m.group(0)
        removed[0] += 1
        return m.group(1)

    def bare(m):
        if ok(m.group(0)):
            return m.group(0)
        removed[0] += 1
        return ""
    return BARE.sub(bare, MDLINK.sub(md, text)), removed[0]


def build_final(st):
    os.makedirs(R, exist_ok=True)
    files = {"winning-formulas.md": build_formulas(), "filming-kits.md": build_kits(), "phone-edit-recipe.md": build_edit(),
             "ai-vs-real.md": build_ai(), "pricing.md": build_pricing(), "references.md": build_references()}
    total = 0
    for name in list(files):
        files[name], n = link_check(files[name])
        total += n
    st["links_removed"] = total
    wjson(STATE, st)
    files["REPORT.md"], n = link_check(build_report())
    st["links_removed"] = total + n
    for name, text in files.items():
        tmp = f"{R}/{name}.tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        os.replace(tmp, f"{R}/{name}")
    with zipfile.ZipFile(ZIP + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for name in OUTPUTS:
            z.write(f"{R}/{name}", f"round3/{name}")
    os.replace(ZIP + ".tmp", ZIP)
    return total


# ---------------- status ----------------
def write_status(q, st, force=False, quiet=False):
    last = st.get("last_status")
    if not force and last and now() - datetime.datetime.fromisoformat(last) < datetime.timedelta(hours=6):
        return False
    start, rend, end = window(st)
    tasks = q["tasks"]
    phase = "research" if now() < rend else ("write-up" if now() < end else "finished")
    lines = [f"# Growth study round 3: status ({fmt(now())} Toronto)", "",
             f"- Phase: **{phase}** | started {fmt(start)} | research stops {fmt(rend)} | final files by {fmt(end)}",
             f"- Gemini calls ({KEYID} key, cap {DAILY_CAP}/quota day): " + (", ".join(f"{k.split()[-1]}: {v}" for k, v in sorted(st["calls"].items())) or "0")
             + f" | per gap: {st.get('gap_calls', {})}" + (" | research is on free fetching only today (the write-up's quota day)" if writeup_day(st) else ""),
             f"- Tavily searches (cap {S.TAVILY_PER_DAY}/day): " + (", ".join(f"{d}: {n}" for d, n in sorted(st["tavily"].items())) or "0"),
             f"- TikTok Creative Center: {st.get('tt')} | Meta Ad Library: {'API token set' if os.environ.get('META_AD_LIBRARY_TOKEN') else 'no token'}",
             f"- Backing off until {st['backoff_until'][:16]}" if st.get("backoff_until", "") > now().isoformat() else "- Rate limits: none active",
             "", "## Per gap", "| gap | done | left | skipped | failed | progress |", "|---|---|---|---|---|---|"]
    prog = {1: f"{evidence_count()}/40 ads with sales evidence (" + ", ".join(f"{c} {evidence_count(c)}" for c in list(CATS) + ['other']) + ")",
            2: f"{len([n for n in all_notes(2) if n.get('finding')])} filming tips; examples " + ", ".join(f"{c} {len(examples(c))}/3" for c in CATS),
            3: f"{len(all_notes(3))} findings + stats from {len(ad_stats()[1])} ads", 4: f"{len(all_notes(4))} findings",
            5: f"{len([n for n in all_notes(5) if n.get('price')])} prices, {len([n for n in all_notes(5) if n.get('finding')])} findings"}
    for g in range(1, 6):
        ts = [t for t in tasks if t["gap"] == g]
        c = lambda s: sum(t["status"] == s for t in ts)
        lines.append(f"| {g}. {GAP_NAMES[g]} | {c('done')} | {c('todo') + c('running')} | {c('skipped')} | {c('failed')} | {prog[g]} |")
    if phase != "research":
        a = st.get("assembly", {})
        lines += ["", "## Write-up", ", ".join(f"{k}:{v} {'done' if a.get(f'{k}:{v}') == 'done' else 'tries ' + str(a.get(f'{k}:{v}:tries', 0))}"
                                               for k, v in ASM_JOBS)]
    done_t = sorted(t["done_at"] for t in tasks if t.get("done_at"))
    left = [t for t in tasks if t["status"] == "todo"]
    rate = len([d for d in done_t if d >= (now() - datetime.timedelta(hours=6)).isoformat()[:16]]) / 6
    eta = (now() + datetime.timedelta(hours=len(left) / rate)) if rate else None
    lines += ["", f"- ETA for the {len(left)} tasks left at the last 6 h pace: " + (fmt(eta) if eta else "unknown yet") +
              (" (after the research stop: the lowest-priority tasks will be dropped)" if eta and eta > rend else ""),
              "", f"## Blocked sites ({len(st['blocked'])})"] + ([f"- {h}: {w}" for h, w in list(st["blocked"].items())[-20:]] or ["- none"])
    lines += ["", "## Recent errors"] + ([f"- {e}" for e in st["errors"][-10:]] or ["- none"])
    lines += ["", "## Recent searches"] + ([f"- {s}" for s in st.get("searches", [])[-8:]] or ["- none"])
    open(STATUS, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    if not quiet:
        st["last_status"] = now().isoformat()
        logline(f"STATUS {phase}: {sum(t['status'] == 'done' for t in tasks)}/{len(tasks)} tasks, {evidence_count()} evidence ads, "
                f"{used_today(st)} Gemini calls today")
    return True


# ---------------- entry points ----------------
def chunk():
    q, st = load()
    _, rend, end = window(st)
    if now() >= end:
        return finish()
    st["chunks"] += 1
    backup(q, st)
    if now() >= rend:
        did, used = assembly_chunk(st)
    else:
        did, used, _ = research_chunk(q, st)
        if not did:
            did = [f"nothing ready ({used_today(st)}/{DAILY_CAP} Gemini calls today"
                   + (", write-up day: free fetching only" if writeup_day(st) else "")
                   + (f", backing off until {st['backoff_until'][11:16]}" if st.get("backoff_until", "") > now().isoformat() else "") + ")"]
    save(q, st)
    if write_status(q, st) and now() < rend:
        build_final(st)                                # every 6 h: a usable set of files even if the server dies later
    save(q, st)
    msg = f"chunk {st['chunks']}: {used} call(s), {used_today(st)}/{DAILY_CAP} today | " + " | ".join(did)
    say(msg); logline(msg[:500])


def finish():
    q, st = load()
    n = build_final(st)
    st["finished"] = now().isoformat()
    save(q, st)
    write_status(q, st, force=True)
    save(q, st)
    open(f"{R}/FINISHED", "w").write(now().isoformat() + "\n")
    logline(f"FINISHED: outputs in {R}, zip {ZIP}, {n} unverifiable links removed")
    say(f"finished: {ZIP}")


def status():
    if not os.path.exists(STATE) or not os.path.exists(QUEUE):
        print("Round 3 has not been started yet (no ~/growth-research/round3/state.json).")
        return
    q, st = load()
    write_status(q, st, force=True, quiet=True)
    print(open(STATUS, encoding="utf-8").read())


def stoptime():
    st = rjson(STATE) or {}
    if st.get("started"):
        s, r, e = window(st)
        print(f"started {fmt(s)} | research stops {fmt(r)} | finished by {fmt(e)}")


if __name__ == "__main__":
    {"init": init, "chunk": chunk, "finish": finish, "status": status, "stoptime": stoptime}[sys.argv[1] if len(sys.argv) > 1 else "chunk"]()
