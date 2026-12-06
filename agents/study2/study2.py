"""Growth Architect RESEARCH STUDY, ROUND 2 (24 hours, free Gemini only, zero Claude).

Fills only Round 1's gaps: (1) website look by store category, (2) conversion checklist, (3) Higgsfield guide + prompt
library, (4) 30+ shot-by-shot ad breakdowns, (5) edit details. Cron runs `study2.py chunk` every 20 minutes; each chunk
does tasks from ~/growth-research/round2/queue.json with at most 3 Gemini calls, saves after every task and exits.

  study2.py init      write the queue + start time (keeps an existing one: a restart never loses progress)
  study2.py chunk     research chunk (hours 0-20) or assembly chunk (hours 20-24); after hour 24 it finishes
  study2.py finish    build every output from saved notes, run the link check, zip, mark FINISHED
  study2.py status    rewrite + print status.md (read-only otherwise)
  study2.py stoptime  print the stop time (used by start_study2.sh)

Rules built in: public pages only, robots.txt (with * and $ wildcards) checked before every fetch, 1 request per 5 s per
site, a site that blocks us is logged once and never retried, Tavily capped at 15 searches a day, finding tags are set by
code from what the source says (not by Gemini), and every link in the outputs must have appeared in a page we fetched or a
search result we got.
"""
import datetime, html, html.parser, json, os, re, shutil, statistics, subprocess, sys, time, urllib.error, urllib.parse
import urllib.request, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gemini"))
sys.path.insert(0, HERE)
import gemini as G     # noqa: E402
import sources as S    # noqa: E402

TZ = ZoneInfo("America/Toronto")
R1 = os.path.expanduser(os.environ.get("STUDY1_DIR", "~/growth-research"))
R = os.path.expanduser(os.environ.get("STUDY2_DIR", "~/growth-research/round2"))
QUEUE, STATE, STATUS, SOURCES = f"{R}/queue.json", f"{R}/state.json", f"{R}/status.md", f"{R}/sources.jsonl"
NOTES, WORK = f"{R}/notes", f"{R}/work"
PARTS, SCREENS, PENDING, BACKUP = f"{WORK}/parts", f"{WORK}/screens", f"{WORK}/pending-stores", f"{WORK}/backup"
SEEN = f"{WORK}/seen_urls.txt"
LOG = os.path.expanduser("~/logs/study2.log")
OUTPUTS = ["REPORT.md", "category-styles.md", "conversion-checklist.md", "higgsfield-guide.md", "ad-breakdowns.md",
           "edit-rules.md", "references.md"]
ZIP = os.path.join(os.path.dirname(R), "round2.zip")

HOURS, RESEARCH_HOURS = float(os.environ.get("STUDY2_HOURS", "24")), float(os.environ.get("STUDY2_RESEARCH_HOURS", "20"))
RESEARCH_KEY = os.environ.get("STUDY_KEY_KIND", "shared") == "research"
KEYID = "research" if RESEARCH_KEY else "shared"
DAILY_CAP = int(os.environ.get("STUDY2_DAILY_CAP") or ("150" if RESEARCH_KEY else "75"))
ASSEMBLY_RESERVE = 30
MAX_CALLS = 3
CHUNK_SECONDS = 14 * 60
UA = "Mozilla/5.0 (compatible; GrowthArchitectResearch/2.0; public research, 1 req/5s; +https://github.com/omarjaradat2006-sudo/agent-hq)"
UA_TOKEN = "growtharchitectresearch"
SOCIAL = re.compile(r"(^|\.)(tiktok|facebook|instagram|linkedin|x|twitter|reddit|pinterest|youtube|youtu|quora)\.(com|be)$")
SOCIAL_OK = ("ads.tiktok.com", "business.tiktok.com")          # public help / business pages only
PROMO = re.compile(r"(\b\d{1,2}\s?%\s?off\b|\bsale\b|\bdiscount|\bbogo\b|buy one,? get|free gift|coupon|promo code|use code|\bcode [A-Z0-9]{3,}"
                   r"|save \$?\d+|black friday|cyber monday|limited[- ]time (offer|deal)|clearance|\bdeals?\b|% off)", re.I)
PLACEHOLDER = re.compile(r"(example\.(com|org)|verified\.com|yourstore|your-store|placeholder|domain\.com|website\.com|link\.com|url\.com)", re.I)
TAGS = ("PROVEN", "EXPERT", "OPINION")
T0 = time.time()
WEIGHTS = {1: 45, 2: 15, 3: 20, 4: 25, 5: 6}         # expected Gemini calls per gap: the scheduler keeps gaps in step
GAP_NAMES = {1: "Website look by category", 2: "Conversion checklist", 3: "Higgsfield", 4: "Shot-by-shot ad breakdowns",
             5: "Edit details"}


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
    print(f"{time.strftime('%F %T')} study2: {m}", flush=True)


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
    if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK):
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


def yt_search(st, q, n=8, duration=None):
    """[{id,title,channel,secs,views}] from the YouTube Data API (YOUTUBE_API_KEY), else yt-dlp search (free, no key)."""
    out, key = [], os.environ.get("YOUTUBE_API_KEY")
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
    mark_seen(*[f"https://www.youtube.com/watch?v={v['id']}" for v in out])
    return out


# ---------------- queue + state ----------------
def T(id, gap, kind, priority=1, **kw):
    return {"id": id, "gap": gap, "kind": kind, "priority": priority, "status": "todo", "attempts": 0, **kw}


def seed_tasks():
    out = [T("g1-showcase", 1, "showcase", 0, urls=S.SHOPIFY_SHOWCASES),
           T("g1-themes", 1, "theme_crawl", 0)]
    cats = [c[0] for c in S.CATEGORIES]
    for i in range(0, len(cats), 2):
        out.append(T(f"g1-themepick-{'-'.join(cats[i:i + 2])}", 1, "theme_pick", 1, cats=cats[i:i + 2], after=["g1-themes"]))
    for r in range(3):                                   # 3 tasks x up to 2 stores = 5+ per category
        for c in cats:
            out.append(T(f"g1-store-{c}-{r + 1}", 1, "store", 1, cat=c, need=S.STORES_PER_CATEGORY, after=["g1-showcase"]))
    for c in cats:
        out.append(T(f"g1-store-{c}-spare", 1, "store", 2, cat=c, need=S.STORES_PER_CATEGORY + 1, after=["g1-showcase"]))
    idx = []
    for s in S.CONV_SITES:
        idx.append(f"g2-index-{slug(s['host'])}")
        out.append(T(idx[-1], 2, "site_index", 0, site=s["host"]))
    out.append(T("g2-plan", 2, "conv_plan", 0, after=idx))
    out.append(T("g3-sitemap", 3, "hf_sitemap", 0))
    for q in S.HF_YT:
        out.append(T(f"g3-yt-{slug(q)}", 3, "yt_search", 0, q=q, mode="hf", take=3))
    for q in ("Higgsfield MCP server", "Higgsfield API documentation", "Higgsfield credits per video model"):
        out.append(T(f"g3-search-{slug(q)}", 3, "search", 2, q=q, mode="hf", allow=["higgsfield"], take=2, after=["g3-sitemap"]))
    for q in S.AD_BREAKDOWN_YT:
        out.append(T(f"g4-yt-{slug(q)}", 4, "yt_search", 0, q=q, mode="ads", take=3, duration="medium"))
    for brand, q in S.BRAND_ADS:
        out.append(T(f"g4-brand-{slug(brand)}", 4, "yt_search", 0, q=q, mode="brand", brand=brand, take=1, duration="short"))
    for q in S.AD_CASE_SEARCHES:
        out.append(T(f"g4-search-{slug(q)}", 4, "search", 2, q=q, mode="case", allow=None, take=2))
    for q in S.EDIT_YT:
        out.append(T(f"g5-yt-{slug(q)}", 5, "yt_search", 0, q=q, mode="edit", take=2, duration="medium"))
    for q in S.EDIT_SEARCHES:
        out.append(T(f"g5-search-{slug(q)}", 5, "search", 1, q=q, mode="edit", allow=list(S.EDIT_ALLOWED), take=2))
    return out


def fresh_state():
    return {"started": now().isoformat(timespec="seconds"), "calls": {}, "gap_calls": {}, "tavily": {}, "yt_units": {},
            "errors": [], "blocked": {}, "unreachable": {}, "chunks": 0, "assembly": {}, "store_tried": {}, "cands": {},
            "r1": {}, "searches": []}


def init():
    for d in (R, NOTES, WORK, PARTS, SCREENS, PENDING, BACKUP, os.path.dirname(LOG)):
        os.makedirs(d, exist_ok=True)
    st = rjson(STATE) or fresh_state()
    q = rjson(QUEUE)
    if q and q.get("tasks"):
        say(f"queue already exists ({len(q['tasks'])} tasks): resuming")
        wjson(STATE, st)
        return q
    q = {"created": now().isoformat(), "tasks": seed_tasks()}
    st["r1"] = import_round1()
    wjson(QUEUE, q); wjson(STATE, st)
    say(f"queue written: {len(q['tasks'])} starting tasks; round 1 import: {st['r1']}")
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
        for old in sorted(os.listdir(BACKUP))[:-12]:
            os.remove(os.path.join(BACKUP, old))
        st["last_backup"] = h


# ---------------- round 1 import (don't redo what it covered) ----------------
CONV_HOSTS = {s["host"] for s in S.CONV_SITES}
RESEARCH_ORGS = {"baymard.com", "nngroup.com"}           # they run their own usability studies


def sub_of(text):
    t = (text or "").lower()
    best, hits = "general", 0
    for sid, _, kws in S.SUBTOPICS:
        h = sum(1 for k in kws if k.replace("-", " ") in t or k in t)
        if h > hits:
            best, hits = sid, h
    return best


def retag_r1(n):
    """Round 1 over-used PROVEN. Keep PROVEN only for a research org's own numbers; named source = EXPERT; else OPINION."""
    h, who = host(n.get("source_url")), (n.get("who") or "").strip()
    if n.get("tag") == "PROVEN" and h in RESEARCH_ORGS and re.search(r"\d", str(n.get("numbers") or "")):
        return "PROVEN"
    return "EXPERT" if who and who.lower() not in ("null", "none", "unknown") else "OPINION"


