"""Growth Architect RESEARCH STUDY, ROUND 4 (48 hours, free Gemini only, zero Claude).

Goal: how to build Shopify store websites that look high quality, are easy to navigate, convert well and do NOT look AI-made.
The output becomes the standards Growth Architect's website builder follows for every store and product type.
Gaps: (1) what real builders, designers and AI-assisted builders do -> human-builders.md + website-rules.md, (2) avoiding AI slop
-> anti-slop.md, (3) colour, honest about evidence -> colour.md, (4) all 14 store-type recipes with 6 real on-category stores each
-> category-recipes.md, (5) product page layout per product type -> product-pages.md, (6) navigation and finding products ->
navigation.md, (7) speed and mobile -> speed.md. Plus REPORT.md and status.md, zipped to ~/growth-research/round4.zip.

  study4.py init | chunk | finish | status | stoptime     (cron runs `chunk` every 20 minutes; see run_study4.sh)

Same rules as round 3 (built in):
- Free Gemini only, per-key daily cap, max 3 calls a chunk, 429/outage back-off, quota day resets 3 AM Toronto. Research spends
  no Gemini calls on the write-up's quota day; the write-up (hours 36-48) retries every job and code-built files always exist.
- Tavily max 15 a day. robots.txt respected. 1 request per 5 seconds per site. Sites that refuse us are never retried.
- Tags set by code from the evidence source: PROVEN (big studies, A/B data, platform data and standards: Baymard, NN/g, web.dev,
  W3C, Shopify's own docs), EXPERT (named practitioners; anything from YouTube is EXPERT at most), OBSERVED (what this study
  saw or measured on live stores itself), OPINION (the rest).
- A store only counts for a category when its OWN products match that category (code check on products.json / product sitemap).
- The final link check removes every link the study never fetched or saw in a fetched page / search result.
"""
import datetime, html, html.parser, json, os, re, shutil, statistics, subprocess, sys, tempfile, time, urllib.error
import urllib.parse, urllib.request, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gemini"))
sys.path.insert(0, HERE)
import gemini as G     # noqa: E402
import sources as S    # noqa: E402

TZ = ZoneInfo("America/Toronto")
R2 = os.path.expanduser(os.environ.get("STUDY2_DIR", "~/growth-research/round2"))
R = os.path.expanduser(os.environ.get("STUDY4_DIR", "~/growth-research/round4"))
QUEUE, STATE, STATUS, SOURCES = f"{R}/queue.json", f"{R}/state.json", f"{R}/status.md", f"{R}/sources.jsonl"
NOTES, WORK = f"{R}/notes", f"{R}/work"
PARTS, BACKUP, PENDING, SCREENS = f"{WORK}/parts", f"{WORK}/backup", f"{WORK}/stores", f"{WORK}/screens"
SEEN = f"{WORK}/seen_urls.txt"
LOG = os.path.expanduser("~/logs/study4.log")
OUTPUTS = ["REPORT.md", "website-rules.md", "anti-slop.md", "colour.md", "category-recipes.md", "product-pages.md", "navigation.md",
           "speed.md", "human-builders.md", "status.md"]
ZIP = os.path.join(os.path.dirname(R), "round4.zip")

HOURS, RESEARCH_HOURS = float(os.environ.get("STUDY4_HOURS", "48")), float(os.environ.get("STUDY4_RESEARCH_HOURS", "36"))
RESEARCH_KEY = os.environ.get("STUDY_KEY_KIND", "shared") == "research"
KEYID = "research" if RESEARCH_KEY else "shared"
DAILY_CAP = int(os.environ.get("STUDY4_DAILY_CAP") or ("150" if RESEARCH_KEY else "75"))
MAX_CALLS = 3
CHUNK_SECONDS = 14 * 60
UA = "Mozilla/5.0 (compatible; GrowthArchitectResearch/4.0; public research, 1 req/5s; +https://github.com/omarjaradat2006-sudo/agent-hq)"
UA_TOKEN = "growtharchitectresearch"
SOCIAL = re.compile(r"(^|\.)(tiktok|facebook|instagram|linkedin|x|twitter|reddit|pinterest|youtube|youtu|quora)\.(com|be)$")
SOCIAL_OK = ("ads.tiktok.com", "business.tiktok.com", "support.tiktok.com", "newsroom.tiktok.com")
PROMO = re.compile(r"(\b\d{1,2}\s?%\s?off\b|\bsale\b|\bdiscount|\bbogo\b|buy one,? get|free gift|coupon|promo code|use code|\bcode [A-Z0-9]{3,}"
                   r"|save \$?\d+|black friday|cyber monday|limited[- ]time (offer|deal)|clearance|\bdeals?\b|% off)", re.I)
PLACEHOLDER = re.compile(r"(example\.(com|org)|verified\.com|yourstore|your-store|placeholder|domain\.com|website\.com|link\.com|url\.com)", re.I)
TAGS = ("PROVEN", "EXPERT", "OPINION", "OBSERVED")
T0 = time.time()
WEIGHTS = {1: 40, 2: 15, 3: 12, 4: 70, 5: 18, 6: 15, 7: 12}       # expected Gemini calls per gap: the scheduler keeps gaps in step
GAP_NAMES = {1: "Human builders + website rules", 2: "Avoiding AI slop", 3: "Colour", 4: "Store-type recipes", 5: "Product pages",
             6: "Navigation + finding products", 7: "Speed + mobile"}
MODE_GAP = {"builder": 1, "design": 1, "ai-build": 1, "slop": 2, "colour": 3, "pdp": 5, "nav": 6, "speed": 7, "mobile": 7}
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
    print(f"{time.strftime('%F %T')} study4: {m}", flush=True)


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


def web_search(st, q, n=8, free=False):
    """Tavily first while the study is under 15 a day (free=True skips it), then Mojeek/Bing.
    DuckDuckGo is skipped: it blocks the server."""
    res, used = [], "none"
    if not free and os.environ.get("TAVILY_API_KEY") and tavily_today(st) < S.TAVILY_PER_DAY:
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
    if key and st["yt_units"].get(qday(), 0) + 101 <= S.YT_UNITS_PER_DAY:      # the key is shared: stay under this study's daily share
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

def transcript(vid):
    """English captions through yt-dlp, where YouTube serves them (free, no Gemini). '' if none or YouTube blocks the server."""
    yd = shutil.which("yt-dlp") or os.path.expanduser("~/bounce-venv/bin/yt-dlp")
    if not os.path.exists(yd):
        return ""
    with tempfile.TemporaryDirectory() as tmp:
        try:
            subprocess.run([yd, "-q", "--no-warnings", "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,en",
                            "--sub-format", "vtt", "-o", os.path.join(tmp, "%(id)s.%(ext)s"), f"https://www.youtube.com/watch?v={vid}"],
                           capture_output=True, text=True, timeout=150)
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
            lines.append(ln); last = ln
        return re.sub(r"\s+", " ", " ".join(dict.fromkeys(lines)))


# ---------------- queue + state ----------------
def T(id, gap, kind, priority=1, **kw):
    return {"id": id, "gap": gap, "kind": kind, "priority": priority, "status": "todo", "attempts": 0, **kw}


def seed_tasks():
    out = []
    for site in S.SITES:
        out.append(T(f"idx-{slug(site['host'])}", 1, "site_index", 0, site=site["host"]))
    out.append(T("read-plan", 1, "read_plan", 0, after=[f"idx-{slug(s['host'])}" for s in S.SITES]))
    for i, (mode, urls) in enumerate(S.SEED_READS):
        out.append(T(f"g{MODE_GAP[mode]}-seed-{i + 1}", MODE_GAP[mode], "read", 1, urls=urls, mode=mode))
    for mode, qq in S.SEARCHES:
        out.append(T(f"g{MODE_GAP[mode]}-search-{slug(qq)}", MODE_GAP[mode], "search", 0, q=qq, mode=mode, take=2))
    for mode, qq, take in S.YT:
        out.append(T(f"g{MODE_GAP[mode]}-yt-{slug(qq)}", MODE_GAP[mode], "yt_search", 0, q=qq, mode=mode, take=take,
                     api_first=mode in ("builder", "ai-build")))
    for cid, label, kws, cands, dq in S.CATEGORIES:
        out.append(T(f"g4-discover-{cid}", 4, "discover", 0, cat=cid, q=dq))
        for i in range(1, 6):
            out.append(T(f"g4-store-{cid}-{i}", 4, "store", 1, cat=cid, after=[f"g4-discover-{cid}"]))
    return out


def fresh_state():
    return {"started": now().isoformat(timespec="seconds"), "calls": {}, "gap_calls": {}, "tavily": {}, "yt_units": {},
            "errors": [], "blocked": {}, "unreachable": {}, "chunks": 0, "assembly": {}, "imported": {}, "searches": [],
            "cands": {}, "store_tried": {}, "psi_key": None}


def init():
    for d in (R, NOTES, WORK, PARTS, BACKUP, PENDING, SCREENS, os.path.dirname(LOG)):
        os.makedirs(d, exist_ok=True)
    st = rjson(STATE) or fresh_state()
    q = rjson(QUEUE)
    if q and q.get("tasks"):
        say(f"queue already exists ({len(q['tasks'])} tasks): resuming")
        wjson(STATE, st)
        return q
    q = {"created": now().isoformat(), "tasks": seed_tasks()}
    st["imported"] = import_round2(st)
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
    """kind = 'video' (learned from YouTube: EXPERT at most), 'observed' (this study saw/measured it itself) or 'page' (a web page:
    PROVEN only for its OWN numbers on a big-study / platform / standards host, or a named source's own test with a method;
    a page repeating someone else's number is EXPERT at most)."""
    nums = re.search(r"\d", str(n.get("numbers") or ""))
    if kind == "observed":
        return "OBSERVED"
    if kind == "video":
        return "EXPERT" if named(n.get("who")) else "OPINION"
    h = host(n.get("source_url"))
    cited = str(n.get("cited_source") or "")
    stem = h.split(".")[-2] if "." in h else h
    cites_other = named(cited) and stem not in cited.lower().replace(" ", "") and str(n.get("who") or "").lower() not in cited.lower()
    own_test = n.get("first_party") is True and named(n.get("who")) and re.search(
        r"\btest|experiment|a/b|study|survey|participants|users|sessions|sample|benchmark|measured|tracked|analy[sz]|dataset|data from",
        str(n.get("method") or ""), re.I)
    if nums and not cites_other and (host_in(h, S.PROVEN_HOSTS) or own_test):
        return "PROVEN"
    return "EXPERT" if named(n.get("who")) or host_in(h, S.PROVEN_HOSTS) else "OPINION"


# ---------------- store categories: a store only counts where its OWN products fit ----------------
_KW_RX = {}


def kw_hits(cid, text):
    if cid not in _KW_RX:
        _KW_RX[cid] = [re.compile(r"(?<![a-z])" + re.escape(k) + r"(e?s)?(?![a-z])") for k in CATS[cid][2]]
    t = " " + str(text or "").lower().replace("_", " ") + " "
    return sum(1 for rx in _KW_RX[cid] if rx.search(t))


def store_categories(rec):
    """{category: reason} for every category this store's real products qualify it for (empty = it counts nowhere).
    Product categories: >= 40% of its products (and >= 3) match the category's product words, a product counting only for the
    categories where it matches most (a dog toy is a pet product, not a kids' toy). Positioning types (luxury, budget, single,
    big) also need the store to be a real product store, i.e. qualify for at least one product category."""
    prods = rec.get("prods") or []
    if not prods:
        return {}
    n, counts = len(prods), {c: 0 for c in S.PRODUCT_CATS}
    for p in prods:
        hits = {c: kw_hits(c, p["t"]) for c in S.PRODUCT_CATS}
        top = max(hits.values())
        if top:
            for c, h in hits.items():
                if h == top:
                    counts[c] += 1
    out = {}
    for c in sorted(counts, key=lambda c: -counts[c]):
        k = counts[c]
        ok = (k >= S.MATCH_MIN and k / n >= S.MATCH_SHARE) if n >= 3 else (k == n)
        if ok and len(out) < 2:
            out[c] = f"{k} of {n} products are {CATS[c][1].lower()} items ({round(100 * k / n)}%)"
    if not out:
        return {}
    total = rec.get("product_count") or n
    prices = [p["p"] for p in prods if isinstance(p.get("p"), (int, float)) and p["p"] > 0]
    cur = rec.get("currency")
    if prices and cur in S.PRICE_CURRENCIES:
        med = statistics.median(prices)
        if med >= S.LUXURY_MEDIAN:
            out["luxury"] = f"median product price {round(med)} {cur or ''}".strip()
        if med <= S.BUDGET_MEDIAN:
            out["budget"] = f"median product price {round(med, 2)} {cur or ''}".strip()
    if 1 <= total <= S.SINGLE_MAX_PRODUCTS:
        out["single"] = f"{total} product(s) in the whole store"
    if total >= S.BIG_MIN_PRODUCTS:
        out["big"] = f"{total}+ products" if rec.get("product_count_capped") else f"{total} products"
    return out


