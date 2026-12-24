"""Growth Architect RESEARCH STUDY, ROUND 5 (24 hours, free Gemini only, zero Claude).

Goal: finish the 14 store-type style recipes Round 4 couldn't (6 real stores each), plus colour by category.
Round 4 rejected stores whose products.json / product sitemap was blocked. Round 5 does NOT need products.json: a store counts when its
homepage loads, robots.txt allows it, and the product cards on its homepage (or one collection page) match the category.
Candidate stores: Shopify Theme Store preset demos (from sitemap_theme_en.xml), Shopify's own "examples of ... stores" blog posts,
well-known brands, and Round 4's stores (re-checked the new way). Outputs in ~/growth-research/round5/: category-recipes.md,
colour-by-category.md, REPORT.md, status.md, zipped to ~/growth-research/round5.zip.

  study5.py init | chunk | finish | status | stoptime     (cron runs `chunk` every 20 minutes; see run_study5.sh)

Same rules as rounds 3-4 (built in):
- Free Gemini only, per-key daily cap, max 3 calls a chunk, 429/outage back-off, quota day resets 3 AM Toronto. Research 0-18 h,
  write-up 18-24 h. In 24 h research and write-up mostly share one quota day, so on the write-up's quota day research stops
  WRITEUP_RESERVE calls short of the cap: that share is the write-up's own. Every write-up job is retried; code-built files always exist.
- Tavily max 15 a day. robots.txt respected. 1 request per 5 seconds per site. Sites that refuse us are never retried.
- Tags set by code from the evidence source: PROVEN, EXPERT, OPINION, OBSERVED (what this study saw on live stores itself).
  Colour-psychology claims with no study or test behind them are marked MYTH by code.
- The final link check removes every link the study never fetched or saw in a fetched page / search result.
"""
import datetime, html, html.parser, json, os, re, shutil, statistics, subprocess, sys, time, urllib.error
import urllib.parse, urllib.request, zipfile
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gemini"))
sys.path.insert(0, HERE)
import gemini as G     # noqa: E402
import sources as S    # noqa: E402

TZ = ZoneInfo("America/Toronto")
R4 = os.path.expanduser(os.environ.get("STUDY4_DIR", "~/growth-research/round4"))
R = os.path.expanduser(os.environ.get("STUDY5_DIR", "~/growth-research/round5"))
QUEUE, STATE, STATUS, SOURCES = f"{R}/queue.json", f"{R}/state.json", f"{R}/status.md", f"{R}/sources.jsonl"
NOTES, WORK = f"{R}/notes", f"{R}/work"
PARTS, BACKUP, PENDING, SCREENS = f"{WORK}/parts", f"{WORK}/backup", f"{WORK}/stores", f"{WORK}/screens"
SEEN = f"{WORK}/seen_urls.txt"
LOG = os.path.expanduser("~/logs/study5.log")
OUTPUTS = ["REPORT.md", "category-recipes.md", "colour-by-category.md", "status.md"]
ZIP = os.path.join(os.path.dirname(R), "round5.zip")

HOURS, RESEARCH_HOURS = float(os.environ.get("STUDY5_HOURS", "24")), float(os.environ.get("STUDY5_RESEARCH_HOURS", "18"))
RESEARCH_KEY = os.environ.get("STUDY_KEY_KIND", "shared") == "research"
KEYID = "research" if RESEARCH_KEY else "shared"
DAILY_CAP = int(os.environ.get("STUDY5_DAILY_CAP") or ("150" if RESEARCH_KEY else "75"))
WRITEUP_RESERVE = int(os.environ.get("STUDY5_WRITEUP_RESERVE") or ("45" if RESEARCH_KEY else "30"))
MAX_CALLS = 3
CHUNK_SECONDS = 14 * 60
UA = "Mozilla/5.0 (compatible; GrowthArchitectResearch/5.0; public research, 1 req/5s; +https://github.com/omarjaradat2006-sudo/agent-hq)"
UA_TOKEN = "growtharchitectresearch"
SOCIAL = re.compile(r"(^|\.)(tiktok|facebook|instagram|linkedin|x|twitter|reddit|pinterest|youtube|youtu|quora)\.(com|be)$")
SOCIAL_OK = ("ads.tiktok.com", "business.tiktok.com", "support.tiktok.com", "newsroom.tiktok.com")
PLACEHOLDER = re.compile(r"(example\.(com|org)|verified\.com|yourstore|your-store|placeholder|domain\.com|website\.com|link\.com|url\.com)", re.I)
TAGS = ("PROVEN", "EXPERT", "OPINION", "OBSERVED")
T0 = time.time()
WEIGHTS = {1: 50, 2: 12}           # expected Gemini calls per gap: the scheduler keeps gaps in step
GAP_NAMES = {1: "Store-type recipes", 2: "Colour"}
CATS = {c[0]: c for c in S.CATEGORIES}
KEYS = ("finding", "detail", "numbers", "method", "tag", "label", "who", "source_url", "sub", "claim_kind", "applies_to")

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
    print(f"{time.strftime('%F %T')} study5: {m}", flush=True)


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




# ---------------- queue + state ----------------
def T(id, gap, kind, priority=1, **kw):
    return {"id": id, "gap": gap, "kind": kind, "priority": priority, "status": "todo", "attempts": 0, **kw}


def seed_tasks():
    out = [T("themes", 1, "theme_crawl", 0), T("shopify-blog", 1, "blog_index", 0)]
    for cid, label, kws, cands, dq in S.CATEGORIES:
        out.append(T(f"g1-discover-{cid}", 1, "discover", 0, cat=cid, q=dq, after=["shopify-blog"]))
        for i in range(1, 7):
            out.append(T(f"g1-store-{cid}-{i}", 1, "store", 1, cat=cid, after=[f"g1-discover-{cid}"]))
    for site in S.SITES:
        out.append(T(f"idx-{slug(site['host'])}", 2, "site_index", 0, site=site["host"]))
    out.append(T("colour-plan", 2, "read_plan", 0, after=[f"idx-{slug(s['host'])}" for s in S.SITES]))
    for i, urls in enumerate(S.SEED_READS):
        out.append(T(f"g2-seed-{i + 1}", 2, "read", 1, urls=urls))
    for qq in S.SEARCHES:
        out.append(T(f"g2-search-{slug(qq)}", 2, "search", 0, q=qq, take=2))
    return out


def fresh_state():
    return {"started": now().isoformat(timespec="seconds"), "calls": {}, "gap_calls": {}, "tavily": {}, "yt_units": {},
            "errors": [], "blocked": {}, "unreachable": {}, "chunks": 0, "assembly": {}, "imported": {}, "searches": [],
            "cands": {}, "found": {}, "demos": [], "r4_retry": [], "store_tried": {}}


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
    st["imported"] = import_round4(st)
    wjson(QUEUE, q); wjson(STATE, st)
    say(f"queue written: {len(q['tasks'])} starting tasks; round 4 import: {st['imported']}")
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


# ---------------- product cards from the homepage / one collection page (no products.json) ----------------
MONEY = re.compile(r"(?:US\$|CA\$|C\$|A\$|AU\$|NZ\$|[$£€])\s?(\d{1,3}(?:[,.\s]\d{3})*(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?)"
                   r"|(\d{1,3}(?:[,.]\d{3})*(?:[.,]\d{2})|\d+[.,]\d{2})\s?(?:USD|CAD|AUD|EUR|GBP|NZD|CHF|kr)\b")
SYMBOL_CUR = {"£": "GBP", "€": "EUR", "CA$": "CAD", "C$": "CAD", "A$": "AUD", "AU$": "AUD", "NZ$": "NZD", "US$": "USD"}
SKIP_HANDLE = re.compile(r"^(gift-?card|e-?gift|digital-gift|shipping-protection|route|insurance|donation|tip)", re.I)