def import_round1():
    """Re-use Round 1's good material: its conversion notes from the target sites, its Higgsfield page/video notes and its
    shot-by-shot ad breakdowns (re-tagged under the stricter rules). Its read URLs and watched videos are skipped."""
    got = {"conv": 0, "hf": 0, "ads": 0, "skip_urls": 0}
    skip = set()
    try:
        for line in open(f"{R1}/sources.jsonl", encoding="utf-8"):
            try:
                s = json.loads(line)
            except Exception:
                continue
            if s.get("type") == "youtube" or s.get("via") == "page-read":
                skip.add(lnorm(s["url"]))
    except FileNotFoundError:
        pass
    got["skip_urls"] = len(skip)
    wjson(f"{WORK}/r1_skip.json", sorted(skip))
    for root, _, files in os.walk(f"{R1}/notes"):
        for f in files:
            n = rjson(os.path.join(root, f))
            if not n or not str(n.get("source_url", "")).startswith("http") or PLACEHOLDER.search(n["source_url"]):
                continue
            h, via = host(n["source_url"]), n.get("via")
            base = {"finding": n.get("finding"), "detail": n.get("detail"), "numbers": n.get("numbers"), "who": n.get("who"),
                    "source_url": n["source_url"], "source_title": n.get("source_title"), "date": n.get("source_date"),
                    "via": f"round1 {via}", "round": 1}
            if n.get("ad") and n["ad"].get("shots") and via == "gemini-watched":
                a = n["ad"]
                shots = []
                for s in a.get("shots") or []:
                    m = re.match(r"\s*([\d.]+)\s*-\s*([\d.]+)", str(s.get("t", "")))
                    if m:
                        shots.append({"start_s": float(m.group(1)), "end_s": float(m.group(2)), "shot": s.get("shot"),
                                      "text_on_screen": s.get("text")})
                if len(shots) < 2:
                    continue
                ad = {"brand": a.get("brand"), "product": a.get("product"), "category": a.get("category"), "start": a.get("timestamp"),
                      "length_s": a.get("length_s") or shots[-1]["end_s"], "platform": a.get("platform"),
                      "result_claim": a.get("performance_claim"), "hook_0_3s": {"visual": a.get("hook_0_3s")}, "hook_type": a.get("hook_type"),
                      "structure": a.get("structure"), "shots": shots, "transitions": a.get("transitions"),
                      "captions": a.get("captions_text_style"), "sound": a.get("sound"), "end_card": {"content": a.get("end_card_cta")},
                      "why_it_works": a.get("why_it_works")}
                save_note(4, "ads-r1", {**base, "ad": ad, "tag": retag_r1(n)})
                got["ads"] += 1
            elif h in CONV_HOSTS and via == "page-read" and n.get("topic") in ("conversion", "speed-seo-a11y", "experts"):
                save_note(2, sub_of(f"{n.get('finding')} {n.get('detail')} {n.get('subtopic')}"), {**base, "tag": retag_r1(n)})
                got["conv"] += 1
            elif n.get("topic") in ("higgsfield", "prompts") and (h == "higgsfield.ai" or via == "gemini-watched"):
                save_note(3, "r1", {**base, "tag": retag_r1(n), "prompt": n.get("prompt")})
                got["hf"] += 1
            mark_seen(n["source_url"])
    return got


# ---------------- notes ----------------
def enforce_tag(n):
    """PROVEN = numbers + a method + the source's own authors ran it / own the data. Named source = EXPERT. Else OPINION."""
    nums = re.search(r"\d", str(n.get("numbers") or ""))
    who = str(n.get("who") or "").strip()
    named = bool(who) and who.lower() not in ("null", "none", "unknown", "n/a", "the author", "author")
    if nums and n.get("first_party") is True and str(n.get("method") or "").strip() and named:
        return "PROVEN"
    return "EXPERT" if named else "OPINION"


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
        for f in files:
            if f.endswith(".json"):
                n = rjson(os.path.join(r, f))
                if n:
                    out.append(n)
    return out


def stores():
    by = {}
    for n in all_notes(1):
        if n.get("domain") and n.get("analysis"):
            by[n["domain"]] = n
    return list(by.values())


def cat_count(cat):
    return sum(cat in (s.get("categories") or []) for s in stores())


def ads():
    seen_k, out = set(), []
    for n in sorted(all_notes(4), key=lambda n: n.get("round", 2), reverse=True):
        if not n.get("ad"):
            continue
        a = n["ad"]
        k = (slug(a.get("brand")), slug(a.get("product")), yt_id(n["source_url"]))
        if k in seen_k:
            continue
        seen_k.add(k); out.append(n)
    return out


def progress(name):
    if name == "ads":
        return len(ads())
    if name == "hf_watches":
        return sum(1 for n in rjson(f"{WORK}/watched.json", []) if n.get("mode") == "hf")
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


def calls_allowed(st):
    t = now()
    if st.get("backoff_until") and t.isoformat() < st["backoff_until"]:
        return 0
    _, rend, _ = window(st)
    usable = DAILY_CAP - (ASSEMBLY_RESERVE if t < rend and qday() == qday(rend) else 0)
    return max(0, min(MAX_CALLS, usable - used_today(st)))


class Budget:
    def __init__(self, st, allowed):
        self.st, self.left, self.used, self.heavy = st, allowed, 0, False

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
            st["backoff_until"] = next_reset().isoformat()
            raise RateLimited(str(e)[:200])
        except RuntimeError as e:
            if "429" in str(e):
                raise RateLimited(str(e)[:200])
            if re.search(r"No Gemini Flash model|All Gemini models failed", str(e)) and "HTTP 400" not in str(e):
                raise GeminiBusy(str(e)[:200])
            raise


SYSTEM = ("You are a meticulous research assistant for Growth Architect (an AI that builds Shopify stores and makes Higgsfield "
          "video ads). Report ONLY what the given page, video or data actually shows. Never invent numbers, names, quotes, "
          "preset names or links. If unsure, leave it out.")
FINDING = ('{"page": 1, "finding": "one clear sentence someone can act on", "detail": "how / context", '
           '"numbers": "exact figures from the source or null", "method": "how the source got it: own usability test of N sites, '
           'A/B test, survey of N people, platform data, official pricing page... or null if it is just an opinion", '
           '"who": "named author or organisation that ran it or said it, or null", "first_party": true if THIS source\'s own '
           'authors/organisation ran the test or own the data, false if they repeat someone else, "cited_source": "who they cite, or null"')


# ---------------- GAP 1: Shopify Theme Store + real stores ----------------
def h_showcase(t, st, B, q):
    """Shopify's own 'stores by industry' blog page: every external link, filed under the category of its heading."""
    added = 0
    for url in t["urls"]:
        p = read_page(st, url)
        if not p:
            continue
        add_source(p["url"], p["title"], "web", 1, {"use": "store showcase"})
        for href, txt, heading in p["links"]:
            h = host(href)
            if not h or "shopify" in h or SOCIAL.search(h) or h in ("apps.apple.com", "play.google.com"):
                continue
            hd = heading.lower()
            for cid, _, _, words, _ in S.CATEGORIES:
                if any(w in hd for w in words):
                    lst = st["cands"].setdefault(cid, [])
                    if h not in lst:
                        lst.append(h); added += 1
                        st.setdefault("cand_src", {})[h] = p["url"]
    return [f"showcase: {added} candidate stores filed by category"]


def h_theme_crawl(t, st, B, q):
    """Theme Store theme pages from its sitemap (filtered /themes? listings are robots-blocked). 0 Gemini calls."""
    idx = rjson(f"{WORK}/themes.json", {}) or {}
    todo = t.get("urls")
    if todo is None:
        locs = sitemap_locs(st, S.THEME_SITEMAP)
        by = {}
        for u in locs:
            m = re.match(r"https://themes\.shopify\.com/themes/([a-z0-9-]+)(/presets/[a-z0-9-]+)?/?$", u)
            if m and m.group(1) not in by or (m and m.group(2) and "/presets/" not in by.get(m.group(1), "")):
                by[m.group(1)] = u
        todo = t["urls"] = list(by.values())[:240]
        if not todo:
            return ["theme sitemap gave no theme pages"]
    n = 0
    t_run = time.time()
    while todo and time.time() - T0 < CHUNK_SECONDS - 60 and time.time() - t_run < 300:
        u = todo.pop(0)
        if u in idx:
            continue
        p = read_page(st, u, 300)
        if p:
            ext = sorted({host(l[0]) for l in p["links"] if host(l[0]) and "shopify" not in host(l[0]) and not SOCIAL.search(host(l[0]))})
            idx[u] = {"name": re.sub(r"\s*[-|–].*$", "", p["title"]).strip() or u.split("/")[4], "text": p["text"][:5000],
                      "external": ext[:12]}
            n += 1
        wjson(f"{WORK}/themes.json", idx)
    if todo:
        t["again"] = True
    return [f"themes: +{n} pages ({len(idx)} indexed, {len(todo)} left)"]


def h_theme_pick(t, st, B, q):
    idx = rjson(f"{WORK}/themes.json", {}) or {}
    if not idx:
        return ["no theme pages indexed"]
    blocks = []
    for cid in t["cats"]:
        c = next(c for c in S.CATEGORIES if c[0] == cid)
        scored = []
        for u, th in idx.items():
            tx = th["text"].lower()
            s = sum(tx.count(k) for k in c[2])
            if s:
                i = min(tx.find(k) for k in c[2] if k in tx)
                scored.append((s, u, th["name"], th["text"][max(0, i - 300):i + 500]))
        scored.sort(reverse=True)
        blocks.append({"category": cid, "label": c[1], "themes": [{"url": u, "name": nm, "hits": s, "excerpt": ex} for s, u, nm, ex in scored[:12]]})
    text = B.ask(1, "From these Shopify Theme Store theme pages, pick up to 3 themes per category that the pages themselves say are "
                 "made for that category (industry, catalog size or style). Use ONLY the excerpts. Return ONLY JSON: "
                 '{"picks": [{"category": "id", "themes": [{"url": "exact url from the list", "name": "...", "why": "what the page '
                 'says that fits this category", "features": ["features named on the page"]}]}]}\n\n' + json.dumps(blocks)[:60000], SYSTEM)
    data = G.parse_json(text)
    kept = 0
    for p in data.get("picks") or []:
        cid = p.get("category")
        valid = {b["category"]: {x["url"] for x in b["themes"]} for b in blocks}.get(cid, set())
        th = [x for x in p.get("themes") or [] if isinstance(x, dict) and x.get("url") in valid][:3]
        if th:
            save_note(1, f"themes-{cid}", {"kind": "themes", "category": cid, "themes": th, "tag": "EXPERT", "who": "Shopify Theme Store"})
            kept += len(th)
            for x in th:
                add_source(x["url"], x.get("name"), "web", 1, {"use": f"theme for {cid}"})
    return [f"theme picks: {kept}"]