# ---------------- round 2 import (its conversion findings, its stores as candidates, its skip list) ----------------
R2_SUB = {"reviews": (5, "reviews"), "trust": (5, "trust"), "shipping": (5, "shipping-returns"), "bundles": (5, "bundles-upsells"),
          "pdp": (5, "other"), "checkout": (5, "checkout"), "speed": (7, "other")}
R2_CAT = {"fashion": "fashion", "beauty": "beauty", "supplements": "supplements", "tech": "tech", "home": "home", "sports": "sports",
          "jewelry": "jewelry", "food": "food", "kids": "kids", "pets": "pets", "luxury": "luxury", "budget": "budget", "single": "single",
          "big": "big"}


def import_round2(st):
    got = {"findings": 0, "store_candidates": 0, "skip_urls": 0}
    skip = set()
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
            if n.get("domain") and n.get("analysis"):            # a round-2 store: only a CANDIDATE, re-checked by code
                for c in n.get("categories") or []:
                    c = R2_CAT.get(c)
                    if c and n["domain"] not in st["cands"].setdefault(c, []):
                        st["cands"][c].append(n["domain"]); got["store_candidates"] += 1
                continue
            sub = str(n.get("sub") or "")
            if n.get("gap") == 2 and sub in R2_SUB and n.get("finding"):
                gap, s4 = R2_SUB[sub]
                kind = "video" if yt_id(n["source_url"]) else "page"
                m = {k: n.get(k) for k in ("finding", "detail", "numbers", "method", "who", "first_party", "cited_source", "source_url",
                                           "source_title")}
                save_note(gap, s4, {**m, "applies_to": ["all"], "via": "round 2", "round": 2, "tag": tag_for(m, kind)})
                got["findings"] += 1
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
                    n["_path"] = os.path.join(r, f)
                    out.append(n)
    return out


def findings(gap=None, subs=None):
    return [n for n in all_notes(gap) if n.get("finding") and (not subs or n.get("sub") in subs)]


def stores():
    by = {}
    for n in all_notes(4):
        if n.get("domain") and n.get("analysis"):
            by[n["domain"]] = n
    return list(by.values())


def cat_stores(cat):
    ss = [s for s in stores() if cat in (s.get("categories") or {})]
    return sorted(ss, key=lambda s: s.get("collected", ""))


def cat_count(cat):
    return len(cat_stores(cat))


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
    """True during research on the quota day the write-up runs in: research then only does free fetching, so the write-up gets
    that whole day's Gemini quota."""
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
            time.sleep(40 if (heavy or self.heavy) else 15)     # video/image calls are big: stay under the per-minute token limit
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


SYSTEM = ("You are a meticulous research assistant for Growth Architect (an AI that builds Shopify store websites). Report ONLY what "
          "the given page, video, transcript, screenshot or data actually shows. Never invent numbers, names, quotes, stats, hex codes "
          "or links. If unsure, leave it out.")
FINDING = ('{"page": 1, "finding": "one concrete, repeatable rule someone can act on (not a vague tip)", "detail": "how / context", '
           '"numbers": "exact figures from the source (px, pt, %, ms, ratios, counts) or null", "method": "how the source got it: own '
           'test of N sites, A/B test, usability study with N users, survey of N people, platform data, official standard... or null if '
           'it is just an opinion", "who": "named author or organisation that ran it or said it, or null", "first_party": true if THIS '
           'source\'s own authors/organisation ran the test or own the data, false if they repeat someone else, "cited_source": "who '
           'they cite, or null", "applies_to": ["store types it is about, from: ' + ", ".join(CATS) + ', all"]')
SUBS = {"builder": ["process", "grid", "spacing", "type", "hierarchy", "navigation", "mobile", "images", "copy", "cta", "sections", "other"],
        "ai-build": ["ai-prompts", "ai-steps", "ai-mistakes", "ai-fixes", "other"],
        "slop": ["never-do", "premium", "other"],
        "colour": ["proven", "myth", "convention", "checkout-trust", "contrast", "other"],
        "pdp": ["above-fold", "gallery", "variants", "size-guide", "reviews", "trust", "shipping-returns", "bundles-upsells", "sticky-atc",
                "description", "other"],
        "nav": ["small-catalog", "big-catalog", "menu", "search", "filters", "collection-page", "mobile-menu", "other"],
        "speed": ["vitals-targets", "images", "apps-scripts", "theme", "fonts", "mobile", "tap-targets", "other"]}
SUBS["design"], SUBS["mobile"] = SUBS["builder"], SUBS["speed"]
TOPIC_ASK = {
    "builder": "how experienced Shopify builders, designers, developers and CRO experts plan and build a store: process, layout grids, "
               "spacing, type sizes, hierarchy, navigation, mobile first, images, copy, calls to action, section order",
    "design": "how top web designers plan a site: layout grids, spacing scales, type sizes and scales, line length, hierarchy, "
              "alignment, navigation, mobile first",
    "ai-build": "building a Shopify store or website WITH AI (Claude, ChatGPT, Shopify Magic/Sidekick, AI builders): the exact prompts "
                "and steps used, what worked, and where the AI went wrong (looked generic, broke the theme, bad copy, made-up content) "
                "and how they fixed it",
    "slop": "what makes a website look AI-generated or template-cheap (generic gradients, purple/blue glow, stock icons, emoji "
            "bullets, vague hero copy, fake reviews, too many effects, everything centred, identical card grids) versus what makes a "
            "site feel premium and human (real product photos, specific copy, restraint, consistent spacing, one clear call to action)",
    "colour": "colour on store websites and what is actually PROVEN (contrast and readability, one consistent button colour, brand "
              "and category conventions, colour and trust in checkout) versus popular MYTHS (e.g. 'red makes people buy', 'the green "
              "button won'); mark which is which",
    "pdp": "product page layout: what goes above the fold, gallery, variant pickers, size guides, reviews placement, trust signals, "
           "shipping and returns info, bundles and upsells, sticky add to cart, description; per product type where the source says",
    "nav": "store navigation and finding products: menus for small vs big catalogs, mega menus, search, filters, sorting, collection "
           "pages, mobile menu",
    "speed": "store speed: what slows Shopify stores, image sizes and formats, apps and third-party scripts that hurt speed, fonts, "
             "Core Web Vitals targets (LCP, INP, CLS) and thresholds",
    "mobile": "mobile store design: tap target sizes, thumb reach, mobile menus, sticky elements, font sizes on phones, mobile speed",
}


# ---------------- rendering JavaScript pages + screenshots (headless Chromium, same robots + politeness rules) ----------------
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
    """Plain fetch first; JavaScript-only pages are rendered with headless Chromium."""
    p = read_page(st, url, minlen)
    if p:
        return p
    if "JavaScript" in st["unreachable"].get(url, "") or "HTTP 40" not in st["unreachable"].get(url, "x"):
        if host(url) not in st["blocked"]:
            p = render(st, url)
            if p and len(p["text"]) >= minlen // 2:
                return p
    return None


def screenshot(st, url, path, width=1280, height=2000):
    """A screenshot of a page get() already fetched (so robots.txt allowed it). Same 5-second spacing per site."""
    ch = chromium()
    if not ch or os.environ.get("STUDY4_NO_SHOTS") or host(url) in st["blocked"]:
        return False
    if os.path.exists(path) and os.path.getsize(path) > 20_000:
        return True
    wait_host(host(url))
    try:
        subprocess.run([ch, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                        f"--window-size={width},{height}", "--virtual-time-budget=8000", f"--user-agent={UA}", f"--screenshot={path}", url],
                       capture_output=True, timeout=75)
        return os.path.exists(path) and os.path.getsize(path) > 20_000
    except Exception:
        return False


# ---------------- GAP 4 (+2, 3, 5, 6, 7 observed): live Shopify stores ----------------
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
    out = []
    for h, k in sorted(w.items(), key=lambda x: -x[1]):
        if all(sum(abs(a - b) for a, b in zip(rgb(h), rgb(o["hex"]))) > 24 for o in out):
            out.append({"hex": h, "var": var.get(h), "weight": k})
        if len(out) >= 10:
            break
    return out


ROLE_RX = [("button_text", r"(button|btn)[\w-]*(text|label|foreground|color-text)$|on-primary$|primary-button-text$"),
           ("button", r"(^|-)(button|btn)(-background|-bg|-primary)?$|primary-button(-background)?$|colors?-button$|base-accent-1$|accent-1$"),
           ("background", r"(^|-)(background|bg)(-1|-primary|-body)?$|base-background-1$|colors?-background$|body-bg$"),
           ("text", r"(^|-)(foreground|text|body-text|text-color|body-color)(-1|-primary)?$|base-text$|colors?-(text|body)$"),
           ("accent", r"(^|-)(accent|link|brand|primary)(-color)?$")]


def css_roles(css):
    """Colour roles from the theme's own CSS variable names (first value wins, e.g. Dawn's --color-background: 255,255,255)."""
    out = {}
    for name, val in re.findall(r"--([\w-]+)\s*:\s*([^;{}]+)", css):
        h = css_hex(val)
        if not h or "gradient" in val:
            continue
        for role, rx in ROLE_RX:
            if role not in out and re.search(rx, name, re.I):
                out[role] = h
                break
    return out


def rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def contrast(a, b):
    """WCAG 2 contrast ratio of two #hex colours."""
    def lum(h):
        c = [x / 255 for x in rgb(h)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    try:
        la, lb = sorted((lum(a), lum(b)), reverse=True)
        return round((la + 0.05) / (lb + 0.05), 2)
    except Exception:
        return None


def hue_sat(h):
    r, g, b = [x / 255 for x in rgb(h)]
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == mn:
        return None, 0
    d = mx - mn
    s = d / mx
    hue = (60 * ((g - b) / d % 6) if mx == r else 60 * ((b - r) / d + 2) if mx == g else 60 * ((r - g) / d + 4))
    return round(hue), round(s, 2)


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
           ("Slick carousel", r"slick-slider|slick\.min"), ("Lenis smooth scroll", r"lenis"), ("GSAP animation", r"gsap|scrolltrigger"),
           ("AOS scroll animations", r"data-aos|aos\.js"), ("Animate-on-scroll (theme)", r"scroll-trigger|animate--slide-in|animate-on-scroll|data-animate"),
           ("3D / AR model viewer", r"model-viewer"), ("Background / hero video", r"<video[^>]*(autoplay|muted|loop)"),
           ("Parallax", r"parallax"), ("Marquee / scrolling text", r"marquee|ticker"),
           ("Sticky header", r"sticky-header|header--sticky|header-sticky|data-sticky-header|sticky_header"),
           ("Sticky add-to-cart", r"sticky-atc|sticky-add|sticky_add|sticky-cart|product-sticky|sticky-buy"),
           ("Quick add / quick view", r"quick-add|quick-view|quickview|quick_add|quick-shop"),
           ("Cart drawer", r"cart-drawer|cart_drawer|drawer--cart|side-cart|cart-flyout"), ("Predictive search", r"predictive-search"),
           ("Mega menu", r"mega-menu|megamenu"), ("Mobile menu drawer", r"menu-drawer|mobile-menu|drawer-menu|mobile-nav|nav-drawer"),
           ("Image hover swap", r"media--hover-effect|secondary-image|image--hover|hover-image|card__media--secondary|second-image"),
           ("Image zoom / lightbox", r"photoswipe|lightbox|image-zoom|media-zoom|data-zoom"), ("Countdown timer", r"countdown"),
           ("Colour swatches", r"swatch"), ("Size guide", r"size[- ]?guide|size[- ]?chart|fit guide"),
           ("Breadcrumbs", r"breadcrumb")]
APPS = [("Judge.me reviews", r"judge\.me|judgeme"), ("Yotpo reviews", r"yotpo"), ("Okendo reviews", r"okendo"), ("Loox reviews", r"loox"),
        ("Stamped reviews", r"stamped\.io"), ("Junip reviews", r"junip"), ("Klaviyo email", r"klaviyo"), ("Attentive SMS", r"attn\.tv|attentive"),
        ("Postscript SMS", r"postscript"), ("Rebuy upsells", r"rebuy"), ("Afterpay", r"afterpay"), ("Klarna", r"klarna"),
        ("Shop Pay Installments", r"shopify-payment-terms|shop-pay-installments"), ("Recharge subscriptions", r"rechargeapps|rechargepayments"),
        ("Gorgias chat", r"gorgias"), ("Tolstoy video", r"tolstoy"), ("Searchanise / Boost / Algolia search", r"searchanise|boost-pfs|boost-sd|algolia"),
        ("Hotjar", r"hotjar"), ("Google Tag Manager", r"googletagmanager"), ("Meta pixel", r"connect\.facebook\.net"), ("TikTok pixel", r"analytics\.tiktok")]