def to_money(s):
    s = s.replace(" ", "").replace("\u00a0", "")
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{2}$", s) else s.replace(",", "")
    elif re.search(r"\.\d{3}$", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def strip_tags(x, keep_gaps=False):
    t = html.unescape(re.sub(r"(?is)<(script|style|svg)[^>]*>.*?</\1>|<[^>]+>", " ", x))
    return (re.sub(r"[ \t\r\f\v]*\n[\s]*|\s{3,}", "  ", t) if keep_gaps else re.sub(r"\s+", " ", t)).strip()


def cards(raw):
    """Product cards seen in a page's own HTML: links to /products/<handle> with the card's title and first price, plus any
    JSON-LD Product / ItemList data. Code only, no Gemini."""
    out = {}
    for m in re.finditer(r"""href=["']([^"']*?/products/([A-Za-z0-9][A-Za-z0-9\-_%.]*))["'#?]""", raw):
        hnd = urllib.parse.unquote(m.group(2)).lower()[:120]
        if SKIP_HANDLE.search(hnd):
            continue
        seg = raw[m.start():m.start() + 2500]
        a_end = seg.find("</a>")
        anchor = seg[:a_end] if a_end > 0 else seg[:600]                # the link's own attributes + inner HTML
        title = strip_tags(anchor[anchor.find(">") + 1:]) if ">" in anchor else ""
        for rx in (r'aria-label=["\']([^"\']{3,120})', r'title=["\']([^"\']{3,120})', r'alt=["\']([^"\']{3,120})'):
            if len(title) >= 3:
                break
            mm = re.search(rx, anchor)
            title = html.unescape(mm.group(1)) if mm else title
        if len(title) < 3 or len(title) > 160 or MONEY.search(title):
            title = ""
        price, sym = None, None
        pm = MONEY.search(strip_tags(seg[seg.find(">") + 1:])[:400])
        if pm:
            price = to_money(pm.group(1) or pm.group(2))
            lead = pm.group(0).replace(pm.group(1) or pm.group(2), "").strip()
            sym = SYMBOL_CUR.get(lead) or ("USD" if lead == "$" else lead.upper() if re.fullmatch(r"[A-Za-z]{3}", lead) else None)
        c = out.setdefault(hnd, {"h": hnd, "titles": [], "p": None, "c": None})
        if title and title not in c["titles"]:
            c["titles"].append(title[:120])
        if c["p"] is None and price:
            c["p"], c["c"] = price, sym
    for blob in re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', raw):
        try:
            data = json.loads(blob)
        except Exception:
            continue
        items = data if isinstance(data, list) else [data]
        for it in list(items):
            if isinstance(it, dict) and it.get("@type") == "ItemList":
                items += [x.get("item") or x for x in it.get("itemListElement") or [] if isinstance(x, dict)]
        for it in items:
            if isinstance(it, dict) and it.get("@type") == "Product" and it.get("name"):
                hnd = re.sub(r"[^a-z0-9]+", "-", str(it["name"]).lower()).strip("-")[:120]
                off = it.get("offers") or {}
                off = off[0] if isinstance(off, list) and off else off
                pr = to_money(str(off.get("price"))) if isinstance(off, dict) and off.get("price") is not None else None
                c = out.setdefault(hnd, {"h": hnd, "titles": [], "p": None, "c": None})
                if str(it["name"])[:120] not in c["titles"]:
                    c["titles"].append(str(it["name"])[:120])
                c["p"] = c["p"] or pr
    return [{"t": f"{' / '.join(c['titles'][:2])} | {c['h'].replace('-', ' ')}"[:300], "p": c["p"], "c": c.get("c"), "h": c["h"]}
            for c in out.values()]


def collection_count(raw, n_cards):
    """Product count shown on a collection page ('124 products'), else pages x cards. None when the page doesn't say."""
    nums = [int(x.replace(",", "")) for x in re.findall(r"(\d[\d,]{0,6})\s+(?:products|items|results|styles|produits|artikel)\b", raw, re.I)]
    nums = [n for n in nums if 0 < n < 100000]
    pages = [int(x) for x in re.findall(r"[?&]page=(\d+)", raw)]
    if nums:
        return max(nums), False
    if pages and n_cards:
        return max(pages) * n_cards, True
    return (n_cards, False) if n_cards else (None, False)


_KW_RX = {}


def kw_hits(cid, text):
    if cid not in _KW_RX:
        _KW_RX[cid] = [re.compile(r"(?<![a-z])" + re.escape(k) + r"(e?s)?(?![a-z])") for k in CATS[cid][2]]
    t = " " + str(text or "").lower().replace("_", " ") + " "
    return sum(1 for rx in _KW_RX[cid] if rx.search(t))


def store_categories(rec):
    """{category: reason} for every category this store's product cards qualify it for (empty = it counts nowhere).
    Product categories: >= 40% of its cards (and >= 3) match the category's product words; a card counts only for the
    categories where it matches most (a dog toy is a pet product, not a kids' toy). Positioning types also need the store to
    be a real product store (qualify for a product category): luxury / budget from the median card price; single-product and
    big catalog only when the store's own all-products page states (or pages through) its product count."""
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
            out[c] = f"{k} of the {n} product cards on its pages are {CATS[c][1].lower()} items ({round(100 * k / n)}%)"
    if not out:
        return {}
    prices = [p["p"] for p in prods if isinstance(p.get("p"), (int, float)) and p["p"] > 0]
    cur = rec.get("currency")
    if len(prices) >= 3 and cur in S.PRICE_CURRENCIES:
        med_p = statistics.median(prices)
        if med_p >= S.LUXURY_MEDIAN:
            out["luxury"] = f"median card price {round(med_p)} {cur or ''}".strip()
        if med_p <= S.BUDGET_MEDIAN:
            out["budget"] = f"median card price {round(med_p, 2)} {cur or ''}".strip()
    total = rec.get("product_count")
    if total and rec.get("count_from_all"):
        if 1 <= total <= S.SINGLE_MAX_PRODUCTS and not rec.get("count_estimated"):
            out["single"] = f"{total} product(s) on its all-products page"
        if total >= S.BIG_MIN_PRODUCTS:
            out["big"] = f"about {total} products (pages x cards)" if rec.get("count_estimated") else f"{total} products on its all-products page"
    return out


# ---------------- round 4 import: its stores (re-checked the new way) + its colour findings ----------------
def import_round4(st):
    got = {"store_candidates": 0, "retry_candidates": 0, "colour_findings": 0}
    for root, _, files in os.walk(f"{R4}/notes"):
        for f in files:
            n = rjson(os.path.join(root, f))
            if not n:
                continue
            if n.get("domain") and n.get("analysis"):
                for c in (n.get("categories") or {}):
                    if c in CATS and n["domain"] not in st["cands"].setdefault(c, []):
                        st["cands"][c].append(n["domain"]); got["store_candidates"] += 1
            elif n.get("gap") == 3 and n.get("finding") and str(n.get("source_url", "")).startswith("http") \
                    and not PLACEHOLDER.search(n["source_url"]):
                kind = "video" if yt_id(n["source_url"]) else "page"
                m = {k: n.get(k) for k in ("finding", "detail", "numbers", "method", "who", "first_party", "cited_source", "source_url",
                                           "source_title")}
                sub = "myth" if n.get("sub") == "myth" else ("ab-test" if n.get("sub") == "proven" else "other")
                n2 = {**m, "claim_kind": "myth-discussion" if sub == "myth" else None, "via": "round 4", "round": 4, "tag": tag_for(m, kind)}
                n2["label"] = myth_label({**n2, "sub": sub})
                save_note(2, sub, n2)
                got["colour_findings"] += 1
                mark_seen(n["source_url"])
    tried = (rjson(f"{R4}/state.json", {}) or {}).get("store_tried", {}) or {}
    for d, why in tried.items():
        if re.search(r"no products|doesn't fit|products json|product sitemap", why, re.I) and d not in st["r4_retry"]:
            st["r4_retry"].append(d); got["retry_candidates"] += 1
    return got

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
    for n in all_notes(1):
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
    """True on the quota day(s) the write-up runs in (hours 18-24 can cross the 3 AM reset)."""
    _, rend, end = window(st)
    return qday() in (qday(rend), qday(end - datetime.timedelta(minutes=1)))


def calls_allowed(st, writeup=False):
    """Research on the write-up's quota day stops WRITEUP_RESERVE calls short of the cap: that share is the write-up's own."""
    if st.get("backoff_until") and now().isoformat() < st["backoff_until"]:
        return 0
    cap = DAILY_CAP if writeup or not writeup_day(st) else DAILY_CAP - WRITEUP_RESERVE
    return max(0, min(MAX_CALLS, cap - used_today(st)))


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




# ---------------- GAP 1: live stores ----------------
def announcement(raw):
    """The announcement bar's own text (code: the Shopify section named announcement / the theme's announcement element)."""
    m = re.search(r'(?is)<(div|section|aside)[^>]+id="shopify-section-[^"]*announcement[^"]*"[^>]*>(.*?)(?=<(?:div|section|header)[^>]+'
                  r'id="shopify-section-|</header>|<header\b|<nav\b)', raw)
    sep = lambda x: strip_tags(re.sub(r"(?i)</(p|span|a|li|div|h\d)>|<br\s*/?>", "\n", x), keep_gaps=True)      # one message per element
    if not m:
        m = re.search(r'(?is)<(div|aside|p)[^>]+class="[^"]*(announcement|promo-bar|top-bar|marquee)[^"]*"[^>]*>(.*?)</\1>', raw)
        txt = sep(m.group(3)) if m else ""
    else:
        txt = sep(m.group(2))
    parts = list(dict.fromkeys(p.strip() for p in re.split(r"\s{2,}|\s[|•·]\s", txt) if len(p.strip()) > 3))
    return " | ".join(parts)[:300] or None


TRUST = [("Free shipping", r"free (shipping|delivery)"), ("Free returns / exchanges", r"free (returns?|exchanges?)|easy returns"),
         ("Money-back / guarantee", r"money[- ]back|guarantee"), ("Reviews / star rating", r"\breviews?\b|★|\bstars?\b|rated \d"),
         ("Press logos / 'as seen in'", r"as seen (in|on)|featured in|press"), ("Secure checkout / payment icons", r"secure (checkout|payment)|ssl"),
         ("Trial period", r"\d+[- ](day|night)s? (trial|risk[- ]free)"), ("Warranty", r"warranty"), ("Made in / origin", r"made in [A-Z][a-z]+"),
         ("Certifications (organic, vegan, cruelty-free, third-party tested)", r"organic|vegan|cruelty[- ]free|third[- ]party tested|nsf|gmp"),
         ("Customer count", r"\d[\d,.]*\+?\s?(k|m)?\s?(happy |satisfied )?customers")]


def collect_store(st, domain):
    """Everything that needs no Gemini: homepage (robots-checked), colours (+ roles, contrast), fonts, sections, effects, apps,
    announcement bar, trust signals, product cards (homepage, then one collection page), screenshots (desktop + phone)."""
    pend = f"{PENDING}/{slug(domain)}.json"
    rec = rjson(pend)
    if rec and rec.get("fetched", "") >= (now() - datetime.timedelta(hours=20)).isoformat():
        return rec
    g = get(st, f"https://{domain}/")
    if not g:
        st["store_tried"][domain] = "homepage unreachable / blocked / robots.txt"
        return None
    final, _, raw = g
    shopify = bool(re.search(r"cdn\.shopify\.com|Shopify\.theme|shopify-section|/cdn/shop/", raw))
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
    css_links = [urllib.parse.urljoin(final, u) for u in css_links]
    css_links = [u for u in css_links if host(u) in (host(final), "cdn.shopify.com") or "/cdn/shop/" in u]
    css_links.sort(key=lambda u: 0 if re.search(r"(base|theme|styles?|main|app)[.-]", u) else 1)
    css = inline
    for u in css_links[:2]:
        c = get(st, u, accept="text/css,*/*", maxbytes=1_500_000)
        if c:
            css += "\n" + c[2]
    page = parse_page(raw, final)
    blob = raw + "\n" + css[:400_000]
    home_cards = cards(raw)
    rec = {"domain": domain, "url": final, "fetched": now().isoformat(timespec="minutes"), "platform": "Shopify" if shopify else "other",
           "theme": theme, "currency": cur.group(1) if cur else None, "sections": sections(raw), "palette": palette(css),
           "css_roles": css_roles(inline + "\n" + css), "fonts": fonts(css, raw), "effects": detect(EFFECTS, blob), "apps": detect(APPS, raw),
           "announcement": announcement(raw), "trust_code": [n for n, rx in TRUST if re.search(rx, page["text"][:8000], re.I)],
           "measures": page_measures(raw, final, page["text"]), "text": page["text"][:5000], "home_cards": len(home_cards)}
    rec["currency_from"] = "Shopify setting" if rec["currency"] else None
    # one collection page: the all-products page (also gives the product count), else the first collection in the menu
    col_urls = [f"https://{host(final)}/collections/all"]
    first = re.search(r"""href=["'](/collections/(?!all\b)[a-z0-9][a-z0-9\-]*)["']""", raw)
    if first:
        col_urls.append(urllib.parse.urljoin(final, first.group(1)))
    col_cards, rec["collection"] = [], None
    for cu in col_urls:
        if len(home_cards) >= S.MIN_CARDS and "/collections/all" not in cu:
            break
        cg = get(st, cu)
        if cg and cards(cg[2]):
            col_cards = cards(cg[2])
            cnt, est = collection_count(cg[2], len(col_cards))
            rec["collection"] = {"url": cg[0], "cards": len(col_cards), "filters": bool(re.search(r"facets|filter\.v\.|filter\.p\.|data-filter|"
                                 r"filter-group|collection-filters|facet", cg[2], re.I)), "sort": "sort_by" in cg[2]}
            rec["product_count"], rec["count_estimated"] = cnt, est
            rec["count_from_all"] = "/collections/all" in cg[0]
            break
    merged = {p["h"]: p for p in col_cards}
    merged.update({p["h"]: p for p in home_cards})
    rec["prods"] = list(merged.values())[:200]
    if not rec["prods"]:
        st["store_tried"][domain] = "no product cards on its homepage or one collection page"
        wjson(pend, rec)
        return rec
    if not rec["currency"]:
        syms = [p["c"] for p in rec["prods"] if p.get("c")]
        if syms:
            rec["currency"], rec["currency_from"] = max(set(syms), key=syms.count), "price symbol on its product cards"
    pr = [p["p"] for p in rec["prods"] if p.get("p")]
    rec["price"] = {"min": min(pr), "median": round(statistics.median(pr), 2), "max": max(pr), "cards_with_price": len(pr)} if pr else None
    os.makedirs(SCREENS, exist_ok=True)
    rec["shots"] = {}
    for name, w, hgt in (("desktop", 1280, 2000), ("phone", 390, 1800)):
        if time.time() - T0 < CHUNK_SECONDS - 120:
            p = f"{SCREENS}/{slug(domain)}-{name}.png"
            if screenshot(st, final, p, w, hgt):
                rec["shots"][name] = p
    st["store_tried"][domain] = "collected"
    wjson(pend, rec)
    return rec


STORE_SCHEMA = (
    '{"stores": [{"domain": "...", '
    '"palette_roles": {"background": "#hex", "text": "#hex", "accent": "#hex", "button": "#hex", "button_text": "#hex"}, '
    '"heading_font": "one name from the fonts list or null", "body_font": "one name from the fonts list or null", '
    '"type_style": "serif / sans / display, weight, case, size feel", '
    '"hero": {"type": "single image / video / editorial text / slideshow / split image + text / product grid / other", '
    '"headline": "the EXACT hero headline words, or null", "cta": "exact button words or null"}, '
    '"section_order": ["the first 8 homepage sections top to bottom, plain words, e.g. hero, best sellers grid, reviews, brand story"], '
    '"product_card": "image ratio, hover, badges, quick add, stars, price style", '
    '"photo_style": "studio / lifestyle / flat lay / on-model / UGC / mixed, with detail", '
    '"navigation": "mega menu / dropdowns / flat links / hamburger only; how many top items; search style", '
    '"trust_signals": ["what the page shows: free shipping, reviews, guarantees, press logos..."], '
    '"spacing": "tight / balanced / airy", "copy_tone": "...", '
    '"patterns_to_learn": ["3 patterns worth learning (patterns, never copy the design)"]}]}')


def norm_txt(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def pool_for(st, cat):
    c = CATS[cat]
    demos = [d["host"] for d in st.get("demos", []) if cat in d.get("cats", [])]
    pool = st["cands"].get(cat, []) + demos + st.get("found", {}).get(cat, []) + c[3]
    if not c[2]:                               # positioning types: any real store can turn out to fit
        pool += [d for x in S.CATEGORIES for d in x[3]] + [d["host"] for d in st.get("demos", [])]
    pool += st.get("r4_retry", [])
    return list(dict.fromkeys(x.lower().removeprefix("www.") for x in pool))


def h_store(t, st, B, q):
    cat = t["cat"]
    need = S.STORES_PER_CATEGORY
    if cat_count(cat) >= need:
        t["skipped"] = True
        return [f"{cat} already has {cat_count(cat)} stores"]
    done = {s["domain"] for s in stores()}
    got, tries = [], 0
    for d in pool_for(st, cat):
        if len(got) >= 2 or tries >= 8 or time.time() - T0 > CHUNK_SECONDS - 200:
            break
        if d in done or st["store_tried"].get(d, "collected") != "collected" or d in st["blocked"]:
            continue
        tries += 1
        rec = collect_store(st, d)
        if not rec or not rec.get("prods"):
            continue
        cats = store_categories(rec)
        useful = [c for c in cats if cat_count(c) < need]
        if not useful:
            st["store_tried"][d] = (f"product cards don't fit {cat} (" + ("; ".join(f"{c}: {r}" for c, r in cats.items()) or
                                    f"its {len(rec['prods'])} cards match no category") + ")") if cat not in cats else \
                f"fits {', '.join(cats)} but those are full"
            continue
        rec["cats"] = cats
        got.append(rec)
    if not got:
        if tries == 0:
            t["skipped"] = True
        return [f"{cat}: no new store that fits ({tries} tried)"]
    parts = [{"text": "Describe the visual style of these real online stores for a designer learning patterns per store type. For each store "
                      "you get facts pulled by code from its public HTML/CSS (trust these), its visible homepage text and, when available, "
                      "screenshots (desktop, phone). palette_roles must use ONLY hex codes from that store's palette list; fonts ONLY from "
                      "its fonts list (else null). headline must be copied EXACTLY from the page text. Return ONLY JSON: " + STORE_SCHEMA}]
    for r in got:
        facts = {k: r.get(k) for k in ("domain", "platform", "theme", "sections", "palette", "css_roles", "fonts", "effects", "apps",
                                       "announcement", "trust_code", "price", "collection")}
        facts["sample_cards"] = [p["t"][:80] for p in r["prods"][:12]]
        parts.append({"text": f"\n=== STORE {r['domain']} ===\nFACTS: {json.dumps(facts, ensure_ascii=False)}\nHOMEPAGE TEXT: {r['text'][:3500]}"})
        for name in ("desktop", "phone"):
            p = (r.get("shots") or {}).get(name)
            if p and os.path.exists(p):
                parts.append({"text": f"[{r['domain']} screenshot: {name}]"})
                parts.append(G.image_part(p, "image/png"))
    data = G.parse_json(B.ask(1, parts, SYSTEM, heavy=True))
    by = {str(s.get("domain") or "").lower().removeprefix("www."): s for s in (data.get("stores") or []) if isinstance(s, dict)}
    out = []
    for r in got:
        a = by.get(r["domain"]) or (next(iter(by.values()), None) if len(got) == 1 else None)
        if not a:
            continue
        hexes = {p["hex"] for p in r["palette"]}
        roles = {k: v.lower() for k, v in (a.get("palette_roles") or {}).items() if isinstance(v, str) and v.lower() in hexes}
        roles.update(r.get("css_roles") or {})                        # the theme's own variable names win
        a["palette_roles"] = roles
        fl = {f.lower(): f for f in r["fonts"]}
        for k in ("heading_font", "body_font"):
            a[k] = fl.get(str(a.get(k) or "").lower())
        page_txt = norm_txt(r["text"])
        hero = a.get("hero") if isinstance(a.get("hero"), dict) else {}
        for k in ("headline", "cta"):
            if hero.get(k) and norm_txt(hero[k]) not in page_txt:
                hero[k] = None                                       # words that aren't on the page are dropped
        a["hero"] = hero
        a["section_order"] = [str(x)[:60] for x in (a.get("section_order") or [])][:8]
        con = {}
        if roles.get("text") and roles.get("background"):
            con["text_on_background"] = contrast(roles["text"], roles["background"])
        if roles.get("button") and roles.get("button_text"):
            con["button_text_on_button"] = contrast(roles["button_text"], roles["button"])
        if roles.get("button") and roles.get("background"):
            con["button_on_background"] = contrast(roles["button"], roles["background"])
        rec = {k: v for k, v in r.items() if k not in ("text", "prods", "cats")}
        src = next((d for d in st.get("demos", []) if d["host"] == r["domain"]), None)
        rec.update(analysis=a, categories=r["cats"], contrast=con, tag="OBSERVED", who="public store pages", source_url=r["url"],
                   sample_cards=[p["t"].split(" | ")[0][:80] for p in r["prods"][:8]], round=5,
                   found_via=("Shopify Theme Store preset demo: " + src["preset"]) if src else None)
        save_note(1, f"store-{slug(r['domain'])}", rec)
        add_source(r["url"], r["domain"], "store", 1, {"categories": list(r["cats"])})
        st["store_tried"][r["domain"]] = "analysed"
        out.append(f"{r['domain']} ({', '.join(r['cats'])})")
    return [f"{cat}: analysed {', '.join(out) or 'none'} ({tries} tried)"]


# ---------------- candidate sources: Theme Store preset demos, Shopify's blog, articles ----------------
def h_theme_crawl(t, st, B, q):
    """Shopify Theme Store preset pages from sitemap_theme_en.xml; each preset page links its demo store. The page text decides
    which store types the demo is a candidate for (the demo's own product cards still decide whether it counts). 0 Gemini calls."""
    todo = t.get("urls")
    if todo is None:
        locs = sitemap_locs(st, S.THEME_SITEMAP)
        todo = [u for u in locs if re.match(r"https://themes\.shopify\.com/themes/[a-z0-9-]+/presets/[a-z0-9-]+/?$", u)]
        todo = t["urls"] = todo[:S.THEME_PRESETS_MAX]
        if not todo:
            return ["theme sitemap gave no preset pages"]
    n, t_run = 0, time.time()
    have = {d["preset"] for d in st["demos"]}
    while todo and time.time() - T0 < CHUNK_SECONDS - 90 and time.time() - t_run < 330:
        u = todo.pop(0)
        if u in have:
            continue
        p = read_any(st, u, 200)                     # plain fetch, rendered with headless Chromium if the page is JavaScript-only
        if not p:
            continue
        demo = None
        for href, text, _ in p["links"]:
            h = host(href)
            if h.endswith(".myshopify.com") or ("demo" in str(text).lower() and h and "shopify.com" not in h and not SOCIAL.search(h)):
                demo = h
                break
        if not demo:
            continue
        tx = p["text"].lower()
        score = {c: sum(tx.count(k) for k in (CATS[c][2] or [])) for c in S.PRODUCT_CATS}
        cats = [c for c, s in sorted(score.items(), key=lambda x: -x[1]) if s][:2]
        if re.search(r"luxury|high[- ]end|premium", tx):
            cats.append("luxury")
        if re.search(r"large (catalog|inventory)|big catalog|many products", tx):
            cats.append("big")
        if re.search(r"single[- ]product|one product", tx):
            cats.append("single")
        st["demos"].append({"preset": u, "host": demo, "theme": re.sub(r"\s*[-|–].*$", "", p["title"]).strip(), "cats": cats})
        n += 1
    if todo:
        t["again"] = True
    return [f"themes: +{n} demo stores ({len(st['demos'])} found, {len(todo)} preset pages left)"]


def h_blog_index(t, st, B, q):
    """Shopify's own blog posts listing example stores ("examples of ... stores"), from shopify.com's sitemap. 0 Gemini calls."""
    urls = set()
    for sm in S.SHOPIFY_SITEMAPS:
        for u in sitemap_locs(st, sm, hint=lambda c: re.search(r"blog|sitemap\.xml$|en", c) is not None):
            pth = urllib.parse.urlsplit(u).path.lower()
            if host(u) == "shopify.com" and pth.startswith("/blog/") and any(w in pth for w in S.BLOG_WORDS):
                urls.add(u)
    by = {}
    for cid, label, kws, _, _ in S.CATEGORIES:
        words = (kws or []) + [label.split()[0].lower(), cid]
        sc = sorted(((sum(1 for w in words if re.search(r"(?<![a-z])" + re.escape(w.replace(" ", "-")) + r"(?![a-z])",
                                                         urllib.parse.urlsplit(u).path.lower())), u) for u in urls), reverse=True)
        by[cid] = [u for s, u in sc[:3] if s]
    wjson(f"{WORK}/shopify_blog.json", by)
    return [f"Shopify blog: {len(urls)} example-store posts, {sum(len(v) for v in by.values())} matched to store types"]


BAD_HOSTS = re.compile(r"(^|\.)(shopify\.com|shopifycdn\.net|google\.\w+|gstatic\.com|apple\.com|amazon\.\w+|wikipedia\.org|"
                       r"medium\.com|wordpress\.com|wix\.com|squarespace\.com|bigcommerce\.com|woocommerce\.com|github\.com|t\.co|bit\.ly|"
                       r"linktr\.ee|w3\.org|cloudflare\.com|gravatar\.com|doubleclick\.net|substack\.com|forbes\.com|nytimes\.com|"
                       r"vimeo\.com|spotify\.com|shopify\.dev|shopifypartners\.com)$")


def h_discover(t, st, B, q):
    """Free (no Gemini, no Tavily): Shopify's own example-store posts for this type first, then a free web search; the shop domains
    they link to become CANDIDATES. Each is still checked by code (homepage loads, its product cards fit) before it counts."""
    blog = (rjson(f"{WORK}/shopify_blog.json", {}) or {}).get(t["cat"], [])
    res, used = web_search(st, t["q"], free=True)
    urls = blog + sorted((u for _, u, _ in res), key=lambda u: 0 if host(u) == "shopify.com" else 1)
    found = st["found"].setdefault(t["cat"], [])
    read = 0
    for url in dict.fromkeys(urls):
        if read >= 4 or time.time() - T0 > CHUNK_SECONDS - 120:
            break
        h = host(url)
        if SOCIAL.search(h):
            continue
        p = read_page(st, url, 500)
        if not p:
            continue
        read += 1
        if h == "shopify.com":
            add_source(p["url"], p["title"], "web", 1, {"use": f"example stores for {t['cat']}"})
        for href, _, _ in p["links"]:
            d = host(href)
            if d and d != h and not d.endswith("." + h) and not SOCIAL.search(d) and not BAD_HOSTS.search(d) and "." in d \
                    and d not in found and len(found) < 40:
                found.append(d)
    return [f"discover {t['cat']} [{used}, {len(blog)} Shopify blog posts]: {read} pages read, {len(found)} candidate domains"]


# ---------------- GAP 2: colour evidence ----------------
SYSTEM = ("You are a meticulous research assistant for Growth Architect (an AI that builds Shopify store websites). Report ONLY what "
          "the given page, screenshot or data actually shows. Never invent numbers, names, quotes, stats, hex codes or links. If unsure, "
          "leave it out.")
COLOUR_SUBS = ["ab-test", "platform-data", "contrast-standard", "convention", "checkout-trust", "myth", "other"]
FINDING = ('{"page": 1, "finding": "one concrete claim or rule about colour on store websites", "detail": "context", '
           '"numbers": "exact figures from the source (ratios, % lift, sample size) or null", "method": "how the source got it: own A/B test '
           'of N visitors, usability study with N users, platform data, official standard, survey of N people... or null if it is just '
           'an opinion", "who": "named author or organisation, or null", "first_party": true if THIS source\'s own authors ran the test '
           'or own the data, false if they repeat someone else, "cited_source": "who they cite, or null", '
           '"claim_kind": "psychology (a colour causes a feeling or action, e.g. red = urgency) / test (an A/B or controlled result) / '
           'standard (accessibility rule) / convention (what a category usually does) / myth-discussion (the source explains a claim is a '
           'myth)", "applies_to": ["store types it is about, from: ' + ", ".join(CATS) + ', all"], "sub": "one of: ' + ", ".join(COLOUR_SUBS) + '"}')
TEST_WORDS = re.compile(r"\btest|experiment|a/b|split|study|survey|participants|users|visitors|sessions|sample|dataset|data from|measured", re.I)


def myth_label(n):
    """MYTH (set by code): a colour-psychology claim with no study or test behind it, or a claim the source itself calls a myth."""
    if n.get("claim_kind") == "myth-discussion" or n.get("sub") == "myth":
        return "MYTH-CHECK"                                          # the source discusses a myth (the finding says what is true)
    if n.get("claim_kind") == "psychology" and not (n.get("tag") == "PROVEN" or (TEST_WORDS.search(str(n.get("method") or ""))
                                                                                and re.search(r"\d", str(n.get("numbers") or "")))):
        return "MYTH"
    return None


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
    made, picks = 0, []
    for site in S.SITES:
        cand = sorted([(score(u, S.COLOUR_URL_WORDS), u) for u in idx.get(site["host"], [])], reverse=True)
        picks += [u for s, u in cand[:S.COLOUR_PAGES_PER_SITE] if s >= 3]
    for i in range(0, len(picks), 2):
        made += add_task(q, T(f"g2-read-colour-{i // 2 + 1}", 2, "read", 1, urls=picks[i:i + 2]))
    return [f"colour read plan: {made} read tasks"]


def h_read(t, st, B, q):
    pages = [p for p in (read_any(st, u) for u in t["urls"]) if p]
    if not pages:
        return ["no page readable"]
    body = "\n\n".join(f"=== PAGE {i + 1}: {p['url']} | {p['title']} | published {p['date'] or 'unknown'} ===\n{p['text'][:18000]}"
                       for i, p in enumerate(pages))
    d = G.parse_json(B.ask(2, "Topic: colour on store websites. What is actually PROVEN (A/B tests, platform data, accessibility "
                              "standards with their exact contrast ratios, one consistent button colour, colour and trust in checkout, "
                              "category conventions) versus popular colour-psychology claims (e.g. 'red makes people buy') and whether any "
                              f"study is behind them.\nReturn ONLY JSON: {{\"findings\": [{FINDING}]}}\nMax 10 findings per page; an "
                              f"empty list if a page has nothing useful.\n\n{body}", SYSTEM))
    kept = 0
    alltext = " ".join(p["text"].lower() for p in pages)
    for f in d.get("findings") or []:
        if not isinstance(f, dict) or len(str(f.get("finding") or "")) < 15:
            continue
        try:
            p = pages[int(f.get("page") or 1) - 1]
        except (ValueError, IndexError, TypeError):
            p = pages[0]
        n = {"finding": f["finding"], "detail": f.get("detail"), "numbers": f.get("numbers"), "method": f.get("method"), "who": f.get("who"),
             "first_party": f.get("first_party") is True, "cited_source": f.get("cited_source"), "source_url": p["url"],
             "source_title": p["title"], "date": p["date"] or None, "via": "page-read", "round": 5,
             "claim_kind": f.get("claim_kind") if f.get("claim_kind") in ("psychology", "test", "standard", "convention", "myth-discussion") else None,
             "applies_to": [c for c in (f.get("applies_to") or ["all"]) if c in CATS or c == "all"] or ["all"]}
        if n["numbers"] and not any(x in alltext for x in re.findall(r"\d[\d.,]*", str(n["numbers"]))[:1]):
            n["numbers"] = None                                     # a number that isn't on the page is dropped
        n["tag"] = tag_for(n, "page")
        sub = f.get("sub") if f.get("sub") in COLOUR_SUBS else "other"
        n["label"] = myth_label({**n, "sub": sub})
        save_note(2, sub, n); kept += 1
    for p in pages:
        add_source(p["url"], p["title"], "web", 2)
    return [f"read {len(pages)} page(s): {kept} findings"]


def h_search(t, st, B, q):
    res, used = web_search(st, t["q"])
    keep = []
    for title, url, _ in res:
        h = host(url)
        if SOCIAL.search(h) and not any(h.endswith(x) for x in SOCIAL_OK):
            continue
        keep.append(url)
    keep = keep[:t.get("take", 2)]
    if keep:
        add_task(q, T(t["id"] + "-read", 2, "read", 1, urls=keep))
    return [f"search [{used}]: {len(res)} results, {len(keep)} to read"]


HANDLERS = {"theme_crawl": (h_theme_crawl, 0), "blog_index": (h_blog_index, 0), "discover": (h_discover, 0), "store": (h_store, 1),
            "site_index": (h_site_index, 0), "read_plan": (h_read_plan, 0), "read": (h_read, 1), "search": (h_search, 0)}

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


# ---------------- measured by code across the studied stores ----------------
def med(x, nd=1):
    x = [v for v in x if isinstance(v, (int, float))]
    return round(statistics.median(x), nd) if x else None


def share(ss, fn):
    vals = [fn(s) for s in ss]
    vals = [v for v in vals if v is not None]
    return f"{sum(1 for v in vals if v)} of {len(vals)}" if vals else "n/a"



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
    return "\n".join(f"- {'**MYTH:** ' if n.get('label') == 'MYTH' else ''}{n['finding']}" + (f" ({n['numbers']})" if n.get("numbers") else "")
                     + f" [{n['tag']}]({n['source_url']})"
                     for n in notes[:80])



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




# ---------------- write-up (hours 18-24): 10 Gemini jobs, each retried; code-built files always exist ----------------
RULES = ("Write plain, direct English for a non-technical store owner, precise enough for an AI website builder to follow exactly. Use "
         "ONLY the data given. Put the source link after every sourced point as [PROVEN](url) / [EXPERT](url) / [OPINION](url) / "
         "[OBSERVED](url) using the tag given. PROVEN = a big study, A/B test, platform data or standard with a number, from the people "
         "who ran it; EXPERT = a named practitioner; OBSERVED = what this study saw on live stores itself; OPINION = the rest. A finding "
         "labelled MYTH is a colour-psychology claim with no study behind it: always write the word MYTH next to it. Never invent "
         "numbers, names, stores, hex codes or links. Where there is no sourced data write 'No sourced data found' with no link. Return "
         "Markdown only, no preamble.")

def store_brief(s):
    a = s.get("analysis") or {}
    return {"domain": s["domain"], "link": s["source_url"], "why_this_category": s.get("categories"), "platform": s.get("platform"),
            "theme": (s.get("theme") or {}).get("schema_name") or (s.get("theme") or {}).get("name"), "found_via": s.get("found_via"),
            "palette_roles": a.get("palette_roles"), "contrast": s.get("contrast"), "fonts": s.get("fonts"),
            "heading_font": a.get("heading_font"), "body_font": a.get("body_font"), "type_style": a.get("type_style"), "hero": a.get("hero"),
            "section_order": a.get("section_order"), "product_card": a.get("product_card"), "photo_style": a.get("photo_style"),
            "navigation": a.get("navigation"), "trust_signals": a.get("trust_signals"), "trust_code": s.get("trust_code"),
            "announcement": s.get("announcement"), "price": s.get("price"), "spacing": a.get("spacing"), "copy_tone": a.get("copy_tone"),
            "effects": s.get("effects"), "patterns": a.get("patterns_to_learn")}


def asm_recipes(i, B):
    cats = S.CATEGORIES[i:i + 2]
    data = []
    for cid, label, *_ in cats:
        rel = [n for n in findings(2) if cid in (n.get("applies_to") or [])][:15]
        data.append({"type": cid, "label": label, "example_stores": [store_brief(s) for s in cat_stores(cid)][:8],
                     "colour_findings_for_this_type": [{k: n.get(k) for k in ("finding", "numbers", "tag", "label", "source_url")} for n in rel]})
    text = B.ask(1, f"{RULES}\nWrite a complete style recipe for EACH store type below, learned from its real example stores (patterns "
                    "shared by several stores, never a copy of one store). For each: '## <label>' then '### Palette' (background / text / "
                    "accent / button with the real hex codes and which stores use them), '### Fonts' (heading + body, named from the "
                    "stores), '### Hero' (single image / video / editorial text: which the stores use, what the headline says, the one call "
                    "to action), '### Section order' (the first 8 homepage sections, numbered, the most common order), '### Product card', "
                    "'### Photo style' (studio / lifestyle / flat lay...), '### Navigation', '### Trust signals', '### Announcement bar' "
                    "(what the real stores put there, quoted), '### Never do for this type'. Say how many example stores support each "
                    "pattern (e.g. '4 of 6 stores') and tag them [OBSERVED](store link). Keep every link exactly as given.\n\n"
                    + json.dumps(data, ensure_ascii=False)[:95000], SYSTEM, json_out=False, lite=False)
    wpart(f"recipes-{i}.md", text)
    return f"recipes {', '.join(c[0] for c in cats)}"


def palettes(cat):
    out = []
    for s in cat_stores(cat):
        r = (s.get("analysis") or {}).get("palette_roles") or {}
        out.append({"domain": s["domain"], "link": s["source_url"], "roles": r, "contrast": s.get("contrast"),
                    "all_colours": [p["hex"] for p in s.get("palette") or []][:8],
                    "families": {k: hue_family(v) for k, v in r.items()}})
    return out


def asm_colour_evidence(i, B):
    text = B.ask(2, f"{RULES}\nWrite the evidence half of colour-by-category.md: '## What is actually proven' (A/B tests and platform data "
                    "on button colour, contrast ratios from the standards, one consistent button colour, colour and trust in checkout; each "
                    "with who ran it and the numbers), '## Myths' (every colour-psychology claim labelled MYTH: the claim, then 'No study "
                    "found' or what the evidence really says, linking the source that discusses it), '## Rules for every store' (numbered, "
                    "from the PROVEN items only).\n\nFINDINGS:\n" + brief(findings(2), limit=80000), SYSTEM, json_out=False, lite=False)
    wpart("colour-evidence.md", text)
    return "colour evidence"


def asm_colour_cats(i, B):
    pal = {CATS[c][1]: palettes(c) for c in CATS}
    text = B.ask(2, f"{RULES}\nWrite the per-category half of colour-by-category.md: for EACH store type below '### <type>': which "
                    "colours the real stores in that type actually use (background / text / accent / button, with their exact hex codes and "
                    "colour families, e.g. '4 of 6 use an off-white background'), their text and button contrast, then 2-3 palette rules "
                    "for that type. Tag each store [OBSERVED](link). A type with no stores: 'No sourced data found'.\n\n"
                    "PALETTES OF THE REAL STORES:\n" + json.dumps(pal, ensure_ascii=False)[:90000], SYSTEM, json_out=False, lite=False)
    wpart("colour-cats.md", text)
    return "colour by category"


def asm_report(i, B):
    summ = summary()
    parts_txt = "\n\n".join(f"=== {n} ===\n{(part(n) or '')[:4000]}" for n in
                            ["colour-evidence.md", "colour-cats.md"] + [f"recipes-{i}.md" for i in range(0, len(S.CATEGORIES), 2)] if part(n))
    text = B.ask(1, f"{RULES}\nWrite REPORT.md for Omar, readable in 5 minutes: '# Growth Architect study, round 5: report', a 3-line "
                    "summary, '## What the 14 store types have in common' (numbered, each with OBSERVED links), '## Biggest differences "
                    "between store types', '## Colour: proven vs myth' (short), '## What is still missing and why' (honest: store types "
                    "with fewer than 6 stores, blocked sites), '## How much to trust this'. Use the SUMMARY numbers exactly.\n\n"
                    f"SUMMARY: {json.dumps(summ, ensure_ascii=False)[:12000]}\n\nWRITTEN PARTS:\n{parts_txt[:60000]}",
                 SYSTEM, json_out=False, lite=False)
    wpart("report.md", text)
    return "report"


ASM_JOBS = [("recipes", i) for i in range(0, len(S.CATEGORIES), 2)] + [("colour_evidence", 0), ("colour_cats", 0), ("report", 0)]
ASM_FN = {"recipes": asm_recipes, "colour_evidence": asm_colour_evidence, "colour_cats": asm_colour_cats, "report": asm_report}
ASM_TRIES = 4


def assembly_chunk(st):
    a = st["assembly"]
    did = []
    if not a.get("fallback"):
        build_final(st); a["fallback"] = True; did.append("first full set of files written from saved notes")
    B = Budget(st, calls_allowed(st, writeup=True), writeup=True)
    _, _, end = window(st)
    for kind, key in ASM_JOBS:
        jid = f"{kind}:{key}"
        if a.get(jid) == "done" or a.get(jid + ":tries", 0) >= ASM_TRIES:
            continue
        if kind == "report" and any(a.get(f"{k}:{v}") != "done" and a.get(f"{k}:{v}:tries", 0) < ASM_TRIES
                                    for k, v in ASM_JOBS if k != "report") and now() < end - datetime.timedelta(hours=1, minutes=30):
            continue                       # the report goes last (but is written in the final 90 minutes no matter what)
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
FAMILIES = [(15, "red"), (40, "orange"), (65, "yellow"), (160, "green"), (195, "teal"), (250, "blue"), (290, "purple"), (335, "pink"), (360, "red")]


def hue_family(h):
    try:
        r, g, b = rgb(h)
    except Exception:
        return None
    hue, sat = hue_sat(h)
    light = (max(r, g, b) + min(r, g, b)) / 510
    if sat < 0.12 or hue is None:
        return "white" if light > 0.985 else "off-white" if light > 0.88 else "black" if light < 0.06 else "near-black" if light < 0.15 else "grey"
    if light > 0.87:
        return "off-white / cream"
    if light < 0.1 or (light < 0.2 and sat < 0.3):
        return "near-black"
    if light < 0.3:
        name = next(n for limit, n in FAMILIES if hue <= limit)
        return f"dark {name}"
    if 15 <= hue <= 45 and light < 0.45:
        return "brown"
    return next(name for limit, name in FAMILIES if hue <= limit)


def palette_md(cat):
    ss = cat_stores(cat)
    if not ss:
        return "No store passed the product check for this type."
    rows = ["| store | background | text | accent | button | button label | text contrast | button contrast |", "|---|---|---|---|---|---|---|---|"]
    fam = {}
    for s in ss:
        r, c = (s.get("analysis") or {}).get("palette_roles") or {}, s.get("contrast") or {}
        cell = lambda k: f"{r[k]} ({hue_family(r[k])})" if r.get(k) else "?"
        rows.append(f"| [{s['domain']}]({s['source_url']}) | {cell('background')} | {cell('text')} | {cell('accent')} | {cell('button')} | "
                    f"{cell('button_text')} | {c.get('text_on_background', '?')} | {c.get('button_text_on_button', '?')} |")
        for k in ("background", "button"):
            if r.get(k):
                fam.setdefault(k, {}).setdefault(hue_family(r[k]), 0)
                fam[k][hue_family(r[k])] += 1
    summ = "; ".join(f"{k}: " + ", ".join(f"{n} {f}" for f, n in sorted(v.items(), key=lambda x: -x[1])) for k, v in fam.items())
    return "\n".join(rows) + (f"\n\nColour families (counted by code): {summ}." if summ else "")


def build_colour():
    tables = "\n\n".join(f"### {CATS[c][1]}\n{palette_md(c)}" for c in CATS)
    ev = part("colour-evidence.md") or ("> The written evidence section didn't finish; the sourced findings are below.\n\n" + raw_findings(findings(2)))
    cats_txt = part("colour-cats.md") or "> The written per-category section didn't finish; the measured tables below are complete."
    return (head("Colour by store type: what real stores use, what is proven, what is myth") + "\n" + ev + "\n\n## What each store type "
            "actually uses\n" + cats_txt + "\n\n## The real stores' colours [OBSERVED]\nHex codes read by code from each store's own CSS (the "
            "role from the theme's variable names where it names them, else Gemini picked the role from the store's own colour list). "
            "Contrast = WCAG 2 ratio computed by code (4.5:1 is the minimum for body text). Colour family named by code from the hex.\n\n"
            + tables + "\n")


def examples_md(cat):
    ss = cat_stores(cat)
    lines = []
    for s in ss:
        a = s.get("analysis") or {}
        r = a.get("palette_roles") or {}
        lines.append(f"- [{s['domain']}]({s['source_url']}) [OBSERVED]: {s['categories'].get(cat)}"
                     + (f"; {s['found_via']}" if s.get("found_via") else "")
                     + f"\n  - Palette: background {r.get('background', '?')}, text {r.get('text', '?')}, accent {r.get('accent', '?')}, "
                       f"button {r.get('button', '?')}"
                     + f"\n  - Fonts: {a.get('heading_font') or '?'} (headings), {a.get('body_font') or '?'} (body); all found: "
                       f"{', '.join(s.get('fonts') or []) or 'none named'}"
                     + f"\n  - Hero: {(a.get('hero') or {}).get('type') or '?'}"
                     + ((' ("' + a["hero"]["headline"] + '")') if (a.get("hero") or {}).get("headline") else "")
                     + f"\n  - Sections (first 8): {', '.join(a.get('section_order') or []) or ', '.join((s.get('sections') or [])[:8]) or '?'}"
                     + f"\n  - Product card: {a.get('product_card') or '?'}\n  - Photo style: {a.get('photo_style') or '?'}"
                     + f"\n  - Navigation: {a.get('navigation') or '?'}"
                     + f"\n  - Trust signals: {', '.join(dict.fromkeys((a.get('trust_signals') or []) + (s.get('trust_code') or []))) or 'none seen'}"
                     + "\n  - Announcement bar: " + (f"\"{s['announcement']}\"" if s.get("announcement") else "none"))
    note = "" if len(ss) >= S.STORES_PER_CATEGORY else (f"\n\n**Only {len(ss)} of the {S.STORES_PER_CATEGORY} target stores passed the "
                                                         "product check for this type** (status.md lists every store tried and why it didn't count).")
    return ("\n".join(lines) or "No store passed the product check for this type.") + note


def build_recipes():
    out = [head("Store-type style recipes: all 14 store types"),
           "Each store type: a written recipe learned from real stores, then its example stores with everything the study recorded. A "
           "store is only listed under a type when its homepage loaded, robots.txt allowed it, and the product cards on its homepage (or "
           "one collection page) match that type: at least 40% and at least 3 of the cards (checked by code). Luxury / budget use the "
           "median card price (no currency conversion, rough); single-product / big catalog use the product count on the store's own "
           "all-products page.\n"]
    written = "\n\n".join(filter(None, (part(f"recipes-{i}.md") for i in range(0, len(S.CATEGORIES), 2))))
    secs = {m.group(1).strip().lower(): m.group(2).strip() for m in re.finditer(r"(?ms)^##\s+(.+?)\n(.*?)(?=^##\s|\Z)", written)}
    for cid, label, *_ in S.CATEGORIES:
        body = secs.get(label.lower()) or next((v for k, v in secs.items() if label.split(" ")[0].lower() in k), None)
        out.append(f"## {label}\n")
        out.append(body or "> The written recipe for this type didn't finish; everything recorded about its example stores is below.")
        out.append("### The example stores [OBSERVED]\n" + examples_md(cid))
    return "\n\n".join(out) + "\n"


def summary():
    st = rjson(STATE, {}) or {}
    q = rjson(QUEUE, {"tasks": []})
    fs = findings(2)
    return {"stores_analysed": len(stores()), "stores_per_type": {c: cat_count(c) for c in CATS},
            "theme_demo_stores_found": len(st.get("demos", [])), "theme_demo_stores_counted": sum(1 for s in stores() if s.get("found_via")),
            "colour_findings": len(fs), "colour_tags": {t: sum(n.get("tag") == t for n in fs) for t in TAGS},
            "colour_myths": sum(n.get("label") == "MYTH" for n in fs), "blocked_sites": st.get("blocked", {}), "gemini_calls": st.get("calls", {}),
            "tavily_searches": st.get("tavily", {}), "stores_rejected": sum(1 for w in st.get("store_tried", {}).values() if w not in ("analysed", "collected")),
            "tasks": {s: sum(t["status"] == s for t in q["tasks"]) for s in ("done", "todo", "failed", "skipped")},
            "imported_from_round4": st.get("imported"), "links_removed_by_check": st.get("links_removed")}


def build_report():
    s = summary()
    rep = part("report.md") or ("# Growth Architect study, round 5: report (automatic version, the written report didn't finish)\n\n"
                                + "\n".join(f"- {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in s.items() if k != "blocked_sites"))
    extra = ["\n## Numbers (from the study's own files)", f"- Stores analysed: {s['stores_analysed']}; per store type (target 6): {s['stores_per_type']}",
             f"- Theme Store preset demos found: {s['theme_demo_stores_found']}, counted: {s['theme_demo_stores_counted']}",
             f"- Stores tried that didn't count: {s['stores_rejected']} (reasons in status.md)",
             f"- Colour findings: {s['colour_findings']} {s['colour_tags']}, marked MYTH: {s['colour_myths']}",
             f"- Gemini calls: {s['gemini_calls']} | Tavily searches: {s['tavily_searches']}",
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
            rows.setdefault(lnorm(s["url"]), s)
    except FileNotFoundError:
        pass
    out = ["## Sources used", "Every link below was opened by the study (page fetched, store homepage fetched) or, for round-4 "
           "findings, by round 4."]
    for gap in GAP_NAMES:
        g = [s for s in rows.values() if s.get("gap") == gap]
        g += [{"url": n["source_url"], "title": n.get("source_title")} for n in findings(gap) if n.get("round") == 4]
        uniq = {}
        for s in g:
            uniq.setdefault(lnorm(s["url"]), s)
        if uniq:
            out.append(f"### {GAP_NAMES[gap]} ({len(uniq)})\n" + "\n".join(f"- [{(s.get('title') or host(s['url']))[:100]}]({s['url']})"
                                                                         for s in uniq.values()))
    return "\n\n".join(out) + "\n"


def build_final(st):
    os.makedirs(R, exist_ok=True)
    files = {"category-recipes.md": build_recipes(), "colour-by-category.md": build_colour()}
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
            z.write(f"{R}/{name}", f"round5/{name}")
    os.replace(ZIP + ".tmp", ZIP)
    return total


# ---------------- status ----------------
def gaps_left():
    out = [f"{CATS[c][1]}: {cat_count(c)}/{S.STORES_PER_CATEGORY} example stores" for c in CATS if cat_count(c) < S.STORES_PER_CATEGORY]
    fs = findings(2)
    if not fs:
        out.append("Colour: no findings yet")
    elif not any(n.get("tag") == "PROVEN" for n in fs):
        out.append("Colour: no PROVEN (test / platform / standard) finding yet")
    return out


def status_md(q, st):
    start, rend, end = window(st)
    tasks = q["tasks"]
    phase = "research" if now() < rend else ("write-up" if now() < end else "finished")
    lines = [f"# Growth study round 5: status ({fmt(now())} Toronto)", "",
             f"- Phase: **{phase}** | started {fmt(start)} | research stops {fmt(rend)} | final files by {fmt(end)}",
             f"- Gemini calls ({KEYID} key, cap {DAILY_CAP}/quota day, {WRITEUP_RESERVE} kept for the write-up on its quota day): "
             + (", ".join(f"{k.split()[-1]}: {v}" for k, v in sorted(st["calls"].items())) or "0") + f" | per topic: {st.get('gap_calls', {})}",
             f"- Tavily searches (cap {S.TAVILY_PER_DAY}/day): " + (", ".join(f"{d}: {n}" for d, n in sorted(st["tavily"].items())) or "0"),
             f"- Theme Store preset demos found: {len(st.get('demos', []))}",
             f"- Backing off until {st['backoff_until'][:16]}" if st.get("backoff_until", "") > now().isoformat() else "- Rate limits: none active",
             "", "## Tasks done per topic", "| topic | done | left | skipped | failed | progress |", "|---|---|---|---|---|---|"]
    prog = {1: f"{len(stores())} stores: " + ", ".join(f"{c} {cat_count(c)}/{S.STORES_PER_CATEGORY}" for c in CATS),
            2: f"{len(findings(2))} findings ({sum(n.get('label') == 'MYTH' for n in findings(2))} MYTH)"}
    for g in GAP_NAMES:
        ts = [t for t in tasks if t["gap"] == g]
        c = lambda s: sum(t["status"] == s for t in ts)
        lines.append(f"| {g}. {GAP_NAMES[g]} | {c('done')} | {c('todo') + c('running')} | {c('skipped')} | {c('failed')} | {prog[g]} |")
    if phase != "research":
        a = st.get("assembly", {})
        lines += ["", "## Write-up", ", ".join(f"{k}:{v} {'done' if a.get(f'{k}:{v}') == 'done' else 'tries ' + str(a.get(f'{k}:{v}:tries', 0))}"
                                               for k, v in ASM_JOBS)]
    lines += ["", "## Gaps left"] + ([f"- {g}" for g in gaps_left()] or ["- none"])
    tried = {d: w for d, w in st.get("store_tried", {}).items() if w not in ("analysed", "collected")}
    lines += ["", f"## Stores tried that didn't count ({len(tried)})"] + ([f"- {d}: {w}" for d, w in tried.items()] or ["- none"])
    lines += ["", f"## Blocked sites ({len(st['blocked'])})"] + ([f"- {h}: {w}" for h, w in list(st["blocked"].items())[-30:]] or ["- none"])
    lines += ["", "## Recent errors"] + ([f"- {e}" for e in st["errors"][-10:]] or ["- none"])
    return "\n".join(lines) + "\n"


def write_status(q, st, force=False):
    last = st.get("last_status")
    if not force and last and now() - datetime.datetime.fromisoformat(last) < datetime.timedelta(hours=4):
        return False
    text, _ = link_check(status_md(q, st) + "\n" + sources_md())
    open(STATUS, "w", encoding="utf-8").write(text)
    st["last_status"] = now().isoformat()
    logline(f"STATUS: {sum(t['status'] == 'done' for t in q['tasks'])}/{len(q['tasks'])} tasks, {len(stores())} stores, "
            f"{len(findings(2))} colour findings, {used_today(st)} Gemini calls today")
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
                   + (f", backing off until {st['backoff_until'][11:16]}" if st.get("backoff_until", "") > now().isoformat() else "") + ")"]
    save(q, st)
    if write_status(q, st) and now() < rend:
        build_final(st)                                # every 4 h: a usable set of files even if the server dies later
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
        print("Round 5 has not been started yet (no ~/growth-research/round5/state.json).")
        return
    q, st = load()
    print(status_md(q, st).split("## Stores tried that didn't count")[0])


def stoptime():
    st = rjson(STATE) or {}
    if st.get("started"):
        s, r, e = window(st)
        print(f"started {fmt(s)} | research stops {fmt(r)} | finished by {fmt(e)}")


if __name__ == "__main__":
    {"init": init, "chunk": chunk, "finish": finish, "status": status, "stoptime": stoptime}[sys.argv[1] if len(sys.argv) > 1 else "chunk"]()