def css_hex(v):
    v = v.strip()
    m = re.search(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", v)
    if m:
        h = m.group(1).lower()
        return "#" + ("".join(c * 2 for c in h) if len(h) == 3 else h)
    m = re.fullmatch(r"(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})", v) or re.search(r"rgba?\(\s*(\d{1,3})[ ,]+(\d{1,3})[ ,]+(\d{1,3})", v)
    if m and all(int(x) <= 255 for x in m.groups()):
        return "#" + "".join(f"{int(x):02x}" for x in m.groups())
    return None


def palette(css):
    w, var = {}, {}
    for name, val in re.findall(r"--([\w-]+)\s*:\s*([^;{}]+)", css):
        h = css_hex(val)
        if h:
            k = 3 if re.search(r"colou?r|background|bg|text|foreground|accent|button|btn|border|primary|secondary|brand|scheme", name, re.I) else 1
            w[h] = w.get(h, 0) + k
            var.setdefault(h, name)
    for m in re.findall(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", css):
        h = css_hex(m)
        w[h] = w.get(h, 0) + 1
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    out = []
    for h, k in sorted(w.items(), key=lambda x: -x[1]):
        if all(sum(abs(a - b) for a, b in zip(rgb(h), rgb(o["hex"]))) > 24 for o in out):
            out.append({"hex": h, "var": var.get(h), "weight": k})
        if len(out) >= 10:
            break
    return out


GENERIC_FONTS = re.compile(r"^(serif|sans-serif|monospace|cursive|fantasy|system-ui|inherit|initial|unset|-apple-system|blinkmacsystemfont|"
                           r"ui-sans-serif|ui-serif|ui-monospace|segoe ui|roboto|helvetica|helvetica neue|arial|times new roman|times|"
                           r"apple color emoji|segoe ui emoji|segoe ui symbol|noto color emoji|var\(.*|.*icon.*|swiper-icons|slick|fontawesome.*|"
                           r"font awesome.*|icomoon|.*glyph.*)$", re.I)


def fonts(css, raw):
    cnt = {}
    decl = re.findall(r"font-family\s*:\s*([^;}{]+)", css) + re.findall(r"--font[\w-]*famil[\w-]*\s*:\s*([^;}{]+)", css)
    for d in decl:
        f = d.split(",")[0].strip().strip("'\"").strip()
        if f and not GENERIC_FONTS.match(f) and len(f) < 40:
            cnt[f] = cnt.get(f, 0) + 1
    for fam in re.findall(r"fonts\.googleapis\.com/css2?\?family=([^\"'&>]+)", raw):
        for f in fam.split("|"):
            f = urllib.parse.unquote_plus(f.split(":")[0])
            cnt[f] = cnt.get(f, 0) + 3
    return [f for f, _ in sorted(cnt.items(), key=lambda x: -x[1])[:6]]


EFFECTS = [("Swiper carousel", r"swiper"), ("Splide carousel", r"splide"), ("Flickity carousel", r"flickity"),
           ("Slick carousel", r"slick-slider|slick\.min"), ("Glide carousel", r"glide__"), ("Embla carousel", r"embla"),
           ("Lenis smooth scroll", r"lenis"), ("GSAP animation", r"gsap|scrolltrigger"), ("AOS scroll animations", r"data-aos|aos\.js"),
           ("Animate-on-scroll (theme)", r"scroll-trigger|animate--slide-in|animate-on-scroll|data-animate"),
           ("3D / AR model viewer", r"model-viewer"), ("Background / hero video", r"<video[^>]*(autoplay|muted|loop)"),
           ("Parallax", r"parallax"), ("Marquee / scrolling text", r"marquee|ticker"),
           ("Sticky header", r"sticky-header|header--sticky|header-sticky|data-sticky-header|sticky_header"),
           ("Sticky add-to-cart", r"sticky-atc|sticky-add|sticky_add|sticky-cart|product-sticky|sticky-buy"),
           ("Quick add / quick view", r"quick-add|quick-view|quickview|quick_add|quick-shop"), ("Cart drawer", r"cart-drawer|cart_drawer|drawer--cart|side-cart|cart-flyout"),
           ("Predictive search", r"predictive-search"), ("Mega menu", r"mega-menu|megamenu"),
           ("Image hover swap", r"media--hover-effect|secondary-image|image--hover|hover-image|card__media--secondary|second-image"),
           ("Image zoom / lightbox", r"photoswipe|lightbox|image-zoom|media-zoom|data-zoom"), ("Countdown timer", r"countdown"),
           ("Colour swatches", r"swatch")]
APPS = [("Judge.me reviews", r"judge\.me|judgeme"), ("Yotpo reviews", r"yotpo"), ("Okendo reviews", r"okendo"), ("Loox reviews", r"loox"),
        ("Stamped reviews", r"stamped\.io"), ("Junip reviews", r"junip"), ("Klaviyo email", r"klaviyo"), ("Attentive SMS", r"attn\.tv|attentive"),
        ("Postscript SMS", r"postscript"), ("Rebuy upsells", r"rebuy"), ("Afterpay", r"afterpay"), ("Klarna", r"klarna"),
        ("Shop Pay Installments", r"shopify-payment-terms|shop-pay-installments"), ("Recharge subscriptions", r"rechargeapps|rechargepayments"),
        ("Gorgias chat", r"gorgias"), ("Tolstoy video", r"tolstoy"), ("Searchanise / Boost / Algolia search", r"searchanise|boost-pfs|algolia")]


def sections(raw):
    out = []
    for i in re.findall(r'id="shopify-section-([^"]+)"', raw):
        s = i.split("__", 1)[1] if "__" in i else i
        s = re.sub(r"^(template--\d+|sections--\d+)[_-]*", "", s)
        s = re.sub(r"_(?=[A-Za-z0-9]{6}$)(?=[A-Za-z0-9]*[A-Z0-9])[A-Za-z0-9]{6}$", "", s)   # random block suffix like _jK9mPq
        s = re.sub(r"[_-]?\d{3,}[_-]?", "", s).strip("_-") or i
        if not out or out[-1] != s:
            out.append(s)
    return out[:30]


def detect(patterns, blob):
    return [name for name, rx in patterns if re.search(rx, blob, re.I)]


def products_summary(data):
    ps = data.get("products") or []
    prices, cmp_share, imgs, vars_, types = [], 0, [], [], {}
    for p in ps:
        vs = p.get("variants") or []
        pr = [float(v["price"]) for v in vs if str(v.get("price", "")).replace(".", "", 1).isdigit()]
        if pr:
            prices.append(min(pr))
        if any(v.get("compare_at_price") and float(v["compare_at_price"] or 0) > float(v.get("price") or 0) for v in vs):
            cmp_share += 1
        imgs.append(len(p.get("images") or [])); vars_.append(len(vs))
        if p.get("product_type"):
            types[p["product_type"]] = types.get(p["product_type"], 0) + 1
    if not ps:
        return None
    return {"count": len(ps), "count_note": "250+ (first page full)" if len(ps) >= 250 else str(len(ps)),
            "price_min": min(prices) if prices else None, "price_median": round(statistics.median(prices), 2) if prices else None,
            "price_max": max(prices) if prices else None, "compare_at_share": round(cmp_share / len(ps), 2),
            "avg_images": round(sum(imgs) / len(imgs), 1), "avg_variants": round(sum(vars_) / len(vars_), 1),
            "top_types": [k for k, _ in sorted(types.items(), key=lambda x: -x[1])[:5]],
            "first_handle": next((p["handle"] for p in ps if p.get("images")), ps[0].get("handle"))}


def chromium():
    for c in ("chromium", "chromium-browser", "google-chrome"):
        p = shutil.which(c)
        if p:
            return p
    return "/snap/bin/chromium" if os.path.exists("/snap/bin/chromium") else None


def screenshot(url, path):
    ch = chromium()
    if not ch or os.environ.get("STUDY2_NO_SHOTS"):
        return False
    try:
        subprocess.run([ch, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                        "--window-size=1280,2000", "--virtual-time-budget=8000", f"--user-agent={UA}", f"--screenshot={path}", url],
                       capture_output=True, timeout=75)
        return os.path.exists(path) and os.path.getsize(path) > 20_000
    except Exception:
        return False


def mask_promo(text):
    return PROMO.sub("[promo]", text or "")


def collect_store(st, domain):
    """All the facts that need no Gemini: Shopify check, theme, sections, palette, fonts, effects, apps, products, screenshot."""
    pend = f"{PENDING}/{domain}.json"
    rec = rjson(pend)
    if rec and rec.get("fetched", "") >= (now() - datetime.timedelta(hours=30)).isoformat():
        return rec
    url = f"https://{domain}/"
    g = get(st, url)
    if not g:
        st["store_tried"][domain] = "homepage unreachable / blocked / robots"
        return None
    final, _, raw = g
    if not re.search(r"cdn\.shopify\.com|Shopify\.theme|shopify-section|/cdn/shop/", raw):
        st["store_tried"][domain] = "not a Shopify store (no Shopify markers)"
        return None
    theme = {}
    m = re.search(r"Shopify\.theme\s*=\s*\{", raw)
    if m:
        try:
            j, _ = json.JSONDecoder().raw_decode(raw[m.end() - 1:])
            theme = {k: j.get(k) for k in ("name", "schema_name", "schema_version", "theme_store_id")}
        except Exception:
            pass
    cur = re.search(r'Shopify\.currency\s*=\s*\{"active":"([A-Z]{3})"', raw)
    inline = "\n".join(re.findall(r"(?is)<style[^>]*>(.*?)</style>", raw))
    css_links = re.findall(r'<link[^>]+href="([^"]+\.css[^"]*)"', raw) + re.findall(r"<link[^>]+href='([^']+\.css[^']*)'", raw)
    css_links = [urllib.parse.urljoin(final, u) for u in css_links if re.search(r"cdn\.shopify\.com|/cdn/shop/", u)]
    css_links.sort(key=lambda u: 0 if re.search(r"(base|theme|styles?|main)[.-]", u) else 1)
    css = inline
    for u in css_links[:2]:
        c = get(st, u, accept="text/css,*/*", maxbytes=1_500_000)
        if c:
            css += "\n" + c[2]
    blob = raw + "\n" + css[:400_000]
    rec = {"domain": domain, "url": final, "fetched": now().isoformat(timespec="minutes"), "theme": theme,
           "currency": cur.group(1) if cur else None, "sections": sections(raw), "palette": palette(css), "fonts": fonts(css, raw),
           "effects": detect(EFFECTS, blob), "apps": detect(APPS, raw), "text": mask_promo(parse_page(raw, final)["text"][:5000])}
    pj = get(st, f"https://{domain}/products.json?limit=250", accept="application/json", maxbytes=6_000_000)
    if pj:
        try:
            rec["products"] = products_summary(json.loads(pj[2]))
        except Exception:
            rec["products"] = None
    h = (rec.get("products") or {}).get("first_handle")
    if h:
        pg = get(st, f"https://{domain}/products/{h}")
        if pg:
            rec["product_url"] = pg[0]
            rec["pdp_sections"] = sections(pg[2])
            rec["pdp_effects"] = detect(EFFECTS, pg[2])
            rec["pdp_text"] = mask_promo(parse_page(pg[2], pg[0])["text"][:2500])
    os.makedirs(SCREENS, exist_ok=True)
    shot = f"{SCREENS}/{domain}.png"
    rec["screenshot"] = os.path.exists(shot) or screenshot(final, shot)
    wjson(pend, rec)
    return rec


def next_candidate(st, cat, exclude=()):
    c = next(c for c in S.CATEGORIES if c[0] == cat)
    done = {s["domain"]: s for s in stores()}
    pool = list(st["cands"].get(cat, []))
    idx = rjson(f"{WORK}/themes.json", {}) or {}
    for th in idx.values():                         # example stores linked from theme pages that fit this category
        if any(k in th["text"].lower() for k in c[2]):
            pool += th.get("external") or []
    pool += c[4]
    for d in pool:
        d = d.lower().removeprefix("www.")
        if d in exclude:
            continue
        if d in done:
            if cat not in (done[d].get("categories") or []) and (cat not in S.CROSS_FILL or S.CROSS_FILL[cat](done[d])):
                return d
            continue
        if d not in done and d not in st["store_tried"] and d not in st["blocked"]:
            return d
    return None


STORE_SCHEMA = ('{"stores": [{"domain": "...", "hero_type": "full-bleed lifestyle photo | product on plain background | video | '
                'slideshow | split image + text | editorial text-led | collection grid | other", "hero_detail": "...", '
                '"layout_summary": "the homepage section order in plain words", "photo_style": "studio / lifestyle / UGC / flat-lay / '
                'on-model / dark-moody / bright-airy... with detail", "product_display": "how product cards look (image ratio, hover, '
                'badges, quick add, reviews stars)", "price_display": "how prices are shown (compare-at strike-through, from-price, '
                'installments, currency)", "interactive_effects": ["..."], "copy_tone": "...", "palette_roles": {"background": "#hex", '
                '"text": "#hex", "accent": "#hex", "button": "#hex"}, "heading_font": "...", "body_font": "...", '
                '"patterns_to_learn": ["3 design patterns worth learning (patterns, never copy the design)"]}]}')


def h_store(t, st, B, q):
    cat, need = t["cat"], t.get("need", S.STORES_PER_CATEGORY)
    if cat_count(cat) >= need:
        t["skipped"] = True
        return [f"{cat} already has {cat_count(cat)} stores"]
    got, tries, tried = [], 0, set()
    done = {s["domain"]: s for s in stores()}
    while len(got) < 2 and tries < 6 and time.time() - T0 < CHUNK_SECONDS - 150 and cat_count(cat) + len(got) < need:
        d = next_candidate(st, cat, tried)
        if not d:
            break
        tries += 1; tried.add(d)
        if d in done:                                     # already analysed for another category: just file it here too (0 calls)
            refile_store(d, cat)
            continue
        rec = collect_store(st, d)
        if not rec:
            continue
        if cat in S.CROSS_FILL and not S.CROSS_FILL[cat](rec):
            st["store_tried"][d] = f"doesn't fit {cat} ({(rec.get('products') or {}).get('count_note', 'product count unknown')} products)"
            continue
        got.append(rec)
    if not got:
        return [f"{cat}: no new reachable store ({tries} tried)"]
    parts = [{"text": "Analyse these real Shopify stores for a designer learning category patterns. For each store you get facts "
                      "pulled from its public HTML/CSS/products.json (trust these), its visible homepage text (sale lines replaced by "
                      "[promo]) and, when available, a desktop screenshot. Palette roles must use ONLY hex codes from that store's "
                      "palette list; fonts ONLY from its fonts list (else null). Never describe or copy sale banners or discount offers. "
                      f"Return ONLY JSON: {STORE_SCHEMA}"}]
    for r in got:
        facts = {k: r.get(k) for k in ("domain", "theme", "currency", "sections", "palette", "fonts", "effects", "apps", "products",
                                       "pdp_sections", "pdp_effects")}
        parts.append({"text": f"\n=== STORE {r['domain']} ===\nFACTS: {json.dumps(facts)}\nHOMEPAGE TEXT: {r['text'][:3500]}\n"
                              f"PRODUCT PAGE TEXT: {(r.get('pdp_text') or '')[:1500]}"})
        if r.get("screenshot") and os.path.exists(f"{SCREENS}/{r['domain']}.png"):
            parts.append(G.image_part(f"{SCREENS}/{r['domain']}.png", "image/png"))
    text = B.ask(1, parts, SYSTEM, heavy=True)
    data = {s.get("domain"): s for s in (G.parse_json(text).get("stores") or []) if isinstance(s, dict)}
    out = []
    for r in got:
        a = data.get(r["domain"]) or next(iter(data.values()), None) if len(got) == 1 else data.get(r["domain"])
        if not a:
            continue
        hexes = {p["hex"] for p in r["palette"]}
        a["palette_roles"] = {k: v.lower() for k, v in (a.get("palette_roles") or {}).items() if isinstance(v, str) and v.lower() in hexes}
        fl = {f.lower() for f in r["fonts"]}
        for k in ("heading_font", "body_font"):
            if not isinstance(a.get(k), str) or a[k].lower() not in fl:
                a[k] = None
        cats = [cat] + [c for c, fn in S.CROSS_FILL.items() if c != cat and fn(r)]
        rec = {k: v for k, v in r.items() if k not in ("text", "pdp_text")}
        rec.update(analysis=a, categories=cats, tag="OBSERVED", who="public store pages", source_url=r["url"])
        save_note(1, f"stores-{slug(r['domain'])}", rec)
        add_source(r["url"], r["domain"], "store", 1, {"categories": cats, "via": st.get("cand_src", {}).get(r["domain"], "candidate list")})
        st["store_tried"][r["domain"]] = "analysed"
        out.append(r["domain"])
    return [f"{cat}: analysed {', '.join(out) or 'none'} ({tries} tried)"]


def refile_store(domain, cat):
    for r, _, files in os.walk(os.path.join(NOTES, "g1")):
        for f in files:
            p = os.path.join(r, f)
            n = rjson(p)
            if n and n.get("domain") == domain and cat not in (n.get("categories") or []):
                n["categories"] = (n.get("categories") or []) + [cat]
                wjson(p, n)
                return


# ---------------- GAP 2: conversion sources ----------------
def h_site_index(t, st, B, q):
    site = next(s for s in S.CONV_SITES if s["host"] == t["site"])
    urls = set()
    for sm in site["sitemaps"]:
        for u in sitemap_locs(st, sm, hint=lambda c: re.search(r"post|blog|article|page|sitemap\.xml$", c) is not None):
            if host(u) == site["host"] and re.search(site["path"], urllib.parse.urlsplit(u).path):
                urls.add(u)
        if urls:
            break
    for lp in site["listing"]:
        p = read_page(st, lp, 300)
        if p:
            for href, _, _ in p["links"]:
                if host(href) == site["host"] and re.search(site["path"], urllib.parse.urlsplit(href).path):
                    urls.add(href.split("#")[0])
    idx = rjson(f"{WORK}/conv_index.json", {}) or {}
    idx[site["host"]] = sorted(urls)[:5000]
    wjson(f"{WORK}/conv_index.json", idx)
    return [f"{site['host']}: {len(urls)} article URLs"]


def score(url, kws):
    p = urllib.parse.urlsplit(url).path.lower()
    return sum(3 if k in p.split("/")[-1] else 1 for k in kws if k in p)


def add_task(q, t):
    if any(x["id"] == t["id"] for x in q["tasks"]):
        return False
    q["tasks"].append(t)
    return True


def h_conv_plan(t, st, B, q):
    idx = rjson(f"{WORK}/conv_index.json", {}) or {}
    skip = set(rjson(f"{WORK}/r1_skip.json", []))
    r1 = {}
    for n in all_notes(2):
        if n.get("round") == 1:
            r1[n["sub"]] = r1.get(n["sub"], 0) + 1
    used, made = set(), []
    for sid, label, kws in S.SUBTOPICS:
        picks = []
        for site in S.CONV_SITES:
            cand = sorted([(score(u, kws), u) for u in idx.get(site["host"], []) if lnorm(u) not in skip and u not in used], reverse=True)
            picks += [u for s, u in cand[:2] if s >= 3]
        want = max(2, S.READS_PER_SUBTOPIC - r1.get(sid, 0) // 3)
        picks = picks[:want]
        used.update(picks)
        for i in range(0, len(picks), 2):
            if add_task(q, T(f"g2-read-{sid}-{i // 2 + 1}", 2, "read", 1, urls=picks[i:i + 2], mode="conv", sub=sid)):
                made.append(sid)
        if len(picks) < 2:
            names = " ".join(s["name"] for s in S.CONV_SITES[:3])
            add_task(q, T(f"g2-search-{sid}", 2, "search", 1, q=f"{label} ecommerce research {names}", mode="conv", sub=sid,
                          allow=sorted(CONV_HOSTS), take=2))
    return [f"conversion plan: {len(made)} read tasks; searches only where indexes came up short"]


# ---------------- reading pages (gap 2, 3, 4 case studies, 5) ----------------
READ_ASK = {
    "conv": "Topic: e-commerce conversion ({sub}). Extract findings about product page layout, reviews, trust signals, shipping/returns "
            "info, mobile checkout, page speed, email capture, bundles and upsells. Set \"sub\" to one of: {subs}.",
    "hf": "Topic: Higgsfield AI ({sub}). Extract: which video models exist and what each is good/bad at (and what morphs), camera and "
          "motion preset names EXACTLY as written, how to keep a product looking exactly like its photo, credit costs per model/plan, "
          "API/MCP details, and any prompts shown. Also fill \"presets\": [names exactly as written on the page], \"models\": [...], "
          "\"credits\": [{{\"item\": \"...\", \"credits\": \"...\", \"plan\": \"...\"}}], \"prompts\": [\"exact prompt text\"].",
    "case": "Topic: real product video ads and their results (agency or brand case studies). Extract each ad's concept, hook, "
            "structure, edit details and the result numbers, and who ran the campaign.",
    "edit": "Topic: editing short-form product ads: shot lengths, transitions/swipes, on-screen text size, safe zones, word counts, "
            "captions, end cards, video length. Extract exact rules and numbers.",
}


def h_read(t, st, B, q):
    pages = []
    for u in t["urls"]:
        p = read_page(st, u)
        if p:
            pages.append(p)
    if not pages:
        return ["no page readable"]
    subs = ", ".join(s[0] for s in S.SUBTOPICS)
    ask = READ_ASK[t["mode"]].format(sub=t.get("sub") or t.get("bucket") or "", subs=subs)
    body = "\n\n".join(f"=== PAGE {i + 1}: {p['url']} | {p['title']} | published {p['date'] or 'unknown'} ===\n{p['text'][:18000]}"
                       for i, p in enumerate(pages))
    extra = ', "sub": "..."' if t["mode"] == "conv" else ""
    tail = ', "presets": [], "models": [], "credits": [], "prompts": []' if t["mode"] == "hf" else ""
    text = B.ask(t["gap"], f"{ask}\nReturn ONLY JSON: {{\"findings\": [{FINDING}{extra}}}]{tail}}}\nMax 8 findings per page; "
                           f"return {{\"findings\": []}} if a page has nothing useful.\n\n{body}", SYSTEM)
    d = G.parse_json(text)
    kept = 0
    for f in d.get("findings") or []:
        if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
            continue
        try:
            p = pages[int(f.get("page") or 1) - 1]
        except (ValueError, IndexError):
            p = pages[0]
        sub = f.get("sub") if f.get("sub") in {s[0] for s in S.SUBTOPICS} else (t.get("sub") or t.get("bucket") or t["mode"])
        n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "method": f.get("method"),
             "who": f.get("who"), "first_party": f.get("first_party") is True, "cited_source": f.get("cited_source"),
             "source_url": p["url"], "source_title": p["title"], "date": p["date"] or None, "via": "page-read", "round": 2}
        n["tag"] = enforce_tag(n)
        save_note(t["gap"], sub, n); kept += 1
    if t["mode"] == "hf":
        names = rjson(f"{WORK}/hf_names.json", {}) or {}
        alltext = " ".join(p["text"].lower() for p in pages)
        for k in ("presets", "models"):
            for nm in d.get(k) or []:
                if isinstance(nm, str) and 2 < len(nm) < 60 and nm.lower() in alltext:     # only names really on the page
                    lst = names.setdefault(f"page_{k}", {})
                    lst.setdefault(nm, next((p["url"] for p in pages if nm.lower() in p["text"].lower()), pages[0]["url"]))
        for c in d.get("credits") or []:
            if isinstance(c, dict) and re.search(r"\d", str(c.get("credits"))) and str(c.get("credits")) in alltext:
                names.setdefault("credits", []).append({**c, "source_url": pages[0]["url"]})
        for pr in d.get("prompts") or []:
            if isinstance(pr, str) and len(pr) > 25 and pr.lower()[:40] in alltext:
                names.setdefault("prompts", []).append({"prompt": pr, "source_url": pages[0]["url"]})
        wjson(f"{WORK}/hf_names.json", names)
    for p in pages:
        add_source(p["url"], p["title"], "web", t["gap"], {"mode": t["mode"], "sub": t.get("sub") or t.get("bucket")})
    return [f"read {len(pages)} page(s): {kept} findings"]


def h_search(t, st, B, q):
    res, used = web_search(st, t["q"])
    allow = t.get("allow")
    keep = []
    skip = set(rjson(f"{WORK}/r1_skip.json", []))
    for title, url, _ in res:
        h = host(url)
        if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK):
            continue
        if allow and not any(a in h or a in url for a in allow):
            continue
        if lnorm(url) in skip:
            continue
        keep.append(url)
    keep = keep[:t.get("take", 2)]
    if keep:
        add_task(q, T(t["id"] + "-read", t["gap"], "read", 1, urls=keep, mode=t["mode"], sub=t.get("sub"), bucket=t.get("bucket")))
    return [f"search [{used}]: {len(res)} results, {len(keep)} to read"]


# ---------------- GAP 3: Higgsfield sitemaps ----------------
def h_hf_sitemap(t, st, B, q):
    names, pages = rjson(f"{WORK}/hf_names.json", {}) or {}, []
    g = get(st, S.HF_SITEMAP, accept="application/xml,text/xml,*/*")
    if not g:
        return ["higgsfield.ai sitemap unreachable"]
    children = re.findall(r"<loc>\s*([^<]+?)\s*</loc>", g[2])
    for c in children:
        if re.search(r"sitemap-(es|ko)\.xml|projects|original-series", c):
            continue
        locs = sitemap_locs(st, c)
        kind = next((k for k in S.HF_NAME_SITEMAPS if f"/{k}/" in c), None)
        if kind:
            lst = names.setdefault(kind, {})
            for u in locs:
                sl = urllib.parse.urlsplit(u).path.rstrip("/").split("/")[-1]
                if sl and sl != kind:
                    lst.setdefault(sl.replace("-", " ").replace("_", " ").title(), u)
        else:
            pages += locs
    wjson(f"{WORK}/hf_names.json", names)
    skip, used, made = set(rjson(f"{WORK}/r1_skip.json", [])), set(), 0
    for bucket, kws, take in S.HF_BUCKETS:
        cand = sorted([(score(u, kws), u) for u in pages if lnorm(u) not in skip and u not in used], reverse=True)
        picks = [u for s, u in cand if s > 0][:take]
        used.update(picks)
        for i in range(0, len(picks), 2):
            made += add_task(q, T(f"g3-read-{bucket}-{i // 2 + 1}", 3, "read", 1, urls=picks[i:i + 2], mode="hf", bucket=bucket))
    return [f"higgsfield: {sum(len(v) for k, v in names.items() if k in S.HF_NAME_SITEMAPS)} preset/effect/app names, "
            f"{len(pages)} pages indexed, {made} read tasks"]


# ---------------- YouTube (gaps 3, 4, 5) ----------------
def h_yt_search(t, st, B, q):
    vids = yt_search(st, t["q"], 8, t.get("duration"))
    skip = set(rjson(f"{WORK}/r1_skip.json", []))
    have = {x.get("video") for x in q["tasks"]}
    ok = []
    for v in sorted(vids, key=lambda v: -v["views"]):
        if f"yt:{v['id']}" in skip or v["id"] in have or not v["secs"]:
            continue
        if t["mode"] == "brand":
            if v["secs"] > 90 or slug(t["brand"]).replace("-", "") not in slug(v["channel"]).replace("-", ""):
                continue
        elif v["secs"] > 25 * 60 or v["secs"] < 45:
            continue
        ok.append(v)
    until = {"ads": ("ads", S.ADS_TARGET), "brand": ("ads", S.ADS_TARGET), "hf": ("hf_watches", S.HF_WATCHES)}.get(t["mode"])
    for v in ok[:t.get("take", 2)]:
        add_task(q, T(f"{t['id']}-v{v['id']}", t["gap"], "yt_watch", 1, video=v["id"], url=f"https://www.youtube.com/watch?v={v['id']}",
                      mode=t["mode"], title=v["title"], channel=v["channel"], secs=v["secs"], views=v["views"], until=until))
    return [f"{len(vids)} videos found, {min(len(ok), t.get('take', 2))} queued to watch"]


AD_SCHEMA = ('{"video_ok": true, "speaker": "named presenter/channel or null", "speaker_ran_it": true if the speaker made or ran these '
             'ads themselves, "ads": [{"brand": "...", "product": "...", "category": "...", "start": "m:ss where the ad starts in this video", '
             '"length_s": 0, "platform": "TikTok/Meta/YouTube/unknown", "result_claim": "what the video says about its results, exact, or null", '
             '"hook_0_3s": {"visual": "exactly what is on screen in the first 3 s", "audio": "exact first words / sound", '
             '"text_on_screen": "exact words or null"}, "hook_type": "...", "structure": "problem-solution / UGC testimonial / demo / '
             'before-after / unboxing / listicle / other", "shots": [{"start_s": 0.0, "end_s": 1.5, "shot": "shot size + camera move + '
             'subject + action", "transition_in": "cut / swipe / whip pan / zoom / match cut / jump cut / other", "text_on_screen": '
             '"exact words or null", "text_size": "small / medium / large", "text_position": "top / middle / bottom"}], '
             '"captions": "burned-in captions? style (word-by-word, highlighted, plain)", "sound": "voiceover / music / trending audio / '
             'sfx / silence", "end_card": {"present": true, "length_s": 0, "content": "logo / product / CTA words"}, '
             '"why_it_works": "...", "why_source": "the speaker\'s explanation, or \'observation\' if you are judging"}]}')


def ts_secs(t):
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d+):(\d{2})\s*", str(t or ""))
    return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else 0