VAGUE = re.compile(r"\b(elevate|elevated|unleash|revolutioni[sz]e|transform your|unlock|seamless(ly)?|next[- ]level|game[- ]chang\w*|redefin\w*|"
                   r"empower\w*|like never before|your journey|crafted for you|experience the (future|difference|magic)|discover the (future|power|magic)|"
                   r"designed for the modern|reimagin\w*|effortless(ly)? (style|elegance)|curated for you)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000026FF\U00002700-\U000027BF\U0001F1E6-\U0001F1FF]")


def sections(raw):
    out = []
    for i in re.findall(r'id="shopify-section-([^"]+)"', raw):
        s = i.split("__", 1)[1] if "__" in i else i
        s = re.sub(r"^(template--\d+|sections--\d+)[_-]*", "", s)
        s = re.sub(r"_(?=[A-Za-z0-9]{6}$)(?=[A-Za-z0-9]*[A-Z0-9])[A-Za-z0-9]{6}$", "", s)
        s = re.sub(r"[_-]?\d{3,}[_-]?", "", s).strip("_-") or i
        if not out or out[-1] != s:
            out.append(s)
    return out[:30]


def detect(patterns, blob):
    return [name for name, rx in patterns if re.search(rx, blob, re.I)]


def mask_promo(text):
    return PROMO.sub("[promo]", text or "")


def page_measures(raw, final, text):
    """Counted by code from the page's own HTML: images, scripts, third-party hosts, header links, AI-slop markers."""
    imgs = re.findall(r"<img\b[^>]*>", raw, re.I)
    lazy = sum(1 for i in imgs if re.search(r'loading=["\']?lazy', i, re.I))
    srcset = sum(1 for i in imgs if "srcset" in i.lower())
    scripts = re.findall(r"<script\b[^>]*\bsrc=[\"']([^\"']+)", raw, re.I)
    own = host(final)
    third = sorted({host(urllib.parse.urljoin(final, s)) for s in scripts} - {own, "cdn.shopify.com", ""})
    third = [h for h in third if not h.endswith("." + own) and not h.endswith("shopify.com") and not h.endswith("shopifycdn.net")]
    hdr = re.search(r"(?is)<header\b.*?</header>", raw) or re.search(r"(?is)<nav\b.*?</nav>", raw)
    hlinks = {h for h in re.findall(r"""href=["'](/(?:collections|pages|products|blogs)[^"'#?]*)["']""", hdr.group(0))} if hdr else set()
    inline = "\n".join(re.findall(r"(?is)<style[^>]*>(.*?)</style>", raw)) + "\n".join(re.findall(r'style="([^"]*)"', raw))
    vis = text[:4000]
    return {"html_kb": round(len(raw) / 1024), "images": len(imgs), "images_lazy": lazy, "images_srcset": srcset, "scripts": len(scripts),
            "third_party_hosts": third[:40], "header_links": len(hlinks),
            "slop": {"emoji": len(EMOJI.findall(vis)), "gradients": len(re.findall(r"(linear|radial|conic)-gradient\(", inline)),
                     "vague_phrases": sorted({m.group(0).lower() for m in VAGUE.finditer(vis)})[:8],
                     "centred_text_blocks": len(re.findall(r"text-align:\s*center|text-center|center-text|text--center", raw, re.I))}}


def prods_from_json(data):
    out = []
    for p in data.get("products") or []:
        vs = p.get("variants") or []
        pr = [float(v["price"]) for v in vs if re.fullmatch(r"\d+(\.\d+)?", str(v.get("price", "")))]
        tags = p.get("tags") or []
        tags = tags if isinstance(tags, list) else str(tags).split(",")
        out.append({"t": f"{p.get('title') or ''} | {p.get('product_type') or ''} | {' '.join(str(x) for x in tags[:10])}"[:300],
                    "p": min(pr) if pr else None, "h": p.get("handle"), "img": len(p.get("images") or []), "v": len(vs)})
    return out


def prods_from_sitemap(st, domain):
    """Fallback when products.json is off: the store's product sitemap (handles + image titles), no prices."""
    g = get(st, f"https://{domain}/sitemap.xml", accept="application/xml,text/xml,*/*", maxbytes=3_000_000)
    if not g:
        return []
    subs = [html.unescape(x) for x in re.findall(r"<loc>\s*([^<]*sitemap_products[^<]*)\s*</loc>", g[2])]
    out = []
    for sm in subs[:2]:
        s = get(st, sm, accept="application/xml,text/xml,*/*", maxbytes=8_000_000)
        if not s:
            continue
        for block in re.findall(r"(?s)<url>(.*?)</url>", s[2]):
            loc = re.search(r"<loc>\s*([^<]+)", block)
            if not loc or "/products/" not in loc.group(1):
                continue
            hnd = loc.group(1).rstrip("/").split("/products/")[-1]
            title = " ".join(html.unescape(x) for x in re.findall(r"<image:title>\s*([^<]*)", block)[:1])
            out.append({"t": f"{title} | {hnd.replace('-', ' ')}"[:300], "p": None, "h": hnd, "img": block.count("<image:image>"), "v": None})
    return out


def collect_store(st, domain):
    """Everything that needs no Gemini: Shopify check, theme, colours (+ roles, contrast), fonts, sections, effects, apps, products,
    product page, collection page, page measures, screenshots (desktop home, phone home, phone product page)."""
    pend = f"{PENDING}/{domain}.json"
    rec = rjson(pend)
    if rec and rec.get("fetched", "") >= (now() - datetime.timedelta(hours=30)).isoformat():
        return rec
    g = get(st, f"https://{domain}/")
    if not g:
        st["store_tried"][domain] = "homepage unreachable / blocked / robots"
        return None
    final, _, raw = g
    if not re.search(r"cdn\.shopify\.com|Shopify\.theme|shopify-section|/cdn/shop/", raw):
        st["store_tried"][domain] = "not a Shopify storefront (no Shopify markers)"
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
    page = parse_page(raw, final)
    blob = raw + "\n" + css[:400_000]
    rec = {"domain": domain, "url": final, "fetched": now().isoformat(timespec="minutes"), "theme": theme,
           "currency": cur.group(1) if cur else None, "sections": sections(raw), "palette": palette(css), "css_roles": css_roles(inline + "\n" + css),
           "fonts": fonts(css, raw), "effects": detect(EFFECTS, blob), "apps": detect(APPS, raw),
           "measures": page_measures(raw, final, page["text"]), "text": mask_promo(page["text"][:5000])}
    pj = get(st, f"https://{domain}/products.json?limit=250", accept="application/json", maxbytes=8_000_000)
    prods = []
    if pj:
        try:
            prods = prods_from_json(json.loads(pj[2]))
            rec["products_from"] = "products.json"
        except Exception:
            prods = []
    if not prods:
        prods = prods_from_sitemap(st, domain)
        rec["products_from"] = "product sitemap" if prods else None
    rec["prods"] = prods[:250]
    rec["product_count"] = len(prods)
    rec["product_count_capped"] = rec["products_from"] == "products.json" and len(prods) >= 250
    if not prods:
        st["store_tried"][domain] = "no products found (products.json and product sitemap both empty or blocked)"
        wjson(pend, rec)
        return rec
    pr = [p["p"] for p in prods if p.get("p")]
    rec["price"] = {"min": min(pr), "median": round(statistics.median(pr), 2), "max": max(pr)} if pr else None
    hnd = next((p["h"] for p in prods if p.get("img") and p.get("h")), prods[0].get("h"))
    if hnd:
        pg = get(st, f"https://{domain}/products/{hnd}")
        if pg:
            pt = parse_page(pg[2], pg[0])
            rec["product_url"] = pg[0]
            rec["pdp_sections"] = sections(pg[2])
            rec["pdp_effects"] = detect(EFFECTS, pg[2])
            rec["pdp_apps"] = detect(APPS, pg[2])
            low = pt["text"].lower()
            rec["pdp_measures"] = {**page_measures(pg[2], pg[0], pt["text"]),
                                   "mentions_shipping": bool(re.search(r"\bshipping|delivery\b", low)),
                                   "mentions_returns": bool(re.search(r"\breturns?\b|exchange|refund", low)),
                                   "mentions_reviews": bool(re.search(r"\breviews?\b|\bratings?\b|★", low)),
                                   "mentions_size_guide": bool(re.search(r"size (guide|chart)|fit guide|sizing", low)),
                                   "mentions_bundle": bool(re.search(r"\bbundle|frequently bought|pairs well|complete the look|you may also like", low)),
                                   "variant_selects": len(re.findall(r"<select\b", pg[2], re.I)),
                                   "variant_radios": len(re.findall(r'type="radio"', pg[2], re.I))}
            rec["pdp_text"] = mask_promo(pt["text"][:2500])
    col = get(st, f"https://{domain}/collections/all")
    if col:
        rec["collection"] = {"url": col[0], "filters": bool(re.search(r"facets|filter\.v\.|filter\.p\.|data-filter|boost-sd|filter-group|"
                                                                     r"collection-filters|facet", col[2], re.I)),
                             "sort": "sort_by" in col[2], "product_links": len(set(re.findall(r"""href=["'][^"']*/products/([^"'?#/]+)""", col[2]))),
                             "pagination": bool(re.search(r"page=2|pagination|load-more|infinite", col[2], re.I))}
    os.makedirs(SCREENS, exist_ok=True)
    rec["shots"] = {}
    for name, u, w, hgt in (("desktop", final, 1280, 2000), ("phone", final, 390, 1800), ("phone-pdp", rec.get("product_url"), 390, 1800)):
        if u and time.time() - T0 < CHUNK_SECONDS - 120:
            p = f"{SCREENS}/{slug(domain)}-{name}.png"
            if screenshot(st, u, p, w, hgt):
                rec["shots"][name] = p
    st["store_tried"][domain] = "collected"
    wjson(pend, rec)
    return rec


STORE_SCHEMA = (
    '{"stores": [{"domain": "...", '
    '"hero": {"type": "full-bleed lifestyle photo / product on plain background / video / slideshow / split image + text / '
    'editorial text-led / collection grid / other", "headline": "the EXACT hero headline words, or null", "subline": "exact or null", '
    '"cta": "exact button words or null", "ctas_on_first_screen": 0}, '
    '"section_order": ["homepage sections top to bottom, plain words, e.g. hero, best sellers grid, reviews, brand story, press logos, '
    'email signup, footer"], '
    '"nav": {"top_items": ["the exact top-level menu labels you can see"], "style": "mega menu / dropdowns / flat links / hamburger only", '
    '"search": "visible bar / icon / none", "phone_menu": "what the phone screenshot shows"}, '
    '"photo_style": "studio / lifestyle / UGC / flat-lay / on-model / dark-moody / bright-airy, with detail", '
    '"product_card": {"image_ratio": "square / portrait / landscape", "hover": "...", "badges": "...", "quick_add": true, '
    '"rating_stars": true, "price_format": "..."}, '
    '"typography": {"heading_style": "serif / sans / display, weight, case, size feel", "body_style": "...", '
    '"heading_font": "one name from the fonts list or null", "body_font": "one name from the fonts list or null"}, '
    '"spacing": "tight / balanced / airy, with what you see (section padding, gaps)", '
    '"palette_roles": {"background": "#hex", "text": "#hex", "button": "#hex", "button_text": "#hex", "accent": "#hex"}, '
    '"copy_tone": "...", "copy_examples": ["2 EXACT specific lines from the page text that show the voice"], '
    '"slop_signs": ["anything that looks AI-made or template-cheap; [] if none"], "premium_cues": ["what makes it feel premium/human"], '
    '"pdp": {"above_fold_phone": ["what the phone product-page screenshot shows top to bottom"], "gallery": "...", '
    '"variant_picker": "buttons / swatches / dropdown / none", "size_guide": "where, or none", "reviews_position": "...", '
    '"trust_signals": ["..."], "shipping_returns": "where and how it is shown", "bundles_upsells": "...", "sticky_add_to_cart": true}, '
    '"patterns_to_learn": ["3 patterns worth learning (patterns, never copy the design)"]}]}')


def norm_txt(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def h_store(t, st, B, q):
    cat = t["cat"]
    need = S.STORES_PER_CATEGORY
    if cat_count(cat) >= need:
        t["skipped"] = True
        return [f"{cat} already has {cat_count(cat)} stores"]
    done = {s["domain"] for s in stores()}
    pool = st["cands"].get(cat, []) + CATS[cat][3] + st.get("found", {}).get(cat, [])
    if not CATS[cat][2]:                     # positioning types (luxury, budget, single, big): any store can turn out to fit
        pool += [d for c in S.CATEGORIES for d in c[3]] + [d for v in st.get("found", {}).values() for d in v]
    pool = list(dict.fromkeys(pool))
    got, tries, out = [], 0, []
    for d in pool:
        if len(got) >= 2 or tries >= 6 or time.time() - T0 > CHUNK_SECONDS - 200:
            break
        d = d.lower().removeprefix("www.")
        if d in done or st["store_tried"].get(d, "collected") != "collected" or host(f"https://{d}/") in st["blocked"]:
            continue
        tries += 1
        rec = collect_store(st, d)
        if not rec or not rec.get("prods"):
            continue
        cats = store_categories(rec)
        useful = [c for c in cats if cat_count(c) < need]
        if not useful:
            st["store_tried"][d] = (f"doesn't fit {cat} (" + ("; ".join(f"{c}: {r}" for c, r in cats.items()) or
                                    "its products match no category") + ")") if cat not in cats else f"fits {', '.join(cats)} but those are full"
            continue
        rec["cats"] = cats
        got.append(rec)
    if not got:
        return [f"{cat}: no new store that fits ({tries} tried)"]
    parts = [{"text": "Analyse these real Shopify stores for a designer learning patterns per store type. For each store you get facts "
                      "pulled by code from its public HTML/CSS/products (trust these), its visible homepage and product page text (sale "
                      "lines replaced by [promo]) and screenshots when available (desktop home, phone home, phone product page). "
                      "palette_roles must use ONLY hex codes from that store's palette list; fonts ONLY from its fonts list (else null). "
                      "headline / copy_examples must be copied EXACTLY from the page text. Never describe or copy sale banners or "
                      f"discounts. Return ONLY JSON: {STORE_SCHEMA}"}]
    for r in got:
        facts = {k: r.get(k) for k in ("domain", "theme", "currency", "sections", "palette", "css_roles", "fonts", "effects", "apps",
                                       "price", "product_count", "pdp_sections", "pdp_effects", "collection")}
        facts["sample_products"] = [p["t"][:80] for p in r["prods"][:12]]
        parts.append({"text": f"\n=== STORE {r['domain']} ===\nFACTS: {json.dumps(facts, ensure_ascii=False)}\nHOMEPAGE TEXT: "
                              f"{r['text'][:3500]}\nPRODUCT PAGE TEXT: {(r.get('pdp_text') or '')[:1500]}"})
        for name in ("desktop", "phone", "phone-pdp"):
            p = (r.get("shots") or {}).get(name)
            if p and os.path.exists(p):
                parts.append({"text": f"[{r['domain']} screenshot: {name}]"})
                parts.append(G.image_part(p, "image/png"))
    data = G.parse_json(B.ask(4, parts, SYSTEM, heavy=True))
    by = {str(s.get("domain") or "").lower().removeprefix("www."): s for s in (data.get("stores") or []) if isinstance(s, dict)}
    for r in got:
        a = by.get(r["domain"]) or (next(iter(by.values()), None) if len(got) == 1 else None)
        if not a:
            continue
        hexes = {p["hex"] for p in r["palette"]}
        roles = {k: v.lower() for k, v in (a.get("palette_roles") or {}).items() if isinstance(v, str) and v.lower() in hexes}
        roles.update(r.get("css_roles") or {})                        # the theme's own variable names win
        a["palette_roles"] = roles
        fl = {f.lower(): f for f in r["fonts"]}
        ty = a.get("typography") if isinstance(a.get("typography"), dict) else {}
        for k in ("heading_font", "body_font"):
            ty[k] = fl.get(str(ty.get(k) or "").lower())
        a["typography"] = ty
        page_txt = norm_txt(r["text"] + " " + (r.get("pdp_text") or ""))
        hero = a.get("hero") if isinstance(a.get("hero"), dict) else {}
        for k in ("headline", "subline", "cta"):
            if hero.get(k) and norm_txt(hero[k]) not in page_txt:
                hero[k] = None                                       # words that aren't on the page are dropped
        a["hero"] = hero
        a["copy_examples"] = [c for c in (a.get("copy_examples") or []) if isinstance(c, str) and len(norm_txt(c)) > 8 and norm_txt(c) in page_txt]
        con = {}
        if roles.get("text") and roles.get("background"):
            con["text_on_background"] = contrast(roles["text"], roles["background"])
        if roles.get("button") and roles.get("button_text"):
            con["button_text_on_button"] = contrast(roles["button_text"], roles["button"])
        if roles.get("button") and roles.get("background"):
            con["button_on_background"] = contrast(roles["button"], roles["background"])
        rec = {k: v for k, v in r.items() if k not in ("text", "pdp_text", "prods", "cats")}
        rec.update(analysis=a, categories=r["cats"], contrast=con, tag="OBSERVED", who="public store pages", source_url=r["url"],
                   sample_products=[p["t"].split(" | ")[0][:80] for p in r["prods"][:8]], round=4)
        save_note(4, f"store-{slug(r['domain'])}", rec)
        add_source(r["url"], r["domain"], "store", 4, {"categories": list(r["cats"])})
        if r.get("product_url"):
            add_source(r["product_url"], f"{r['domain']} product page", "store", 5)
        st["store_tried"][r["domain"]] = "analysed"
        add_task(q, T(f"g7-psi-{slug(r['domain'])}", 7, "psi", 0, domain=r["domain"], url=r["url"]))
        out.append(f"{r['domain']} ({', '.join(r['cats'])})")
    return [f"{cat}: analysed {', '.join(out) or 'none'} ({tries} tried)"]


BAD_HOSTS = re.compile(r"(^|\.)(shopify\.com|myshopify\.com|shopifycdn\.net|google\.\w+|gstatic\.com|apple\.com|amazon\.\w+|wikipedia\.org|"
                       r"medium\.com|wordpress\.com|wix\.com|squarespace\.com|bigcommerce\.com|woocommerce\.com|github\.com|t\.co|bit\.ly|"
                       r"linktr\.ee|w3\.org|cloudflare\.com|gravatar\.com|doubleclick\.net|substack\.com|forbes\.com|nytimes\.com|"
                       r"apps\.apple\.com|play\.google\.com|vimeo\.com|spotify\.com)$")


def h_discover(t, st, B, q):
    """Free (no Gemini, no Tavily): search for articles listing stores of this type, read 3 of them, keep the shop domains they link
    to as CANDIDATES. Every candidate is still checked by code (Shopify markers + its own products) before it counts."""
    res, used = web_search(st, t["q"], free=True)
    found = st.setdefault("found", {}).setdefault(t["cat"], [])
    read = 0
    for _, url, _ in res:
        if read >= 3 or time.time() - T0 > CHUNK_SECONDS - 120:
            break
        h = host(url)
        if SOCIAL.search(h):
            continue
        p = read_page(st, url, 500)
        if not p:
            continue
        read += 1
        for href, _, _ in p["links"]:
            d = host(href)
            if d and d != h and not d.endswith("." + h) and not SOCIAL.search(d) and not BAD_HOSTS.search(d) and "." in d \
                    and d not in found and len(found) < 30:
                found.append(d)
    return [f"discover {t['cat']} [{used}]: {len(res)} results, {read} articles read, {len(found)} candidate domains"]


# ---------------- GAP 7: PageSpeed Insights (Google's own lab + field data) for every analysed store ----------------
def h_psi(t, st, B, q):
    keys = [k for k in (os.environ.get("PAGESPEED_API_KEY"), os.environ.get("YOUTUBE_API_KEY")) if k]
    order = ([st["psi_key"]] if st.get("psi_key") in ("key", "none") else []) + ["key", "none"]
    data, why = None, ""
    for mode in dict.fromkeys(order):
        if mode == "key" and not keys:
            continue
        p = {"url": t["url"], "strategy": "mobile", "category": "performance"}
        if mode == "key":
            p["key"] = keys[0]
        wait_host("googleapis.com")
        try:
            _, _, _, b = _http("https://www.googleapis.com/pagespeedonline/v5/runPagespeed?" + urllib.parse.urlencode(p),
                               "application/json", 12_000_000, 120)
            data = json.loads(b); st["psi_key"] = mode
            break
        except urllib.error.HTTPError as e:
            why = f"HTTP {e.code}"                                # never log the URL: it may hold the key
        except Exception as e:
            why = type(e).__name__
    if not data:
        t["error"] = why
        if why == "HTTP 429":
            t["not_before"] = (now() + datetime.timedelta(minutes=60)).isoformat()
            t["again"] = True
            return ["PageSpeed rate limited, retry in an hour"]
        return [f"PageSpeed failed: {why}"]
    lh = data.get("lighthouseResult") or {}
    au = lh.get("audits") or {}
    num = lambda k: (au.get(k) or {}).get("numericValue")
    field = {}
    for src in ("loadingExperience", "originLoadingExperience"):
        m = (data.get(src) or {}).get("metrics") or {}
        if m:
            for k, name in (("LARGEST_CONTENTFUL_PAINT_MS", "lcp_ms"), ("INTERACTION_TO_NEXT_PAINT", "inp_ms"),
                            ("CUMULATIVE_LAYOUT_SHIFT_SCORE", "cls"), ("FIRST_CONTENTFUL_PAINT_MS", "fcp_ms")):
                if k in m:
                    v = m[k].get("percentile")
                    field[name] = round(v / 100, 2) if name == "cls" and v is not None else v
                    field[name + "_rating"] = m[k].get("category")
            field["level"] = "this page" if src == "loadingExperience" else "whole site (origin)"
            break
    tp = []
    for it in ((au.get("third-party-summary") or {}).get("details") or {}).get("items") or []:
        ent = it.get("entity")
        ent = ent.get("text") if isinstance(ent, dict) else ent
        if ent:
            tp.append({"entity": str(ent)[:60], "kb": round((it.get("transferSize") or 0) / 1024), "blocking_ms": round(it.get("blockingTime") or 0)})
    tp.sort(key=lambda x: -(x["blocking_ms"] * 10 + x["kb"]))
    savings = {k: round(((au.get(k) or {}).get("details") or {}).get("overallSavingsBytes") or 0) // 1024
               for k in ("uses-responsive-images", "modern-image-formats", "offscreen-images", "uses-optimized-images", "unused-javascript")}
    psi = {"score": round(((lh.get("categories") or {}).get("performance") or {}).get("score", 0) * 100) if lh else None,
           "lab": {"lcp_ms": num("largest-contentful-paint"), "tbt_ms": num("total-blocking-time"), "cls": num("cumulative-layout-shift"),
                   "fcp_ms": num("first-contentful-paint"), "total_kb": round((num("total-byte-weight") or 0) / 1024),
                   "requests": len((((au.get("network-requests") or {}).get("details") or {}).get("items")) or [])},
           "field": field, "third_party": tp[:8], "savings_kb": savings, "run": now().strftime("%Y-%m-%d"), "strategy": "mobile"}
    for n in all_notes(4):
        if n.get("domain") == t["domain"] and n.get("analysis"):
            n["psi"] = psi
            p = n.pop("_path")
            wjson(p, n)
    return [f"PageSpeed {t['domain']}: score {psi['score']}, field LCP {field.get('lcp_ms')} ms ({field.get('level', 'no field data')})"]


# ---------------- reading research sites + articles ----------------
def h_site_index(t, st, B, q):
    site = next(s for s in S.SITES if s["host"] == t["site"])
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
    idx = rjson(f"{WORK}/site_index.json", {}) or {}
    idx[site["host"]] = sorted(urls)[:8000]
    wjson(f"{WORK}/site_index.json", idx)
    return [f"{site['host']}: {len(urls)} article URLs"]


def score(url, kws):
    p = urllib.parse.urlsplit(url).path.lower()
    last = p.rstrip("/").split("/")[-1]
    return sum(3 if k in last else 1 for k in kws if k in p)


def h_read_plan(t, st, B, q):
    idx = rjson(f"{WORK}/site_index.json", {}) or {}
    skip = set(rjson(f"{WORK}/skip.json", []) or [])
    used, made = set(), 0
    for topic, (gap, kws, per_site) in S.TOPICS.items():
        picks = []
        for site in S.SITES:
            cand = sorted([(score(u, kws), u) for u in idx.get(site["host"], []) if lnorm(u) not in skip and u not in used], reverse=True)
            picks += [u for s, u in cand[:per_site] if s >= 3]
        used.update(picks)
        for i in range(0, len(picks), 2):
            made += add_task(q, T(f"g{gap}-read-{topic}-{i // 2 + 1}", gap, "read", 1, urls=picks[i:i + 2], mode=topic))
    return [f"read plan: {made} read tasks from {sum(len(v) for v in idx.values())} indexed articles"]


def h_read(t, st, B, q):
    pages = [p for p in (read_any(st, u) for u in t["urls"]) if p]
    if not pages:
        return ["no page readable"]
    mode = t["mode"]
    subs = SUBS[mode]
    extra = ', "prompt": "the exact AI prompt text if the page shows one, else null"' if mode in ("builder", "ai-build") else ""
    body = "\n\n".join(f"=== PAGE {i + 1}: {p['url']} | {p['title']} | published {p['date'] or 'unknown'} ===\n{p['text'][:18000]}"
                       for i, p in enumerate(pages))
    d = G.parse_json(B.ask(t["gap"], f"Topic: {TOPIC_ASK[mode]}. Extract concrete, repeatable rules with exact numbers (sizes in px/pt, "
                                      f"ratios, percentages, ms, counts) where the source gives them.\nReturn ONLY JSON: "
                                      f"{{\"findings\": [{FINDING}, \"sub\": \"one of: {', '.join(subs)}\"{extra}}}]}}\nMax 10 findings "
                                      f"per page; an empty list if a page has nothing useful.\n\n{body}", SYSTEM))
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
             "source_title": p["title"], "date": p["date"] or None, "via": "page-read", "round": 4, "mode": mode,
             "applies_to": [c for c in (f.get("applies_to") or ["all"]) if c in CATS or c == "all"] or ["all"]}
        if f.get("prompt") and norm_txt(f["prompt"]) in norm_txt(alltext):
            n["prompt"] = f["prompt"]
        if n["numbers"] and not any(x in alltext for x in re.findall(r"\d[\d.,]*", str(n["numbers"]))[:1]):
            n["numbers"] = None                                     # a number that isn't on the page is dropped
        n["tag"] = tag_for(n, "page")
        save_note(t["gap"], f.get("sub") if f.get("sub") in subs else "other", n); kept += 1
    for p in pages:
        add_source(p["url"], p["title"], "web", t["gap"], {"mode": mode})
    return [f"read {len(pages)} page(s): {kept} findings"]