def h_yt_watch(t, st, B, q):
    vid, url = t["video"], t["url"]
    if t.get("until") and progress(t["until"][0]) >= t["until"][1]:
        t["skipped"] = True
        return [f"target reached ({t['until'][0]}), not watched"]
    end = 900 if t["mode"] in ("ads", "hf", "edit") else 120
    part = {"file_data": {"file_uri": url}, "video_metadata": {"start_offset": "0s", "end_offset": f"{end}s"}}
    if t["mode"] in ("ads", "brand"):
        ask = (f"Watch this YouTube video ({url}). " + ("It is a brand's own product ad: break it down shot by shot." if t["mode"] == "brand"
               else "It should show or break down real product video ads. For EVERY distinct real product ad shown (max 6), give a "
                    "shot-by-shot breakdown with shot times measured from the start of that ad.") +
               f" Only describe what you actually see and hear. Return ONLY JSON: {AD_SCHEMA}\nIf it is not about real product ads, "
               "return {\"video_ok\": false, \"ads\": []}.")
    else:
        topic = ("Higgsfield AI for product videos: models, camera/motion presets (exact names as shown on screen), keeping the product "
                 "identical to its photo, credit costs, settings and the exact prompts typed" if t["mode"] == "hf" else
                 "editing short-form product ads: shot lengths, transitions/swipes, on-screen text size and word counts, captions, end cards")
        ask = (f"Watch this YouTube video ({url}). Topic: {topic}. Extract specific, actionable lessons with exact settings, numbers and "
               "names. Return ONLY JSON: {\"video_ok\": true, \"speaker\": \"named person/channel or null\", \"findings\": [{\"finding\": "
               "\"...\", \"detail\": \"...\", \"numbers\": null, \"method\": \"what they tested or showed, or null\", \"first_party\": true if "
               "they ran the test themselves, \"timestamp\": \"m:ss\"}], \"presets_named\": [\"exact names shown/said\"], \"models_named\": [], "
               "\"prompts_shown\": [{\"prompt\": \"exact text\", \"model\": \"...\", \"shot_type\": \"...\"}], \"credit_costs\": "
               "[{\"item\": \"...\", \"credits\": \"...\"}]}\nIf it is off-topic, return {\"video_ok\": false, \"findings\": []}.")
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
    w = rjson(f"{WORK}/watched.json", []) or []
    w.append({"video": vid, "mode": t["mode"], "ok": bool(d.get("video_ok", True))}); wjson(f"{WORK}/watched.json", w)
    if not d.get("video_ok", True):
        add_source(url, t.get("title") or "", "youtube", t["gap"], {"off_topic": True})
        return ["video was off-topic"]
    who = d.get("speaker") or t.get("channel")
    kept = 0
    if t["mode"] in ("ads", "brand"):
        for a in d.get("ads") or []:
            if not isinstance(a, dict):
                continue
            shots = [s for s in a.get("shots") or [] if isinstance(s, dict) and isinstance(s.get("start_s"), (int, float))
                     and isinstance(s.get("end_s"), (int, float)) and s["end_s"] > s["start_s"]]
            if len(shots) < 2:
                continue
            a["shots"] = shots
            a["length_s"] = a.get("length_s") or shots[-1]["end_s"]
            if t["mode"] == "brand":
                a["brand"] = a.get("brand") or t["brand"]
            hook = " ".join(str(x) for x in (a.get("hook_0_3s") or {}).values() if x)
            a["hook_uses_discount"] = bool(PROMO.search(hook))
            first = d.get("speaker_ran_it") is True and t["mode"] == "ads"
            n = {"ad": a, "who": who if t["mode"] == "ads" else (t.get("channel") or a.get("brand")),
                 "numbers": a.get("result_claim"), "method": "their own campaign results" if first else None, "first_party": first,
                 "source_url": url + (f"&t={ts_secs(a.get('start'))}s" if ts_secs(a.get("start")) else ""),
                 "source_title": t.get("title"), "via": "gemini-watched", "round": 2, "mode": t["mode"],
                 "why_tag": "EXPERT" if a.get("why_source") and a["why_source"] != "observation" and t["mode"] == "ads" else "OPINION"}
            n["tag"] = enforce_tag(n) if t["mode"] == "ads" else "OPINION"
            save_note(4, slug(a.get("category") or "ads"), n); kept += 1
    else:
        gap, sub = (3, "videos") if t["mode"] == "hf" else (5, "videos")
        for f in d.get("findings") or []:
            if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
                continue
            n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "method": f.get("method"),
                 "who": who, "first_party": f.get("first_party") is True, "source_title": t.get("title"), "via": "gemini-watched", "round": 2,
                 "source_url": url + (f"&t={ts_secs(f.get('timestamp'))}s" if ts_secs(f.get("timestamp")) else "")}
            n["tag"] = enforce_tag(n)
            save_note(gap, sub, n); kept += 1
        if t["mode"] == "hf":
            names = rjson(f"{WORK}/hf_names.json", {}) or {}
            for nm in d.get("presets_named") or []:
                if isinstance(nm, str) and 2 < len(nm) < 60:
                    names.setdefault("video_presets", {}).setdefault(nm, url)
            for nm in d.get("models_named") or []:
                if isinstance(nm, str) and 2 < len(nm) < 60:
                    names.setdefault("video_models", {}).setdefault(nm, url)
            for p in d.get("prompts_shown") or []:
                if isinstance(p, dict) and len(str(p.get("prompt") or "")) > 25:
                    names.setdefault("prompts", []).append({**p, "source_url": url, "who": who})
            for c in d.get("credit_costs") or []:
                if isinstance(c, dict) and re.search(r"\d", str(c.get("credits"))):
                    names.setdefault("video_credits", []).append({**c, "source_url": url, "who": who})
            wjson(f"{WORK}/hf_names.json", names)
    add_source(url, t.get("title") or "", "youtube", t["gap"], {"speaker": who, "notes": kept, "mode": t["mode"], "views": t.get("views")})
    return [f"watched {vid}: {kept} {'ads' if t['mode'] in ('ads', 'brand') else 'findings'}"]