def h_search(t, st, B, q):
    res, used = web_search(st, t["q"])
    skip = set(rjson(f"{WORK}/skip.json", []) or [])
    keep = []
    for title, url, _ in res:
        h = host(url)
        if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK):
            continue
        if lnorm(url) in skip:
            continue
        keep.append(url)
    keep = keep[:t.get("take", 2)]
    if keep:
        add_task(q, T(t["id"] + "-read", t["gap"], "read", 1, urls=keep, mode=t["mode"]))
    return [f"search [{used}]: {len(res)} results, {len(keep)} to read"]


# ---------------- YouTube: real builders, designers, AI-assisted builds ----------------
def h_yt_search(t, st, B, q):
    vids = yt_search(st, t["q"], 10, None if t["mode"] in ("builder", "ai-build") else "medium", free_first=not t.get("api_first"))
    skip = set(rjson(f"{WORK}/skip.json", []) or [])
    have = {x.get("video") for x in q["tasks"]}
    ok = [v for v in sorted(vids, key=lambda v: -v["views"]) if f"yt:{v['id']}" not in skip and v["id"] not in have
          and 120 <= (v["secs"] or 0) <= 75 * 60 and v.get("channel")]
    for v in ok[:t.get("take", 2)]:
        add_task(q, T(f"{t['id']}-v{v['id']}", t["gap"], "yt_watch", 1, video=v["id"], url=f"https://www.youtube.com/watch?v={v['id']}",
                      mode=t["mode"], title=v["title"], channel=v["channel"], secs=v["secs"], views=v["views"]))
    return [f"{len(vids)} videos found, {min(len(ok), t.get('take', 2))} queued"]


def ts_secs(t):
    m = re.fullmatch(r"\s*(?:(\d+):)?(\d+):(\d{2})\s*", str(t or ""))
    return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) if m else 0


def h_yt_watch(t, st, B, q):
    url, mode = t["url"], t["mode"]
    subs = SUBS[mode]
    ask = (f"Topic: {TOPIC_ASK[mode]}. Extract specific, repeatable rules with exact settings, numbers, names and steps (not vague "
           "tips). Return ONLY JSON: {\"video_ok\": true, \"speaker\": \"named person/channel or null\", \"experience\": \"what the video "
           "says about the speaker's experience (stores built, agency, years), or null\", \"findings\": [{\"finding\": \"...\", \"detail\": "
           "\"...\", \"numbers\": null, \"timestamp\": \"m:ss\", \"sub\": \"one of: " + ", ".join(subs) + "\", \"applies_to\": [\"from: "
           + ", ".join(CATS) + ", all\"], \"prompt\": \"the EXACT AI prompt typed or shown, if any, else null\"}]}\nIf it is off-topic, "
           "return {\"video_ok\": false, \"findings\": []}.")
    txt = transcript(t["video"]) if mode != "ai-build" else ""       # AI builds: watch it, the prompts are typed on screen
    try:
        if len(txt) > 1500:
            d = G.parse_json(B.ask(t["gap"], f"This is the transcript of the YouTube video \"{t.get('title')}\" by {t.get('channel')} "
                                             f"({url}).\n{ask}\n\nTRANSCRIPT:\n{txt[:60000]}", SYSTEM))
            how = "transcript"
        else:
            part = {"file_data": {"file_uri": url}, "video_metadata": {"start_offset": "0s", "end_offset": "1200s"}}
            d = G.parse_json(B.ask(t["gap"], [part, {"text": f"Watch this YouTube video ({url}).\n{ask}"}], SYSTEM, heavy=True,
                                   gen_extra={"mediaResolution": "MEDIA_RESOLUTION_LOW"}))
            how = "gemini-watched"
    except RateLimited:
        raise
    except RuntimeError as e:
        if re.search(r"HTTP 400|HTTP 403|not found|private|unavailable", str(e), re.I):
            t["attempts"] = 9
            st["unreachable"][url] = "Gemini could not open this video"
        raise
    if not d.get("video_ok", True):
        add_source(url, t.get("title") or "", "youtube", t["gap"], {"off_topic": True})
        return ["video was off-topic"]
    who = d.get("speaker") or t.get("channel")
    kept = 0
    for f in d.get("findings") or []:
        if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
            continue
        n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "who": who, "experience": d.get("experience"),
             "source_title": t.get("title"), "via": how, "round": 4, "mode": mode, "views": t.get("views"),
             "applies_to": [c for c in (f.get("applies_to") or ["all"]) if c in CATS or c == "all"] or ["all"],
             "source_url": url + (f"&t={ts_secs(f.get('timestamp'))}s" if ts_secs(f.get("timestamp")) and how != "transcript" else "")}
        if how == "transcript" and n["numbers"] and not any(x in txt for x in re.findall(r"\d[\d.,]*", str(n["numbers"]))[:1]):
            n["numbers"] = None                                     # a number the speaker never said is dropped
        if f.get("prompt") and str(f["prompt"]).lower() not in ("null", "none") and len(str(f["prompt"])) > 15:
            if how == "gemini-watched" or norm_txt(f["prompt"])[:60] in norm_txt(txt):
                n["prompt"] = str(f["prompt"])[:1500]
        n["tag"] = tag_for(n, "video")
        save_note(t["gap"], f.get("sub") if f.get("sub") in subs else "other", n); kept += 1
    add_source(url, t.get("title") or "", "youtube", t["gap"], {"speaker": who, "notes": kept, "mode": mode, "views": t.get("views"), "via": how})
    return [f"{how} {t['video']}: {kept} findings"]


HANDLERS = {"site_index": (h_site_index, 0), "read_plan": (h_read_plan, 0), "read": (h_read, 1), "search": (h_search, 0),
            "yt_search": (h_yt_search, 0), "yt_watch": (h_yt_watch, 1), "discover": (h_discover, 0), "store": (h_store, 1),
            "psi": (h_psi, 0)}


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
    did, paused, psi_runs = [], set(), 0
    while time.time() - T0 < CHUNK_SECONDS:
        if psi_runs >= 2:                                  # PageSpeed runs are slow: at most 2 a chunk, the rest wait their turn
            paused |= {t["id"] for t in q["tasks"] if t["kind"] == "psi"}
        t = next_task(q, st, B.left, paused)
        if not t:
            break
        fn, _ = HANDLERS[t["kind"]]
        t["status"] = "running"; t["attempts"] += 1; t["started"] = now().isoformat(timespec="minutes")
        psi_runs += t["kind"] == "psi"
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


# ---------------- measured by code across the studied stores ----------------
def med(x, nd=1):
    x = [v for v in x if isinstance(v, (int, float))]
    return round(statistics.median(x), nd) if x else None


def share(ss, fn):
    vals = [fn(s) for s in ss]
    vals = [v for v in vals if v is not None]
    return f"{sum(1 for v in vals if v)} of {len(vals)}" if vals else "n/a"


def store_stats(ss=None):
    ss = stores() if ss is None else ss
    if not ss:
        return []
    a = lambda s: s.get("analysis") or {}
    m = lambda s: s.get("measures") or {}
    psi = [s["psi"] for s in ss if s.get("psi")]
    con = lambda s, k: (s.get("contrast") or {}).get(k)
    rows = [("Stores analysed", len(ss)),
            ("Homepage sections, median", med([len(s.get("sections") or []) for s in ss])),
            ("Links in the header menu, median", med([m(s).get("header_links") for s in ss])),
            ("Top-level menu items seen, median", med([len(((a(s).get("nav") or {}).get("top_items")) or []) or None for s in ss])),
            ("Calls to action on the first screen, median", med([(a(s).get("hero") or {}).get("ctas_on_first_screen") for s in ss])),
            ("Fonts used, median", med([len(s.get("fonts") or []) or None for s in ss])),
            ("Body text contrast >= 4.5:1 (WCAG AA)", share(ss, lambda s: None if con(s, "text_on_background") is None else con(s, "text_on_background") >= 4.5)),
            ("Button label contrast >= 4.5:1", share(ss, lambda s: None if con(s, "button_text_on_button") is None else con(s, "button_text_on_button") >= 4.5)),
            ("Button vs page background >= 3:1 (WCAG non-text)", share(ss, lambda s: None if con(s, "button_on_background") is None else con(s, "button_on_background") >= 3)),
            ("Sticky header", share(ss, lambda s: "Sticky header" in (s.get("effects") or []))),
            ("Mega menu", share(ss, lambda s: "Mega menu" in (s.get("effects") or []))),
            ("Predictive search", share(ss, lambda s: "Predictive search" in (s.get("effects") or []))),
            ("Quick add on product cards", share(ss, lambda s: "Quick add / quick view" in (s.get("effects") or []))),
            ("Filters on the all-products page", share(ss, lambda s: (s.get("collection") or {}).get("filters") if s.get("collection") else None)),
            ("Sticky add to cart on the product page", share(ss, lambda s: "Sticky add-to-cart" in (s.get("pdp_effects") or []) or
                                                             (a(s).get("pdp") or {}).get("sticky_add_to_cart") is True)),
            ("A reviews app on the product page", share(ss, lambda s: any("reviews" in x for x in (s.get("pdp_apps") or [])) if s.get("pdp_apps") is not None else None)),
            ("Shipping info on the product page", share(ss, lambda s: (s.get("pdp_measures") or {}).get("mentions_shipping") if s.get("pdp_measures") else None)),
            ("Returns info on the product page", share(ss, lambda s: (s.get("pdp_measures") or {}).get("mentions_returns") if s.get("pdp_measures") else None)),
            ("Emoji in the homepage text, median", med([(m(s).get("slop") or {}).get("emoji") for s in ss])),
            ("Inline CSS gradients on the homepage, median", med([(m(s).get("slop") or {}).get("gradients") for s in ss])),
            ("Stores using vague hero words (elevate, unlock, seamless...)", share(ss, lambda s: bool((m(s).get("slop") or {}).get("vague_phrases")) if m(s) else None)),
            ("Third-party script hosts on the homepage, median", med([len(m(s).get("third_party_hosts") or []) for s in ss if m(s)])),
            ("Homepage HTML size, median", f"{med([m(s).get('html_kb') for s in ss])} KB"),
            ("Images on the homepage, median (lazy-loaded share)", f"{med([m(s).get('images') for s in ss])} "
             f"({round(100 * sum(m(s).get('images_lazy') or 0 for s in ss) / max(1, sum(m(s).get('images') or 0 for s in ss)))}% lazy)")]
    if psi:
        rows += [("PageSpeed stores measured (mobile)", len(psi)), ("PageSpeed mobile score, median", med([p.get("score") for p in psi])),
                 ("Real-user LCP p75, median", f"{med([(p.get('field') or {}).get('lcp_ms') for p in psi])} ms"),
                 ("Real-user INP p75, median", f"{med([(p.get('field') or {}).get('inp_ms') for p in psi])} ms"),
                 ("Real-user CLS p75, median", med([(p.get("field") or {}).get("cls") for p in psi], 2)),
                 ("Stores passing all 3 Core Web Vitals (real users)", share([{"psi": p} for p in psi], lambda s: None if not s["psi"].get("field")
                  else all(s["psi"]["field"].get(k) == "FAST" for k in ("lcp_ms_rating", "inp_ms_rating", "cls_rating")))),
                 ("Page weight (lab), median", f"{med([(p.get('lab') or {}).get('total_kb') for p in psi])} KB")]
    return rows


def stats_md(rows, anchor="measured-on-real-stores"):
    if not rows:
        return "No stores were analysed."
    return (f"<a id=\"{anchor}\"></a>\n| measure | value |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in rows) +
            "\n\nMEASURED by this study's own code on the live Shopify stores it analysed (homepage, one product page, the all-products "
            "page, Google PageSpeed Insights mobile). Our own sample of real stores, not an industry benchmark.")


def store_brief(s, full=True):
    a = s.get("analysis") or {}
    d = {"domain": s["domain"], "link": s["source_url"], "why_this_category": s.get("categories"), "theme": (s.get("theme") or {}).get("schema_name")
         or (s.get("theme") or {}).get("name"), "palette_roles": a.get("palette_roles"), "contrast": s.get("contrast"),
         "fonts": s.get("fonts"), "typography": a.get("typography"), "hero": a.get("hero"), "section_order": a.get("section_order"),
         "nav": a.get("nav"), "header_links": (s.get("measures") or {}).get("header_links"), "photo_style": a.get("photo_style"),
         "product_card": a.get("product_card"), "spacing": a.get("spacing"), "copy_tone": a.get("copy_tone"), "copy_examples": a.get("copy_examples"),
         "price": s.get("price"), "product_count": s.get("product_count"), "effects": s.get("effects")}
    if full:
        d.update(pdp=a.get("pdp"), pdp_effects=s.get("pdp_effects"), pdp_measures={k: v for k, v in (s.get("pdp_measures") or {}).items()
                 if k.startswith("mentions") or k.startswith("variant")}, collection=s.get("collection"), slop_signs=a.get("slop_signs"),
                 premium_cues=a.get("premium_cues"), slop_scan=(s.get("measures") or {}).get("slop"), patterns=a.get("patterns_to_learn"),
                 psi=(s.get("psi") or {}).get("score"))
    return d


# ---------------- write-up (hours 36-48): 13 Gemini jobs, each retried; code-built files always exist ----------------
RULES = ("Write plain, direct English for a non-technical store owner, precise enough for an AI website builder to follow exactly. Use "
         "ONLY the data given. Put the source link after every sourced rule as [PROVEN](url) / [EXPERT](url) / [OPINION](url) / "
         "[OBSERVED](url) using the tag given. PROVEN = a big study, A/B test, platform data or standard with a number, from the people "
         "who ran it; EXPERT = a named practitioner (all YouTube advice is EXPERT at most); OBSERVED = what this study saw on live "
         "stores itself; OPINION = the rest. Numbers this study measured on the stores are cited as [MEASURED](#measured-on-real-stores). "
         "Never invent numbers, names, stores, hex codes or links. Where there is no sourced data write 'No sourced data found' with no "
         "link. Never present an OPINION as proven. Return Markdown only, no preamble.")
KEYS = ("finding", "detail", "numbers", "tag", "who", "source_url", "sub", "applies_to", "prompt")


def brief(notes, keys=KEYS, limit=60000):
    order = {"PROVEN": 0, "OBSERVED": 1, "EXPERT": 2, "OPINION": 3}
    notes = sorted(notes, key=lambda n: (order.get(n.get("tag"), 4), str(n.get("sub", ""))))
    out, size = [], 0
    for n in notes:
        s = json.dumps({k: n.get(k) for k in keys if n.get(k) not in (None, "", [])}, ensure_ascii=False)
        if size + len(s) > limit:
            break
        out.append(s); size += len(s)
    return "\n".join(out)


def clean_md(t):
    return re.sub(r"^```(?:markdown|md)?\s*|\s*```$", "", (t or "").strip()) + "\n"


def wpart(name, text):
    os.makedirs(PARTS, exist_ok=True)
    open(f"{PARTS}/{name}", "w", encoding="utf-8").write(clean_md(text))


def asm_rules(i, B):
    orders = {c: [(s["domain"], (s.get("analysis") or {}).get("section_order")) for s in cat_stores(c)][:6] for c in CATS}
    text = B.ask(1, f"{RULES}\nWrite website-rules.md: the exact rules Growth Architect's website builder follows on EVERY store. Sections: "
                    "'## Layout grid and widths', '## Spacing (one scale; section padding desktop and phone)', '## Type (sizes, scale, line "
                    "height, line length, number of fonts)', '## Hierarchy (one job per screen)', '## Contrast', '## Buttons and tap "
                    "targets (sizes, one consistent button colour, one primary call to action per screen)', '## Images', '## Homepage section "
                    "order (default, then what changes by store type)', '## Mobile first', '## Speed budget'. Every rule is one line with its "
                    "number and its tag link. Prefer PROVEN, then MEASURED, then EXPERT. Where sources disagree, say so.\n\nMEASURED:\n"
                    + stats_md(store_stats()) + "\n\nHOMEPAGE SECTION ORDERS SEEN (by store type):\n" + json.dumps(orders, ensure_ascii=False)[:15000]
                    + "\n\nFINDINGS:\n" + brief(findings(1) + findings(3, ["contrast", "proven"]) + findings(7), limit=70000),
                 SYSTEM, json_out=False, lite=False)
    wpart("rules.md", text)
    return "website rules"


def asm_builders(i, B):
    text = B.ask(1, f"{RULES}\nWrite human-builders.md: '## What experienced builders do (in order)' (their process as numbered steps), "
                    "'## Their layout, spacing and type rules', '## How they plan navigation and mobile', '## Building with AI: the prompt "
                    "patterns that worked' (quote the exact prompts given, each with its link, then the pattern behind it), '## Where the AI "
                    "went wrong and how they fixed it', '## Rules for Growth Architect's builder' (8-12 rules drawn from all of the above). "
                    "Say who each lesson is from (name + experience when given).\n\nFINDINGS:\n"
                    + brief(findings(1), keys=KEYS + ("experience", "views", "mode"), limit=90000), SYSTEM, json_out=False, lite=False)
    wpart("builders.md", text)
    return "human builders"


def slop_rows():
    ss = stores()
    if not ss:
        return []
    out = []
    for s in ss:
        sl = (s.get("measures") or {}).get("slop") or {}
        out.append(f"| [{s['domain']}]({s['source_url']}) | {', '.join(s.get('categories') or {})} | {sl.get('emoji', '?')} | "
                   f"{sl.get('gradients', '?')} | {', '.join(sl.get('vague_phrases') or []) or 'none'} | "
                   f"{'; '.join(((s.get('analysis') or {}).get('slop_signs') or [])[:2]).replace('|', '/') or 'none seen'} |")
    return ["| store | type | emoji | inline gradients | vague words | template-ish signs (Gemini, from screenshots) |",
            "|---|---|---|---|---|---|"] + out


def asm_slop(i, B):
    obs = [{"domain": s["domain"], "link": s["source_url"], "premium_cues": (s.get("analysis") or {}).get("premium_cues"),
            "slop_signs": (s.get("analysis") or {}).get("slop_signs"), "slop_scan": (s.get("measures") or {}).get("slop"),
            "copy_examples": (s.get("analysis") or {}).get("copy_examples")} for s in stores()]
    text = B.ask(2, f"{RULES}\nWrite anti-slop.md: '## Never do' (a numbered list, 15-25 items, each specific enough to check by eye or code, "
                    "e.g. 'no purple-to-blue gradient behind the hero', each with its source tag) and '## Premium feel checklist' (a "
                    "numbered list of 12-20 yes/no checks), then '## What real premium stores do instead' (from the OBSERVED stores, with "
                    "their links) and '## Copy: vague vs specific' (vague lines to never write vs specific lines the real stores use, "
                    "quoted exactly from copy_examples).\n\nSTORES OBSERVED:\n" + json.dumps(obs, ensure_ascii=False)[:40000]
                    + "\n\nFINDINGS:\n" + brief(findings(2) + findings(1, ["ai-mistakes", "ai-fixes", "copy", "images"]), limit=60000),
                 SYSTEM, json_out=False, lite=False)
    wpart("slop.md", text)
    return "anti-slop"


def palettes(cat):
    return [{"domain": s["domain"], "link": s["source_url"], "roles": (s.get("analysis") or {}).get("palette_roles"), "contrast": s.get("contrast"),
             "all_colours": [p["hex"] for p in s.get("palette") or []][:8]} for s in cat_stores(cat)]


def asm_colour(i, B):
    pal = {CATS[c][1]: palettes(c) for c in CATS}
    text = B.ask(3, f"{RULES}\nWrite colour.md: '## What is actually proven' (contrast and readability with the exact ratios, one consistent "
                    "button colour, brand and category conventions, colour and trust in checkout; only what the findings support), "
                    "'## Popular myths' (each myth, then what the evidence really says), '## Rules for every store' (numbered), then "
                    "'## Palette rules by store type': for EACH store type below '### <type>' with 2-4 rules and the real example stores' "
                    "hex codes (background / text / button) exactly as given, with their links tagged [OBSERVED]. A type with no stores: "
                    "'No sourced data found'.\n\nPALETTES OF THE REAL STORES:\n" + json.dumps(pal, ensure_ascii=False)[:50000]
                    + "\n\nFINDINGS:\n" + brief(findings(3), limit=50000), SYSTEM, json_out=False, lite=False)
    wpart("colour.md", text)
    return "colour"


def asm_recipes(i, B):
    cats = S.CATEGORIES[i:i + 3]
    data = []
    for cid, label, *_ in cats:
        rel = [n for n in findings() if cid in (n.get("applies_to") or []) and n.get("gap") in (1, 2, 3, 5, 6)][:30]
        data.append({"type": cid, "label": label, "example_stores": [store_brief(s) for s in cat_stores(cid)][:8],
                     "findings_about_this_type": [{k: n.get(k) for k in ("finding", "numbers", "tag", "source_url")} for n in rel]})
    text = B.ask(4, f"{RULES}\nWrite a complete store recipe for EACH store type below, learned from its real example stores (patterns "
                    "shared by several stores, never a copy of one store). For each: '## <label>' then '### Palette' (roles with hex "
                    "ranges/examples from the stores), '### Fonts' (heading + body, named from the stores' fonts), '### Photo style', "
                    "'### Hero' (type, what the headline says, the one call to action), '### Section order' (numbered homepage sections), "
                    "'### Navigation' (menu items and style), '### Product card', '### Product page', '### Never do for this type', '### "
                    "Example stores' (every example store: link + one line on what to learn, tagged [OBSERVED]). Say how many example "
                    "stores support each pattern (e.g. '4 of 6 stores'). Keep every link exactly as given.\n\n"
                    + json.dumps(data, ensure_ascii=False)[:95000], SYSTEM, json_out=False, lite=False)
    wpart(f"recipes-{i}.md", text)
    return f"recipes {', '.join(c[0] for c in cats)}"


def asm_pdp(i, B):
    obs = {}
    for c in list(S.PRODUCT_CATS) + ["single"]:
        obs[CATS[c][1]] = [{"domain": s["domain"], "product_page": s.get("product_url"), "pdp": (s.get("analysis") or {}).get("pdp"),
                            "pdp_sections": s.get("pdp_sections"), "pdp_effects": s.get("pdp_effects"),
                            "pdp_checks": {k: v for k, v in (s.get("pdp_measures") or {}).items() if k.startswith(("mentions", "variant"))}}
                           for s in cat_stores(c)][:6]
    text = B.ask(5, f"{RULES}\nWrite product-pages.md: '## Every product page' (numbered layout top to bottom on a phone, then desktop: "
                    "above the fold, gallery, variant pickers, size guide, reviews placement, trust signals, shipping and returns, "
                    "bundles and upsells, sticky add to cart, description; back each with Baymard / test data where it exists), then "
                    "'## By product type': '### <type>' for each type below (what changes for it: e.g. size guide and on-model photos for "
                    "fashion, ingredients and results for supplements and beauty, specs and compatibility for tech), citing the "
                    "OBSERVED product pages with their links.\n\nPRODUCT PAGES OBSERVED:\n" + json.dumps(obs, ensure_ascii=False)[:45000]
                    + "\n\nFINDINGS:\n" + brief(findings(5), limit=60000), SYSTEM, json_out=False, lite=False)
    wpart("pdp.md", text)
    return "product pages"