HANDLERS = {"showcase": (h_showcase, 0), "theme_crawl": (h_theme_crawl, 0), "theme_pick": (h_theme_pick, 1), "store": (h_store, 1),
            "site_index": (h_site_index, 0), "conv_plan": (h_conv_plan, 0), "read": (h_read, 1), "search": (h_search, 0),
            "hf_sitemap": (h_hf_sitemap, 0), "yt_search": (h_yt_search, 0), "yt_watch": (h_yt_watch, 1)}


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


# ---------------- assembly (hours 20-24) ----------------
RULES = ("Write plain, direct English for a non-technical founder, precise enough for an AI to follow. Use ONLY the data given. "
         "Put the source link after every sourced rule as [PROVEN](url) / [EXPERT](url) / [OPINION](url) using the tag given. "
         "PROVEN = a real test/study/platform data with a number from the people who ran it; EXPERT = a named source; OPINION = the rest. "
         "Never invent numbers, names or links. Where there is no sourced data write 'No sourced data found' with no link. Never use a "
         "discount or sale line as a hook or example. Return Markdown only, no preamble.")


def brief(notes, keys=("finding", "detail", "numbers", "tag", "who", "source_url", "sub"), limit=90000):
    notes = sorted(notes, key=lambda n: ({"PROVEN": 0, "EXPERT": 1, "OPINION": 2}.get(n.get("tag"), 3), n.get("sub", "")))
    out, size = [], 0
    for n in notes:
        s = json.dumps({k: n.get(k) for k in keys if n.get(k) not in (None, "", [])}, ensure_ascii=False)
        if size + len(s) > limit:
            break
        out.append(s); size += len(s)
    return "\n".join(out)