def nav_obs():
    out = {"small (under 50 products)": [], "medium (50-249)": [], "big (250+)": []}
    for s in stores():
        n = s.get("product_count") or 0
        k = "small (under 50 products)" if n < 50 else "medium (50-249)" if n < 250 else "big (250+)"
        a = s.get("analysis") or {}
        out[k].append({"domain": s["domain"], "link": s["source_url"], "products": n, "menu": a.get("nav"),
                       "header_links": (s.get("measures") or {}).get("header_links"),
                       "mega_menu": "Mega menu" in (s.get("effects") or []), "predictive_search": "Predictive search" in (s.get("effects") or []),
                       "collection": s.get("collection")})
    return out


def asm_nav(i, B):
    text = B.ask(6, f"{RULES}\nWrite navigation.md: '## Menus for small catalogs', '## Menus for big catalogs', '## Search', '## Filters "
                    "and sorting', '## Collection pages', '## Mobile menu', '## Rules for Growth Architect's builder' (numbered, with "
                    "numbers: how many top-level items, when to use a mega menu, when filters are needed). Use the OBSERVED stores "
                    "grouped by catalog size (with links) and the findings.\n\nSTORES BY CATALOG SIZE:\n"
                    + json.dumps(nav_obs(), ensure_ascii=False)[:40000] + "\n\nFINDINGS:\n" + brief(findings(6), limit=60000),
                 SYSTEM, json_out=False, lite=False)
    wpart("nav.md", text)
    return "navigation"


def third_party_agg():
    agg = {}
    for s in stores():
        for x in (s.get("psi") or {}).get("third_party") or []:
            a = agg.setdefault(x["entity"], {"stores": 0, "blocking": [], "kb": []})
            a["stores"] += 1; a["blocking"].append(x["blocking_ms"]); a["kb"].append(x["kb"])
    return sorted(({"entity": k, "stores": v["stores"], "median_blocking_ms": med(v["blocking"]), "median_kb": med(v["kb"])}
                   for k, v in agg.items()), key=lambda x: (-x["stores"], -(x["median_blocking_ms"] or 0)))[:20]


def psi_rows():
    out = []
    for s in sorted((s for s in stores() if s.get("psi")), key=lambda s: -(s["psi"].get("score") or 0)):
        p, f = s["psi"], s["psi"].get("field") or {}
        out.append(f"| [{s['domain']}]({s['source_url']}) | {p.get('score')} | {f.get('lcp_ms', '-')} {f.get('lcp_ms_rating', '')} | "
                   f"{f.get('inp_ms', '-')} {f.get('inp_ms_rating', '')} | {f.get('cls', '-')} {f.get('cls_rating', '')} | "
                   f"{(p.get('lab') or {}).get('total_kb')} KB | {len((s.get('measures') or {}).get('third_party_hosts') or [])} | "
                   f"{', '.join(x['entity'] for x in (p.get('third_party') or [])[:3]) or '-'} |")
    return (["| store | mobile score | real-user LCP p75 | INP p75 | CLS p75 | page weight | 3rd-party hosts | heaviest 3rd parties |",
             "|---|---|---|---|---|---|---|---|"] + out) if out else []


def asm_speed(i, B):
    text = B.ask(7, f"{RULES}\nWrite speed.md: '## Targets' (Core Web Vitals thresholds exactly as Google states them), '## What slows "
                    "Shopify stores' (apps and third-party scripts, images, fonts, theme code: use the MEASURED third-party table), "
                    "'## Image rules' (sizes, formats, lazy loading, with numbers), '## Apps: what to keep off the homepage', '## Mobile' "
                    "(tap targets with sizes, font sizes, sticky elements), '## Speed checklist for Growth Architect's builder' (numbered). "
                    "Cite the PageSpeed numbers as [MEASURED](#measured-on-real-stores).\n\nTHIRD PARTIES SEEN BY PAGESPEED ACROSS THE "
                    "STORES:\n" + json.dumps(third_party_agg(), ensure_ascii=False) + "\n\nPAGESPEED TABLE:\n" + "\n".join(psi_rows())[:20000]
                    + "\n\nMEASURED:\n" + stats_md(store_stats()) + "\n\nFINDINGS:\n" + brief(findings(7), limit=50000),
                 SYSTEM, json_out=False, lite=False)
    wpart("speed.md", text)
    return "speed"


def asm_report(i, B):
    summ = summary()
    parts_txt = "\n\n".join(f"=== {n} ===\n{(part(n) or '')[:5000]}" for n in ("rules.md", "slop.md", "colour.md", "pdp.md", "nav.md",
                                                                               "speed.md", "builders.md") if part(n))
    text = B.ask(1, f"{RULES}\nWrite REPORT.md for Omar, readable in 10 minutes: '# Growth Architect study, round 4: report', a 3-line "
                    "summary, '## Top 15 rules for stores that look premium and convert' (numbered, each with its tag link), '## What we "
                    "found' (one short section per topic: builders, AI slop, colour, store recipes, product pages, navigation, speed), "
                    "'## What is still missing and why' (honest: blocked sites, store types with fewer than 6 stores, topics with no PROVEN "
                    "data), '## How much to trust this' (tag counts and what they mean). Use the SUMMARY numbers exactly.\n\n"
                    f"SUMMARY: {json.dumps(summ, ensure_ascii=False)[:15000]}\n\nWRITTEN PARTS:\n{parts_txt[:50000]}",
                 SYSTEM, json_out=False, lite=False)
    wpart("report.md", text)
    return "report"


ASM_JOBS = [("rules", 0), ("builders", 0), ("slop", 0), ("colour", 0)] + [("recipes", i) for i in range(0, len(S.CATEGORIES), 3)] + \
           [("pdp", 0), ("nav", 0), ("speed", 0), ("report", 0)]
ASM_FN = {"rules": asm_rules, "builders": asm_builders, "slop": asm_slop, "colour": asm_colour, "recipes": asm_recipes, "pdp": asm_pdp,
          "nav": asm_nav, "speed": asm_speed, "report": asm_report}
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
    return (f"# {title}\n\n<!-- Growth Architect research study, round 4. Built {now():%Y-%m-%d %H:%M} Toronto from saved notes. "
            "Tags: PROVEN = a big study, A/B test, platform data or standard with a number, from the people who ran it; EXPERT = a named "
            "practitioner (YouTube advice is EXPERT at most); OBSERVED/MEASURED = what this study saw or measured on live stores itself; "
            "OPINION = everything else. -->\n")


def raw_findings(notes, empty="No sourced data found."):
    if not notes:
        return empty
    order = {"PROVEN": 0, "OBSERVED": 1, "EXPERT": 2, "OPINION": 3}
    notes = sorted(notes, key=lambda n: order.get(n.get("tag"), 4))
    return "\n".join(f"- {n['finding']}" + (f" ({n['numbers']})" if n.get("numbers") else "") + f" [{n['tag']}]({n['source_url']})"
                     for n in notes[:80])


def by_sub(notes, subs, labels=None):
    out = []
    for s in subs:
        ns = [n for n in notes if n.get("sub") == s]
        if ns:
            out.append(f"### {(labels or {}).get(s, s.replace('-', ' ').capitalize())}\n" + raw_findings(ns))
    return "\n\n".join(out) or "No sourced data found."


def written_or(name, fallback):
    return part(name) or ("> The written version of this file didn't finish; the sourced findings are below, grouped by topic.\n\n" + fallback)


def build_rules():
    return (head("Website rules") + "\n" + written_or("rules.md", by_sub(findings(1) + findings(3, ["contrast"]) + findings(7, ["tap-targets", "mobile"]),
            ["grid", "spacing", "type", "hierarchy", "cta", "contrast", "images", "sections", "navigation", "mobile", "tap-targets", "process", "other"]))
            + "\n\n## Measured on real stores\n" + stats_md(store_stats()) + "\n")


def build_builders():
    prompts, seen_p = [], set()
    for n in findings(1):
        k = norm_txt(n.get("prompt"))[:200]
        if k and k not in seen_p:
            seen_p.add(k); prompts.append(n)
    pl = "\n".join(f"- From {n.get('who') or 'unnamed'}: \"{n['prompt'][:600]}\" [{n['tag']}]({n['source_url']})" for n in prompts[:30])
    return (head("What real builders do") + "\n" + written_or("builders.md", by_sub(findings(1), SUBS["builder"] + SUBS["ai-build"]))
            + "\n\n## Every AI prompt the study found (exact wording)\n" + (pl or "No sourced data found.") + "\n")


def build_slop():
    rows = slop_rows()
    return (head("Avoiding AI slop") + "\n" + written_or("slop.md", by_sub(findings(2), ["never-do", "premium", "other"],
            {"never-do": "Never do", "premium": "Premium feel"})) + "\n\n## AI-slop markers measured on the real stores [OBSERVED]\n"
            "Counted by code from each homepage's visible text and inline styles; 'template-ish signs' are what Gemini saw in the "
            "screenshots.\n\n" + ("\n".join(rows) if rows else "No stores were analysed.") + "\n")


def palette_md(cat):
    ss = cat_stores(cat)
    if not ss:
        return "No sourced data found."
    rows = ["| store | background | text | button | button label | text contrast | button contrast | fonts |", "|---|---|---|---|---|---|---|---|"]
    for s in ss:
        r, c = (s.get("analysis") or {}).get("palette_roles") or {}, s.get("contrast") or {}
        rows.append(f"| [{s['domain']}]({s['source_url']}) | {r.get('background', '?')} | {r.get('text', '?')} | {r.get('button', '?')} | "
                    f"{r.get('button_text', '?')} | {c.get('text_on_background', '?')} | {c.get('button_text_on_button', '?')} | "
                    f"{', '.join((s.get('fonts') or [])[:2]) or '?'} |")
    return "\n".join(rows)


def build_colour():
    tables = "\n\n".join(f"### {CATS[c][1]}\n{palette_md(c)}" for c in CATS)
    return (head("Colour: what is proven, what is myth, palettes by store type") + "\n" + written_or("colour.md", by_sub(findings(3), SUBS["colour"]))
            + "\n\n## The real stores' colours [OBSERVED]\nHex codes read by code from each store's own theme CSS (role from the theme's "
            "variable names where it names them, else Gemini picked the role from the store's own colour list). Contrast = WCAG 2 "
            "ratio computed by code (4.5:1 is the minimum for body text).\n\n" + tables + "\n")


def examples_md(cat):
    ss = cat_stores(cat)
    lines = []
    for s in ss:
        a = s.get("analysis") or {}
        r = a.get("palette_roles") or {}
        lines.append(f"- [{s['domain']}]({s['source_url']}) [OBSERVED]: {s['categories'].get(cat)}; theme "
                     f"{(s.get('theme') or {}).get('schema_name') or (s.get('theme') or {}).get('name') or '?'}; colours "
                     f"{r.get('background', '?')} / {r.get('text', '?')} / button {r.get('button', '?')}; fonts {', '.join((s.get('fonts') or [])[:2]) or '?'}; "
                     f"hero {(a.get('hero') or {}).get('type') or '?'}; {len(s.get('sections') or [])} homepage sections"
                     + (f"; PageSpeed mobile {s['psi'].get('score')}" if s.get("psi") else ""))
    note = "" if len(ss) >= S.STORES_PER_CATEGORY else (f"\n**Only {len(ss)} of the {S.STORES_PER_CATEGORY} target stores passed the "
                                                         "product check for this type** (see REPORT.md / status.md for why).")
    return ("\n".join(lines) or "No store passed the product check for this type.") + note


def build_recipes():
    out = [head("Store recipes: all 14 store types"),
           "Each store type: a recipe learned from real Shopify stores, then the example stores. A store is only listed under a type "
           "when its OWN products match that type (checked by code from its products.json or product sitemap: at least 40% and at "
           "least 3 of its products), or, for luxury / budget / single-product / big catalog, when its median price or product count "
           "fits and it is a real product store. Prices are compared without currency conversion (rough).\n"]
    written = "\n\n".join(filter(None, (part(f"recipes-{i}.md") for i in range(0, len(S.CATEGORIES), 3))))
    secs = {m.group(1).strip().lower(): m.group(2).strip() for m in re.finditer(r"(?ms)^##\s+(.+?)\n(.*?)(?=^##\s|\Z)", written)}
    for cid, label, *_ in S.CATEGORIES:
        body = secs.get(label.lower()) or next((v for k, v in secs.items() if label.split(" ")[0].lower() in k), None)
        out.append(f"## {label}\n")
        out.append(body or ("> The written recipe didn't finish. What the example stores show:\n\n" +
                            raw_findings([n for n in findings() if cid in (n.get("applies_to") or [])])))
        out.append("### The example stores and why they count [OBSERVED]\n" + examples_md(cid))
    return "\n\n".join(out) + "\n"


def build_pdp():
    rows = []
    for c in list(S.PRODUCT_CATS) + ["single"]:
        for s in cat_stores(c)[:6]:
            p, m = (s.get("analysis") or {}).get("pdp") or {}, s.get("pdp_measures") or {}
            if s.get("product_url"):
                rows.append(f"| {CATS[c][1]} | [{s['domain']}]({s['product_url']}) | {p.get('gallery') or '?'} | {p.get('variant_picker') or '?'} | "
                            f"{'yes' if m.get('mentions_size_guide') else 'no'} | {p.get('reviews_position') or ('yes' if m.get('mentions_reviews') else 'no')} | "
                            f"{'yes' if m.get('mentions_shipping') else 'no'} / {'yes' if m.get('mentions_returns') else 'no'} | "
                            f"{'yes' if ('Sticky add-to-cart' in (s.get('pdp_effects') or []) or p.get('sticky_add_to_cart') is True) else 'no'} |")
    table = (["| type | product page | gallery | variant picker | size guide | reviews | shipping / returns info | sticky add to cart |",
              "|---|---|---|---|---|---|---|---|"] + rows) if rows else []
    return (head("Product pages by product type") + "\n" + written_or("pdp.md", by_sub(findings(5), SUBS["pdp"]))
            + "\n\n## Product pages observed [OBSERVED]\n" + ("\n".join(table) if table else "No product pages were analysed.") + "\n")


def build_nav():
    rows = []
    for k, ss in nav_obs().items():
        for s in ss:
            rows.append(f"| {k} | [{s['domain']}]({s['link']}) | {s['products']} | {len(((s.get('menu') or {}).get('top_items')) or []) or '?'} | "
                        f"{s['header_links']} | {'yes' if s['mega_menu'] else 'no'} | {'yes' if s['predictive_search'] else 'no'} | "
                        f"{'yes' if (s.get('collection') or {}).get('filters') else 'no' if s.get('collection') else '?'} |")
    table = (["| catalog | store | products | top menu items | header links | mega menu | predictive search | filters |",
              "|---|---|---|---|---|---|---|---|"] + rows) if rows else []
    return (head("Navigation and finding products") + "\n" + written_or("nav.md", by_sub(findings(6), SUBS["nav"]))
            + "\n\n## Menus observed on the real stores [OBSERVED]\n" + ("\n".join(table) if table else "No stores were analysed.") + "\n")


def build_speed():
    tp = third_party_agg()
    tpt = (["| third party | stores | median blocking time | median size |", "|---|---|---|---|"] +
           [f"| {x['entity']} | {x['stores']} | {x['median_blocking_ms']} ms | {x['median_kb']} KB |" for x in tp]) if tp else []
    rows = psi_rows()
    return (head("Speed and mobile") + "\n" + written_or("speed.md", by_sub(findings(7), SUBS["speed"]))
            + "\n\n## PageSpeed on the real stores [OBSERVED]\nGoogle PageSpeed Insights, mobile, run by this study on each store's "
            "homepage. Real-user numbers come from Google's Chrome UX Report (p75) where the store has enough traffic.\n\n"
            + ("\n".join(rows) if rows else "PageSpeed could not be run (no data).") + "\n\n### Third-party scripts seen across the stores\n"
            + ("\n".join(tpt) if tpt else "No data.") + "\n\n## Measured on real stores\n" + stats_md(store_stats()) + "\n")


def summary():
    st = rjson(STATE, {}) or {}
    q = rjson(QUEUE, {"tasks": []})
    tag = lambda ns: {t: sum(n.get("tag") == t for n in ns) for t in TAGS}
    fs = findings()
    return {"stores_analysed": len(stores()), "stores_per_type": {c: cat_count(c) for c in CATS},
            "findings_per_topic": {GAP_NAMES[g]: len(findings(g)) for g in GAP_NAMES},
            "proven_per_topic": {GAP_NAMES[g]: sum(n.get("tag") == "PROVEN" for n in findings(g)) for g in GAP_NAMES},
            "ai_prompts_found": sum(1 for n in findings(1) if n.get("prompt")), "pagespeed_runs": sum(1 for s in stores() if s.get("psi")),
            "tags": {**tag(fs), "OBSERVED": sum(n.get("tag") == "OBSERVED" for n in fs) + len(stores())}, "blocked_sites": st.get("blocked", {}), "gemini_calls": st.get("calls", {}), "tavily_searches": st.get("tavily", {}),
            "youtube_api_units": st.get("yt_units", {}),
            "tasks": {s: sum(t["status"] == s for t in q["tasks"]) for s in ("done", "todo", "failed", "skipped")},
            "imported_from_round2": st.get("imported"), "links_removed_by_check": st.get("links_removed")}


def build_report():
    s = summary()
    rep = part("report.md") or ("# Growth Architect study, round 4: report (automatic version, the written report didn't finish)\n\n"
                                + "\n".join(f"- {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in s.items() if k != "blocked_sites"))
    extra = ["\n## Numbers (from the study's own files)", f"- Stores analysed: {s['stores_analysed']}; per store type (target 6): {s['stores_per_type']}",
             f"- Findings per topic: {s['findings_per_topic']}", f"- PROVEN findings per topic: {s['proven_per_topic']}",
             f"- AI prompts found: {s['ai_prompts_found']} | PageSpeed runs: {s['pagespeed_runs']}", f"- Tags: {s['tags']}",
             f"- Gemini calls: {s['gemini_calls']} | Tavily searches: {s['tavily_searches']} | YouTube API units: {s['youtube_api_units']}",
             f"- Links removed by the final link check: {s['links_removed_by_check'] or 0}"]
    if s["blocked_sites"]:
        extra.append("\n## Sites that refused this server (logged once, never retried)\n" + "\n".join(f"- {h}: {w}" for h, w in s["blocked_sites"].items()))
    return rep.rstrip() + "\n" + "\n".join(extra) + "\n"


def sources_md():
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
    out = ["## Sources used", "Every link below was opened by the study (page fetched or rendered, store pages fetched, video "
           "transcript read or video watched by Gemini) or, for round-2 findings, by round 2."]
    for gap in GAP_NAMES:
        g = [s for s in rows.values() if s.get("gap") == gap]
        g += [{"url": n["source_url"], "title": n.get("source_title")} for n in findings(gap) if n.get("round") == 2]
        uniq = {}
        for s in g:
            uniq.setdefault(lnorm(s["url"]), s)
        if uniq:
            out.append(f"### {GAP_NAMES[gap]} ({len(uniq)})\n" + "\n".join(f"- [{(s.get('title') or host(s['url']))[:100]}]({s['url']})"
                                                                         for s in uniq.values()))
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
    files = {"website-rules.md": build_rules(), "anti-slop.md": build_slop(), "colour.md": build_colour(),
             "category-recipes.md": build_recipes(), "product-pages.md": build_pdp(), "navigation.md": build_nav(), "speed.md": build_speed(),
             "human-builders.md": build_builders()}
    total = 0
    for name in list(files):
        files[name], n = link_check(files[name])
        total += n
    st["links_removed"] = total
    wjson(STATE, st)
    files["REPORT.md"], n = link_check(build_report())
    st["links_removed"] = total + n
    q = rjson(QUEUE, {"tasks": []})
    files["status.md"], _ = link_check(status_md(q, st) + "\n" + sources_md())
    for name, text in files.items():
        tmp = f"{R}/{name}.tmp"
        open(tmp, "w", encoding="utf-8").write(text)
        os.replace(tmp, f"{R}/{name}")
    with zipfile.ZipFile(ZIP + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
        for name in OUTPUTS:
            z.write(f"{R}/{name}", f"round4/{name}")
    os.replace(ZIP + ".tmp", ZIP)
    return total


# ---------------- status ----------------
def gaps_left():
    out = []
    for c in CATS:
        if cat_count(c) < S.STORES_PER_CATEGORY:
            out.append(f"{CATS[c][1]}: {cat_count(c)}/{S.STORES_PER_CATEGORY} example stores")
    for g in GAP_NAMES:
        fs = findings(g)
        if g != 4 and not fs:
            out.append(f"{GAP_NAMES[g]}: no findings yet")
        elif g in (3, 5, 6, 7) and not any(n.get("tag") == "PROVEN" for n in fs):
            out.append(f"{GAP_NAMES[g]}: no PROVEN (study / test / platform) finding yet")
    if not any(n.get("prompt") for n in findings(1)):
        out.append("Human builders: no exact AI prompt found yet")
    if not any(s.get("psi") for s in stores()):
        out.append("Speed: no PageSpeed run yet")
    return out


def status_md(q, st):
    start, rend, end = window(st)
    tasks = q["tasks"]
    phase = "research" if now() < rend else ("write-up" if now() < end else "finished")
    lines = [f"# Growth study round 4: status ({fmt(now())} Toronto)", "",
             f"- Phase: **{phase}** | started {fmt(start)} | research stops {fmt(rend)} | final files by {fmt(end)}",
             f"- Gemini calls ({KEYID} key, cap {DAILY_CAP}/quota day): " + (", ".join(f"{k.split()[-1]}: {v}" for k, v in sorted(st["calls"].items())) or "0")
             + f" | per topic: {st.get('gap_calls', {})}" + (" | research is on free fetching only today (the write-up's quota day)" if writeup_day(st) else ""),
             f"- Tavily searches (cap {S.TAVILY_PER_DAY}/day): " + (", ".join(f"{d}: {n}" for d, n in sorted(st["tavily"].items())) or "0")
             + f" | YouTube API units (cap {S.YT_UNITS_PER_DAY}/day): " + (", ".join(f"{d}: {n}" for d, n in sorted(st["yt_units"].items())) or "0"),
             f"- Backing off until {st['backoff_until'][:16]}" if st.get("backoff_until", "") > now().isoformat() else "- Rate limits: none active",
             "", "## Tasks done per topic", "| topic | done | left | skipped | failed | progress |", "|---|---|---|---|---|---|"]
    prog = {1: f"{len(findings(1))} findings, {sum(1 for n in findings(1) if n.get('prompt'))} AI prompts", 2: f"{len(findings(2))} findings",
            3: f"{len(findings(3))} findings", 4: f"{len(stores())} stores: " + ", ".join(f"{c} {cat_count(c)}/{S.STORES_PER_CATEGORY}" for c in CATS),
            5: f"{len(findings(5))} findings", 6: f"{len(findings(6))} findings",
            7: f"{len(findings(7))} findings, {sum(1 for s in stores() if s.get('psi'))} PageSpeed runs"}
    for g in GAP_NAMES:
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
              "", "## Gaps left"] + ([f"- {g}" for g in gaps_left()] or ["- none"])
    tried = {d: w for d, w in st.get("store_tried", {}).items() if w not in ("analysed", "collected")}
    lines += ["", f"## Stores rejected by the product check or unreachable ({len(tried)})"] + \
             ([f"- {d}: {w}" for d, w in list(tried.items())[-25:]] or ["- none"])
    lines += ["", f"## Blocked sites ({len(st['blocked'])})"] + ([f"- {h}: {w}" for h, w in list(st["blocked"].items())[-20:]] or ["- none"])
    lines += ["", "## Recent errors"] + ([f"- {e}" for e in st["errors"][-10:]] or ["- none"])
    lines += ["", "## Recent searches"] + ([f"- {s}" for s in st.get("searches", [])[-8:]] or ["- none"])
    return "\n".join(lines) + "\n"


def write_status(q, st, force=False, quiet=False):
    last = st.get("last_status")
    if not force and last and now() - datetime.datetime.fromisoformat(last) < datetime.timedelta(hours=6):
        return False
    text, _ = link_check(status_md(q, st) + "\n" + sources_md())
    open(STATUS, "w", encoding="utf-8").write(text)
    if not quiet:
        st["last_status"] = now().isoformat()
        logline(f"STATUS: {sum(t['status'] == 'done' for t in q['tasks'])}/{len(q['tasks'])} tasks, {len(stores())} stores, "
                f"{len(findings())} findings, {used_today(st)} Gemini calls today")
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
    st["finished"] = now().isoformat()
    n = build_final(st)
    save(q, st)
    write_status(q, st, force=True)
    save(q, st)
    open(f"{R}/FINISHED", "w").write(now().isoformat() + "\n")
    logline(f"FINISHED: outputs in {R}, zip {ZIP}, {n} unverifiable links removed")
    say(f"finished: {ZIP}")


def status():
    if not os.path.exists(STATE) or not os.path.exists(QUEUE):
        print("Round 4 has not been started yet (no ~/growth-research/round4/state.json).")
        return
    q, st = load()
    print(status_md(q, st))


def stoptime():
    st = rjson(STATE) or {}
    if st.get("started"):
        s, r, e = window(st)
        print(f"started {fmt(s)} | research stops {fmt(r)} | finished by {fmt(e)}")


if __name__ == "__main__":
    {"init": init, "chunk": chunk, "finish": finish, "status": status, "stoptime": stoptime}[sys.argv[1] if len(sys.argv) > 1 else "chunk"]()