def store_brief(s):
    a, p = s.get("analysis") or {}, s.get("products") or {}
    return {"store": s["url"], "theme": (s.get("theme") or {}).get("schema_name") or (s.get("theme") or {}).get("name"),
            "sections": s.get("sections"), "palette": [x["hex"] for x in s.get("palette", [])[:6]], "palette_roles": a.get("palette_roles"),
            "fonts": s.get("fonts")[:3], "hero": a.get("hero_type"), "photo": a.get("photo_style"), "products": a.get("product_display"),
            "prices": a.get("price_display"), "price_median": p.get("price_median"), "currency": s.get("currency"),
            "catalog": p.get("count_note"), "effects": sorted(set((s.get("effects") or []) + (a.get("interactive_effects") or [])))[:12],
            "apps": s.get("apps"), "patterns": a.get("patterns_to_learn")}


def asm_cats(i, B):
    cats = S.CATEGORIES[i:i + 2]
    data = []
    for cid, label, *_ in cats:
        ss = [store_brief(s) for s in stores() if cid in (s.get("categories") or [])]
        th = [x for n in all_notes(1) if n.get("kind") == "themes" and n.get("category") == cid for x in n["themes"]]
        data.append({"category": cid, "label": label, "stores": ss, "theme_store_themes": th})
    text = B.ask(1, f"{RULES}\nFor EACH category below write a style recipe that a designer or AI can follow, learned from the real "
                    "stores' patterns (never copy one store's design). Use '## <label>' then these bold lines: **Layout and section order**, "
                    "**Palette** (roles with the hex values the stores actually use, e.g. background #fff..., say how many stores used "
                    "each pattern), **Fonts** (only fonts in the data), **Photo style**, **Hero**, **How products and prices are shown**, "
                    "**Interactive effects**, **Theme Store starting points** (theme names + why), **Do / Don't**. End each with "
                    "'Based on N stores observed on <date>'. If a category has no stores, write 'No sourced data found'.\n\n"
                    + json.dumps(data, ensure_ascii=False)[:90000], SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/cats-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return f"category recipes {', '.join(c[0] for c in cats)}"


def asm_conv(i, B):
    subs = S.SUBTOPICS[i * 4:(i + 1) * 4]
    notes = [n for n in all_notes(2) if n.get("sub") in {s[0] for s in subs} or (i == 1 and n.get("sub") == "general")]
    text = B.ask(2, f"{RULES}\nWrite part of a conversion checklist for a Shopify store. For each topic use '## <topic>' then tick-box "
                    "lines '- [ ] <what to do> - <why, with the exact number if any> [TAG](url)'. Most important first. Topics: "
                    + ", ".join(f"{s[1]} (sub={s[0]})" for s in subs) + "\n\nFINDINGS:\n" + brief(notes), SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/conv-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return f"conversion checklist part {i + 1}"


def hf_lists():
    n = rjson(f"{WORK}/hf_names.json", {}) or {}
    return n


def asm_hf(i, B):
    names = hf_lists()
    notes = all_notes(3)
    short = {k: (list(v.items())[:150] if isinstance(v, dict) else v[:40]) for k, v in names.items()}
    text = B.ask(3, f"{RULES}\nWrite the Higgsfield guide with these sections:\n## Model guide\nA table: model | best product shots | "
                    "strengths | weaknesses | what morphs or breaks | source. Only models named in the data.\n## Camera and motion presets\n"
                    "Only names that appear in NAME LISTS (page_presets, video_presets, mixed-media-presets, effects); group them "
                    "(camera moves, motion/effects, style presets) and say which suit product shots. Keep the exact names.\n## Keeping the "
                    "product identical to its photo\nNumbered steps (start/end frames, reference images, which models, settings, what to avoid).\n"
                    "## Credit costs\nOnly sourced numbers (credits lists), else 'No sourced data found'.\n## API and MCP\nWhat exists, sourced.\n\n"
                    f"NAME LISTS: {json.dumps(short, ensure_ascii=False)[:30000]}\n\nFINDINGS:\n{brief(notes, limit=60000)}",
                 SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/hf-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return "higgsfield guide"


PROMPT_SETS = [["beauty / skincare", "fashion / apparel", "supplements", "tech / gadgets", "jewelry", "food / drink"],
               ["home / decor", "sports gear", "kids / baby", "pets", "luxury", "budget impulse product"]]
SHOTS = ["hero reveal", "macro texture detail", "360 orbit", "lifestyle in use", "UGC handheld", "unboxing", "before / after",
         "pour / splash / texture action", "end-card packshot"]


def asm_prompts(i, B):
    names = hf_lists()
    presets = sorted(set(list((names.get("page_presets") or {}).keys()) + list((names.get("video_presets") or {}).keys())))[:80]
    srcs = (names.get("prompts") or [])[:25]
    rules = brief([n for n in all_notes(3)], limit=25000)
    text = B.ask(3, "Write 22 Higgsfield image-to-video prompts for product ads (2 per product type below, each a different shot type, "
                    f"cover as many of these shot types as possible: {', '.join(SHOTS)}). Product types: {', '.join(PROMPT_SETS[i])}. "
                    "Cinematic language. Each prompt has: subject (generic product, no brand), action, camera_move (a real preset name "
                    "from PRESETS if one fits, else a plain cinematography move), lens, light, negatives (what must not happen: morphing "
                    "label, warped logo, extra hands...), model (only a model named in RULES/SOURCED PROMPTS, else 'any image-to-video model'), "
                    "full_prompt (one paragraph ready to paste), based_on (a source URL from SOURCED PROMPTS/RULES it follows, or "
                    "'template built from the sourced rules'). No discounts or prices in prompts. Return ONLY JSON: "
                    '{"prompts": [{"product_type": "...", "shot_type": "...", "subject": "...", "action": "...", "camera_move": "...", '
                    '"lens": "...", "light": "...", "negatives": "...", "model": "...", "full_prompt": "...", "based_on": "..."}]}\n\n'
                    f"PRESETS: {presets}\n\nSOURCED PROMPTS: {json.dumps(srcs, ensure_ascii=False)[:12000]}\n\nRULES:\n{rules}",
                 SYSTEM, lite=False, temperature=0.6)
    ps = [p for p in (G.parse_json(text).get("prompts") or []) if isinstance(p, dict) and
          all(str(p.get(k) or "").strip() for k in ("product_type", "shot_type", "subject", "action", "camera_move", "lens", "light", "negatives", "full_prompt"))]
    wjson(f"{PARTS}/prompts-{i}.json", ps)
    return f"prompt library part {i + 1}: {len(ps)} prompts"


def ad_stats():
    A = [n["ad"] for n in ads()]
    if not A:
        return None, []
    lens = [a["length_s"] for a in A if isinstance(a.get("length_s"), (int, float)) and a["length_s"] > 0]
    shot_lens, first, cuts3, words, sizes, pos, trans, endcard, endlen, capt, sound = [], [], [], [], {}, {}, {}, 0, [], 0, {}
    for a in A:
        sh = a["shots"]
        d = [s["end_s"] - s["start_s"] for s in sh if s["end_s"] > s["start_s"]]
        shot_lens += d
        first.append(d[0]) if d else None
        cuts3.append(sum(1 for s in sh[1:] if s["start_s"] < 3))
        for s in sh:
            tx = s.get("text_on_screen")
            if tx and str(tx).lower() not in ("null", "none"):
                words.append(len(str(tx).split()))
            for k, dct in (("text_size", sizes), ("text_position", pos), ("transition_in", trans)):
                v = str(s.get(k) or "").lower().strip()
                if v and v not in ("null", "none"):
                    v = v.split("/")[0].strip()[:20]
                    dct[v] = dct.get(v, 0) + 1
        ec = a.get("end_card") or {}
        if ec.get("present") or (ec.get("content") and ec.get("present") is not False):
            endcard += 1
            if isinstance(ec.get("length_s"), (int, float)) and ec["length_s"] > 0:
                endlen.append(ec["length_s"])
        if a.get("captions") and not re.search(r"\bno\b|none|null", str(a["captions"]), re.I):
            capt += 1
        sv = str(a.get("sound") or "").lower()
        for k in ("voiceover", "music", "trending", "sfx", "silence"):
            if k in sv:
                sound[k] = sound.get(k, 0) + 1
    med = lambda x: round(statistics.median(x), 1) if x else None
    q = lambda x, p: round(sorted(x)[int(p * (len(x) - 1))], 1) if x else None
    top = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda x: -x[1])[:6]) or "n/a"
    rows = [("Ads measured", len(A)), ("Ad length, median (middle half)", f"{med(lens)} s ({q(lens, .25)}-{q(lens, .75)} s)"),
            ("Shot length, median (middle half)", f"{med(shot_lens)} s ({q(shot_lens, .25)}-{q(shot_lens, .75)} s)"),
            ("First shot length, median", f"{med(first)} s"), ("Cuts inside the first 3 s, median", med(cuts3)),
            ("Words per on-screen text, median (90th pct)", f"{med(words)} ({q(words, .9)})"), ("Text size (shots)", top(sizes)),
            ("Text position (shots)", top(pos)), ("Transitions (shots)", top(trans)),
            ("Burned-in captions", f"{capt} of {len(A)} ads"), ("End card", f"{endcard} of {len(A)} ads, median {med(endlen)} s"),
            ("Sound", top(sound))]
    return rows, A


def stats_md(rows):
    return ("| measure | value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in rows) +
            "\n\nMEASURED by this study: Gemini watched each ad and timed every shot (timings are about +/- 0.5 s). This is our own "
            "sample of real ads, not an industry benchmark.")


def asm_edit(i, B):
    rows, _ = ad_stats()
    notes = [n for n in all_notes(5)] + [n for n in all_notes(4) if not n.get("ad")]
    text = B.ask(5, f"{RULES}\nWrite edit rules for short product video ads: '## Shot lengths', '## Transitions and swipes', "
                    "'## On-screen text (size, safe zones, word counts)', '## Captions', '## End cards', '## Length per platform'. Each rule "
                    "is one line with the number. Use the MEASURED table (cite it as [MEASURED](#measured-on-our-ad-sample)) and the sourced "
                    "findings (with their tag links).\n\nMEASURED:\n" + (stats_md(rows) if rows else "none") + "\n\nFINDINGS:\n" + brief(notes),
                 SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/edit-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return "edit rules"


def asm_report(i, B):
    summ = summary()
    text = B.ask(1, f"{RULES}\nWrite REPORT.md for Omar, readable in 10 minutes: '# Growth Architect study, round 2: report', a 3-line "
                    "summary, '## What we filled' (one short section per gap with the 3-5 most useful takeaways, each with its tag link), "
                    "'## What is still missing and why' (honest: blocked sites, targets not reached, things with no sourced data), "
                    "'## How much to trust this' (PROVEN/EXPERT/OPINION counts and what they mean). Use the SUMMARY numbers exactly.\n\n"
                    f"SUMMARY: {json.dumps(summ, ensure_ascii=False)[:20000]}\n\nTOP FINDINGS:\n"
                    + brief([n for n in all_notes() if n.get("finding")], limit=50000), SYSTEM, json_out=False, lite=False)
    open(f"{PARTS}/report-{i}.md", "w", encoding="utf-8").write(clean_md(text))
    return "report"


ASM_JOBS = ([("cats", i) for i in range(0, len(S.CATEGORIES), 2)] + [("conv", 0), ("conv", 1), ("hf", 0), ("prompts", 0),
            ("prompts", 1), ("edit", 0), ("report", 0)])
ASM_FN = {"cats": asm_cats, "conv": asm_conv, "hf": asm_hf, "prompts": asm_prompts, "edit": asm_edit, "report": asm_report}


def clean_md(t):
    return re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", (t or "").strip()) + "\n"


def assembly_chunk(st):
    a = st["assembly"]
    did = []
    if not a.get("fallback"):
        build_final(st); a["fallback"] = True; did.append("first full set of files written from saved notes")
    B = Budget(st, calls_allowed(st))
    _, _, end = window(st)
    for kind, key in ASM_JOBS:
        jid = f"{kind}:{key}"
        if a.get(jid) == "done" or a.get(jid + ":tries", 0) >= 2:
            continue
        if kind == "report" and any(a.get(f"{k}:{v}") != "done" and a.get(f"{k}:{v}:tries", 0) < 2 for k, v in ASM_JOBS if k != "report"):
            continue                                       # the report goes last
        if B.left <= 0 or time.time() - T0 > CHUNK_SECONDS or now() >= end - datetime.timedelta(minutes=4):
            break
        a[jid + ":tries"] = a.get(jid + ":tries", 0) + 1
        try:
            did.append(ASM_FN[kind](key, B)); a[jid] = "done"
        except RateLimited as e:
            a[jid + ":tries"] -= 1
            st["errors"].append(f"{now():%m-%d %H:%M} assembly 429: {str(e)[:100]}"); did.append("429, retry next chunk")
            if "chunk call budget" not in str(e) and not st.get("backoff_until", "") > now().isoformat():
                st["backoff_until"] = (now() + datetime.timedelta(minutes=20)).isoformat()
            break
        except Exception as e:
            st["errors"].append(f"{now():%m-%d %H:%M} assembly {jid}: {str(e)[:150]}"); did.append(f"{jid} failed")
        wjson(STATE, st)
    build_final(st)
    left = [j for j in (f"{k}:{v}" for k, v in ASM_JOBS) if a.get(j) != "done"]
    did.append(f"outputs rebuilt, {len(ASM_JOBS) - len(left)}/{len(ASM_JOBS)} write-ups done")
    return did, B.used


# ---------------- building the outputs (always works, Gemini parts where written) ----------------
def part(name):
    p = f"{PARTS}/{name}"
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def head(title, st):
    return (f"# {title}\n\n<!-- Growth Architect research study, round 2. Built {now():%Y-%m-%d %H:%M} Toronto from saved notes. "
            "Tags: PROVEN = a real test/study/platform data with a number from the people who ran it; EXPERT = a named source; "
            "OPINION = everything else; OBSERVED/MEASURED = what this study saw itself on live stores and ads. -->\n")


def raw_findings(notes, empty="No sourced data found."):
    if not notes:
        return empty
    notes = sorted(notes, key=lambda n: {"PROVEN": 0, "EXPERT": 1, "OPINION": 2}.get(n.get("tag"), 3))
    return "\n".join(f"- {n['finding']}" + (f" ({n['numbers']})" if n.get("numbers") else "") + f" [{n['tag']}]({n['source_url']})"
                     for n in notes[:60])


def store_table(ss):
    if not ss:
        return "No store could be read for this category (see REPORT.md for blocked sites)."
    rows = ["| store | theme | palette (hex) | fonts | hero | section order (first 8) | products / prices | effects |", "|---|---|---|---|---|---|---|---|"]
    for s in ss:
        a, p, th = s.get("analysis") or {}, s.get("products") or {}, s.get("theme") or {}
        roles = a.get("palette_roles") or {}
        pal = ", ".join(f"{k} {v}" for k, v in roles.items()) or ", ".join(x["hex"] for x in s.get("palette", [])[:5])
        price = (f"{p.get('count_note')} products, median {p.get('price_median')} {s.get('currency') or ''}, "
                 f"{int((p.get('compare_at_share') or 0) * 100)}% show a compare-at price") if p else "products.json not readable"
        eff = sorted(set((s.get("effects") or []) + (a.get("interactive_effects") or [])))
        rows.append(f"| [{s['domain']}]({s['url']}) | {th.get('schema_name') or th.get('name') or '?'} | {pal} | "
                    f"{', '.join(s.get('fonts', [])[:3]) or '?'} | {a.get('hero_type') or '?'} | {' > '.join(s.get('sections', [])[:8])} | "
                    f"{price}; {str(a.get('price_display') or '')[:80]} | {', '.join(eff[:8])} |")
    rows.append("\nPhoto style per store: " + " | ".join(f"{s['domain']}: {(s.get('analysis') or {}).get('photo_style') or '?'}" for s in ss))
    return "\n".join(r.replace("\n", " ") if r.startswith("|") else r for r in rows)


def build_categories(st):
    out = [head("Website look by store category", st),
           "Each category: a style recipe (patterns learned from the real stores, never a copy of one store), then the real stores "
           "it is based on (read from their public homepage, theme CSS and /products.json) and Theme Store themes made for it.\n"]
    recipes = "\n".join(filter(None, (part(f"cats-{i}.md") for i in range(0, len(S.CATEGORIES), 2))))
    secs = {}
    for m in re.finditer(r"(?ms)^##\s+(.+?)\n(.*?)(?=^##\s|\Z)", recipes):
        secs[m.group(1).strip().lower()] = m.group(2).strip()
    for cid, label, *_ in S.CATEGORIES:
        ss = [s for s in stores() if cid in (s.get("categories") or [])]
        th = [x for n in all_notes(1) if n.get("kind") == "themes" and n.get("category") == cid for x in n["themes"]]
        rec = secs.get(label.lower()) or next((v for k, v in secs.items() if label.split(" ")[0].lower() in k), None)
        out.append(f"## {label}\n")
        out.append("### Style recipe\n" + (rec or ("No written recipe (assembly didn't reach it). Patterns from the stores below:\n" +
                   "\n".join(f"- {s['domain']}: " + "; ".join((s.get("analysis") or {}).get("patterns_to_learn") or []) for s in ss)
                   if ss else "No sourced data found.")))
        out.append(f"### Example stores ({len(ss)}) [OBSERVED]\n" + store_table(ss))
        out.append("### Theme Store themes made for this category\n" + ("\n".join(
            f"- [{x.get('name')}]({x['url']}): {x.get('why') or ''}" + (f" Features: {', '.join(x.get('features') or [])}." if x.get("features") else "")
            for x in th) if th else "No sourced data found."))
    return "\n\n".join(out) + "\n"


def build_conversion(st):
    notes = all_notes(2)
    body = "\n\n".join(filter(None, (part("conv-0.md"), part("conv-1.md"))))
    if not body:
        body = "\n\n".join(f"## {label}\n{raw_findings([n for n in notes if n.get('sub') == sid])}" for sid, label, _ in S.SUBTOPICS)
    cnt = {t: sum(n.get("tag") == t for n in notes) for t in TAGS}
    return (head("Conversion checklist", st) + f"\nSources: Baymard Institute, Nielsen Norman Group, CXL and Shopify's blog/help center "
            f"(public articles only). {len(notes)} findings: PROVEN {cnt['PROVEN']}, EXPERT {cnt['EXPERT']}, OPINION {cnt['OPINION']}.\n\n"
            + body + "\n")


def build_higgsfield(st):
    names = hf_lists()
    out = [head("Higgsfield guide", st)]
    out.append(part("hf-0.md") or ("## Findings (raw, the write-up didn't finish)\n" + raw_findings(all_notes(3))))
    lists = []
    for k, title in (("page_presets", "Preset / camera names found on Higgsfield's own pages"), ("video_presets", "Preset names shown in creators' tutorials"),
                     ("mixed-media-presets", "Mixed-media presets (from higgsfield.ai's preset sitemap)"), ("effects", "Effects (from higgsfield.ai's effects sitemap)"),
                     ("apps", "Apps (from higgsfield.ai's apps sitemap)")):
        v = names.get(k) or {}
        if v:
            lists.append(f"### {title} ({len(v)})\n" + ", ".join(f"[{nm}]({u})" for nm, u in sorted(v.items())[:200]))
    out.append("## Every real name we found\nNames are exactly as they appear on Higgsfield's pages/URLs or on screen in the tutorials.\n\n"
               + ("\n\n".join(lists) or "No sourced data found."))
    ps = (rjson(f"{PARTS}/prompts-0.json", []) or []) + (rjson(f"{PARTS}/prompts-1.json", []) or [])
    lib = [f"## Prompt library ({len(ps)} prompts)\nEach prompt: subject, action, camera move, lens, light, negatives. 'based on' says "
           "whether it follows a sourced prompt/rule or is a template built from the sourced rules."]
    for pt in dict.fromkeys(p["product_type"] for p in ps):
        lib.append(f"### {pt}")
        for p in [p for p in ps if p["product_type"] == pt]:
            lib.append(f"**{p['shot_type']}** (model: {p.get('model') or 'any'})\n- Subject: {p['subject']}\n- Action: {p['action']}\n"
                       f"- Camera move: {p['camera_move']}\n- Lens: {p['lens']}\n- Light: {p['light']}\n- Negatives: {p['negatives']}\n"
                       f"- Prompt: `{p['full_prompt']}`\n- Based on: {p.get('based_on') or 'template built from the sourced rules'}\n")
    if not ps:
        src = names.get("prompts") or []
        lib.append("The prompt write-up didn't finish. Prompts collected from sources:\n" + ("\n".join(
            f"- `{p['prompt']}` ([source]({p['source_url']}))" for p in src[:60]) or "No sourced data found."))
    out.append("\n\n".join(lib))
    return "\n\n".join(out) + "\n"


def build_ads(st):
    A = ads()
    out = [head("Shot-by-shot ad breakdowns", st),
           f"{len(A)} real product ads broken down (Gemini watched each video; shot times measured from the start of each ad). "
           "Tag on the result claim: PROVEN only when the people who ran the ad give the number; 'why it works' is the speaker's view "
           "(EXPERT) or Gemini's reading (OPINION). Hooks that lean on a discount are flagged and should not be reused as hooks.\n"]
    for i, n in enumerate(sorted(A, key=lambda n: (str(n["ad"].get("category") or "zz").lower())), 1):
        a = n["ad"]
        hk = a.get("hook_0_3s") or {}
        hk = hk if isinstance(hk, dict) else {"visual": hk}
        out.append(f"## {i}. {a.get('brand') or 'Unnamed brand'}: {a.get('product') or ''} ({a.get('category') or '?'})\n"
                   f"- Link: [{n.get('source_title') or 'video'}]({n['source_url']}){' (round 1)' if n.get('round') == 1 else ''}\n"
                   f"- Length: {a.get('length_s')} s | Platform: {a.get('platform') or '?'} | Structure: {a.get('structure') or '?'}\n"
                   f"- Hook (0-3 s): {hk.get('visual') or '?'}; audio: {hk.get('audio') or '?'}; text: {hk.get('text_on_screen') or 'none'}"
                   + (" **(relies on a discount: don't reuse as a hook)**" if a.get("hook_uses_discount") or PROMO.search(json.dumps(hk)) else "")
                   + f"\n- Result claim: {a.get('result_claim') or 'none given'} [{n.get('tag', 'OPINION')}]({n['source_url']})")
        rows = ["| # | time | length | shot | transition in | text on screen |", "|---|---|---|---|---|---|"]
        for j, s in enumerate(a["shots"], 1):
            tx = s.get("text_on_screen") or ""
            rows.append(f"| {j} | {s['start_s']}-{s['end_s']} s | {round(s['end_s'] - s['start_s'], 1)} s | {str(s.get('shot') or '').replace('|', '/')} | "
                        f"{s.get('transition_in') or ''} | {str(tx).replace('|', '/')}" + (f" ({s.get('text_size')}, {s.get('text_position')})" if tx and s.get("text_size") else "") + " |")
        ec = a.get("end_card") or {}
        out.append("\n".join(rows) + f"\n\n- Transitions: {a.get('transitions') or 'see table'}\n- Captions: {a.get('captions') or '?'}\n"
                   f"- Sound: {a.get('sound') or '?'}\n- End card: {ec.get('content') or 'none'}" + (f" ({ec.get('length_s')} s)" if ec.get("length_s") else "")
                   + f"\n- Why it works: {a.get('why_it_works') or '?'} [{n.get('why_tag', 'OPINION')}]({n['source_url']})\n")
    if len(A) < 30:
        out.append(f"\n**Only {len(A)} of the 30 target ads could be broken down** (see REPORT.md for why).")
    return "\n".join(out) + "\n"


def build_edit(st):
    rows, _ = ad_stats()
    body = part("edit-0.md") or ("## Sourced findings (raw, the write-up didn't finish)\n" + raw_findings(all_notes(5)))
    return (head("Edit rules", st) + "\n" + body + "\n\n## Measured on our ad sample\n" +
            (stats_md(rows) if rows else "No ads were broken down, so nothing could be measured.") + "\n")


def summary():
    st = rjson(STATE, {}) or {}
    q = rjson(QUEUE, {"tasks": []})
    notes = all_notes()
    tag = lambda ns: {t: sum(n.get("tag") == t for n in ns) for t in TAGS}
    names = hf_lists()
    ps = (rjson(f"{PARTS}/prompts-0.json", []) or []) + (rjson(f"{PARTS}/prompts-1.json", []) or [])
    return {"stores_per_category": {c[0]: cat_count(c[0]) for c in S.CATEGORIES}, "stores_total": len(stores()),
            "stores_failed": {d: w for d, w in (st.get("store_tried") or {}).items() if w != "analysed"},
            "conversion_findings_by_topic": {s[0]: sum(n.get("sub") == s[0] for n in all_notes(2)) for s in S.SUBTOPICS},
            "conversion_tags": tag(all_notes(2)), "higgsfield_findings": len(all_notes(3)), "higgsfield_tags": tag(all_notes(3)),
            "higgsfield_names": {k: len(v) for k, v in names.items()}, "prompts_written": len(ps), "ads_broken_down": len(ads()),
            "ads_from_round1": sum(n.get("round") == 1 for n in ads()), "edit_findings": len(all_notes(5)),
            "all_tags": tag([n for n in notes if n.get("finding")]), "blocked_sites": st.get("blocked", {}),
            "gemini_calls": st.get("calls", {}), "tavily_searches": st.get("tavily", {}),
            "tasks": {s: sum(t["status"] == s for t in q["tasks"]) for s in ("done", "todo", "failed", "skipped")},
            "links_removed_by_check": st.get("links_removed")}


def build_report(st):
    s = summary()
    rep = part("report-0.md") or (
        "# Growth Architect study, round 2: report (automatic version, the written report didn't finish)\n\n"
        + "\n".join(f"- {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in s.items() if k not in ("blocked_sites", "stores_failed")))
    extra = ["\n## Numbers (from the study's own files)",
             f"- Stores analysed: {s['stores_total']} ({', '.join(f'{k} {v}' for k, v in s['stores_per_category'].items())})",
             f"- Conversion findings: {sum(s['conversion_findings_by_topic'].values())} ({s['conversion_tags']})",
             f"- Higgsfield findings: {s['higgsfield_findings']}, names found: {s['higgsfield_names']}, prompts: {s['prompts_written']}",
             f"- Ads broken down: {s['ads_broken_down']} ({s['ads_from_round1']} re-used from round 1)",
             f"- Gemini calls: {s['gemini_calls']} | Tavily searches: {s['tavily_searches']}",
             f"- Links removed by the final link check: {s['links_removed_by_check'] or 0}"]
    if s["blocked_sites"]:
        extra.append("\n## Sites that refused this server (logged once, never retried)\n" + "\n".join(f"- {h}: {w}" for h, w in s["blocked_sites"].items()))
    if s["stores_failed"]:
        extra.append("\n## Store candidates that didn't count\n" + "\n".join(f"- {d}: {w}" for d, w in list(s["stores_failed"].items())[:80]))
    return rep.rstrip() + "\n" + "\n".join(extra) + "\n"


def build_references(st):
    rows = {}
    try:
        for line in open(SOURCES, encoding="utf-8"):
            try:
                s = json.loads(line)
            except Exception:
                continue
            if s.get("off_topic"):
                continue
            k = lnorm(s["url"])
            rows.setdefault(k, s)
    except FileNotFoundError:
        pass
    out = [head("References", st), "Every link below was opened by the study (page fetched, store read, video watched by Gemini) "
           "or, for round-1 items, by round 1.\n"]
    for gap in range(1, 6):
        g = [s for s in rows.values() if s.get("gap") == gap]
        if gap == 3:
            g += [{"url": n["source_url"], "title": n.get("source_title")} for n in all_notes(3) if n.get("round") == 1]
        if gap == 4:
            g += [{"url": n["source_url"], "title": n.get("source_title")} for n in ads() if n.get("round") == 1]
        if gap == 2:
            g += [{"url": n["source_url"], "title": n.get("source_title")} for n in all_notes(2) if n.get("round") == 1]
        uniq = {}
        for s in g:
            uniq.setdefault(lnorm(s["url"]), s)
        if uniq:
            out.append(f"## {GAP_NAMES[gap]} ({len(uniq)})\n" + "\n".join(f"- [{(s.get('title') or host(s['url']))[:100]}]({s['url']})" for s in uniq.values()))
    return "\n\n".join(out) + "\n"


MDLINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
BARE = re.compile(r"(?<![(\[])\bhttps?://[^\s)>\]|`]+")


def link_check(text):
    """Remove every link that never appeared in a fetched page or search result, and every placeholder link."""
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
    text = MDLINK.sub(md, text)
    text = BARE.sub(bare, text)
    return text, removed[0]


def build_final(st):
    os.makedirs(R, exist_ok=True)
    files = {"category-styles.md": build_categories(st), "conversion-checklist.md": build_conversion(st),
             "higgsfield-guide.md": build_higgsfield(st), "ad-breakdowns.md": build_ads(st), "edit-rules.md": build_edit(st),
             "references.md": build_references(st)}
    total = 0
    for name, text in files.items():
        text, n = link_check(text)
        total += n
        files[name] = text
    st["links_removed"] = total
    wjson(STATE, st)
    rep, n = link_check(build_report(st))
    files["REPORT.md"] = rep
    st["links_removed"] = total + n
    for name, text in files.items():
        tmp = f"{R}/{name}.tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        os.replace(tmp, f"{R}/{name}")
    with zipfile.ZipFile(ZIP + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for name in OUTPUTS:
            z.write(f"{R}/{name}", f"round2/{name}")
    os.replace(ZIP + ".tmp", ZIP)
    return total


# ---------------- status ----------------
def write_status(q, st, force=False, quiet=False):
    last = st.get("last_status")
    if not force and last and now() - datetime.datetime.fromisoformat(last) < datetime.timedelta(hours=6):
        return False
    start, rend, end = window(st)
    tasks = q["tasks"]
    phase = "research" if now() < rend else ("assembly" if now() < end else "finished")
    lines = [f"# Growth study round 2: status ({fmt(now())} Toronto)", "",
             f"- Phase: **{phase}** | started {fmt(start)} | research stops {fmt(rend)} | outputs final by {fmt(end)}",
             f"- Gemini calls ({KEYID} key, cap {DAILY_CAP}/quota day): " + ", ".join(f"{k.split()[-1]}: {v}" for k, v in sorted(st["calls"].items())) +
             f" | per gap: {st.get('gap_calls', {})}",
             f"- Tavily searches (cap {S.TAVILY_PER_DAY}/day): " + (", ".join(f"{d}: {n}" for d, n in sorted(st["tavily"].items())) or "0"),
             f"- YouTube API units: {st.get('yt_units') or 0}",
             f"- Backing off until {st['backoff_until'][:16]}" if st.get("backoff_until", "") > now().isoformat() else "- Rate limits: none active",
             "", "## Per gap", "| gap | done | left | skipped | failed | progress |", "|---|---|---|---|---|---|"]
    prog = {1: ", ".join(f"{c[0]} {cat_count(c[0])}/{S.STORES_PER_CATEGORY}" for c in S.CATEGORIES),
            2: ", ".join(f"{s[0]} {sum(n.get('sub') == s[0] for n in all_notes(2))}" for s in S.SUBTOPICS) + " findings",
            3: f"{len(all_notes(3))} findings, {sum(1 for w in rjson(f'{WORK}/watched.json', []) or [] if w.get('mode') == 'hf')} videos, "
               f"names {({k: len(v) for k, v in hf_lists().items()})}",
            4: f"{len(ads())}/30 ads broken down", 5: f"{len(all_notes(5))} findings + stats from {len(ads())} ads"}
    for g in range(1, 6):
        ts = [t for t in tasks if t["gap"] == g]
        c = lambda s: sum(t["status"] == s for t in ts)
        lines.append(f"| {g}. {GAP_NAMES[g]} | {c('done')} | {c('todo') + c('running')} | {c('skipped')} | {c('failed')} | {prog[g]} |")
    done_t = sorted(t["done_at"] for t in tasks if t.get("done_at"))
    left = [t for t in tasks if t["status"] == "todo"]
    rate = len([d for d in done_t if d >= (now() - datetime.timedelta(hours=6)).isoformat()[:16]]) / 6
    eta = (now() + datetime.timedelta(hours=len(left) / rate)) if rate else None
    lines += ["", f"- ETA for the {len(left)} tasks left at the last 6 h pace: " + (fmt(eta) if eta else "unknown yet") +
              (" (after the research stop: lowest-priority tasks will be dropped)" if eta and eta > rend else ""),
              "", f"## Blocked sites ({len(st['blocked'])})"] + ([f"- {h}: {w}" for h, w in list(st["blocked"].items())[-20:]] or ["- none"])
    lines += ["", "## Recent errors"] + ([f"- {e}" for e in st["errors"][-10:]] or ["- none"])
    lines += ["", "## Recent searches"] + ([f"- {s}" for s in st.get("searches", [])[-8:]] or ["- none"])
    open(STATUS, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    if not quiet:
        st["last_status"] = now().isoformat()
        logline(f"STATUS {phase}: {sum(t['status'] == 'done' for t in tasks)}/{len(tasks)} tasks, {len(stores())} stores, "
                f"{len(ads())} ads, {used_today(st)} Gemini calls today")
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
        did, used, allowed = research_chunk(q, st)
        if not did:
            did = [f"nothing ready ({used_today(st)}/{DAILY_CAP} Gemini calls today"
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
        print("Round 2 has not been started yet (no ~/growth-research/round2/state.json).")
        return
    q, st = load()
    write_status(q, st, force=True, quiet=True)
    print(open(STATUS, encoding="utf-8").read())


def stoptime():
    st = rjson(STATE) or {}
    if st.get("started"):
        print(fmt(window(st)[2]))


if __name__ == "__main__":
    {"init": init, "chunk": chunk, "finish": finish, "status": status, "stoptime": stoptime}[sys.argv[1] if len(sys.argv) > 1 else "chunk"]()
