"""Tiny Gemini API client (stdlib only). Key comes from the GEMINI_API_KEY environment variable.

Quota guard (Nov 30 2026): every generateContent call is counted per REAL key (the one actually sent, not the env var)
per quota day (midnight Pacific = 3 AM Toronto) in ~/logs/gemini_usage.json. A model that answers "out of daily quota"
(PerDay, or the plain "You exceeded your current quota") is skipped for the rest of that day on that key, so a job no
longer burns 12 refused calls walking the whole model list twice. `usage_today()` / `key_hash()` are used by
agents/gemini/research.py to slow research down before a key hits its cap.
"""
import io, json, os, re, time, hashlib, datetime, urllib.request, urllib.error, urllib.parse
from zoneinfo import ZoneInfo

BASE = "https://generativelanguage.googleapis.com/v1beta"
KEY = (os.environ.get("GEMINI_API_KEY") or "").strip()
_model = None


USAGE = os.path.expanduser(os.environ.get("GEMINI_USAGE_FILE", "~/logs/gemini_usage.json"))
PT = ZoneInfo("America/Los_Angeles")          # free daily quotas reset at midnight Pacific (3 AM Toronto)


def key_hash(k=None):
    """Short fingerprint of a key (never the key itself). Same format as quota.log's key#."""
    return hashlib.sha1(((KEY if k is None else k) or "").encode()).hexdigest()[:6]


def quota_day():
    return datetime.datetime.now(PT).date().isoformat()


def _usage_update(fn):
    """Read-modify-write ~/logs/gemini_usage.json under a file lock (many cron jobs write it). Never raises."""
    try:
        import fcntl
        os.makedirs(os.path.dirname(USAGE), exist_ok=True)
        with open(USAGE + ".lock", "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                u = json.load(open(USAGE, encoding="utf-8"))
            except Exception:
                u = {}
            day = quota_day()
            fn(u.setdefault(day, {}))
            for d in sorted(u)[:-10]:          # keep 10 quota days
                u.pop(d, None)
            tmp = USAGE + ".tmp"
            json.dump(u, open(tmp, "w", encoding="utf-8"), indent=1)
            os.replace(tmp, USAGE)
    except Exception as e:  # noqa: BLE001 - counting must never break a job
        print("usage counter:", str(e)[:120], flush=True)


def _slot(day, kh):
    return day.setdefault(kh, {"ok": 0, "refused": 0, "jobs": {}, "doneModels": [], "minuteHits": 0})


def record(ok, model=None, kind=None, key=None):
    """Count one call on the real key. kind: None (answered), 'day' (model out for today), 'minute', 'other'."""
    kh, job = key_hash(key), os.environ.get("AGENT_JOB", "?")
    def f(day):
        s = _slot(day, kh)
        if ok:
            s["ok"] += 1
            s["jobs"][job] = s["jobs"].get(job, 0) + 1
        else:
            s["refused"] += 1
            if kind == "day" and model and model not in s["doneModels"]:
                s["doneModels"].append(model)
            if kind == "search_day" and model and model not in s.setdefault("doneSearch", []):
                s["doneSearch"].append(model)
            if kind == "minute":
                s["minuteHits"] += 1
        s["last"] = time.strftime("%H:%M")
    _usage_update(f)


def usage_today(key=None):
    """{"ok", "refused", "jobs", "doneModels", ...} for this key today (empty counts if unused)."""
    try:
        u = json.load(open(USAGE, encoding="utf-8"))
    except Exception:
        u = {}
    return u.get(quota_day(), {}).get(key_hash(key), {"ok": 0, "refused": 0, "jobs": {}, "doneModels": [], "minuteHits": 0})


def usage_all():
    try:
        return json.load(open(USAGE, encoding="utf-8"))
    except Exception:
        return {}


def classify_429(body):
    """'minute' for per-minute limits, 'day' for daily caps and the plain 'You exceeded your current quota'."""
    kinds = set(re.findall(r"(PerDay|PerMinute|PerHour)", body))
    if "PerDay" in kinds:
        return "day"
    if kinds & {"PerMinute", "PerHour"}:
        return "minute"
    return "day" if re.search(r"exceeded your current quota|RESOURCE_EXHAUSTED", body, re.I) else "other"


class QuotaOut(RuntimeError):
    """Every model on this key is out of daily quota until midnight Pacific (3 AM Toronto)."""


def _req_guarded(method, path, body=None, timeout=180):
    url = f"{BASE}/{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    counted = method == "POST" and ":generateContent" in path
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raw = e.read()
        if counted and e.code == 429:
            kind = classify_429(raw.decode(errors="ignore"))
            if kind == "day" and body and body.get("tools"):
                kind = "search_day"          # Google Search grounding has its own, smaller quota: plain calls still work
            record(False, path.split("/")[-1].split(":")[0], kind)
        # hand the body back to the caller (it reads e.read() for the error message)
        raise urllib.error.HTTPError(e.url, e.code, e.msg, e.hdrs, io.BytesIO(raw))
    if counted:
        record(True)
    return out


def models():
    """Models to try, best first. GEMINI_MODEL (if set) goes first, then free Flash models
    newest-first, then Flash-Lite. If one is busy (503) or out of free quota (429),
    the next one is used."""
    global _model
    if _model:
        return _model
    pinned = (os.environ.get("GEMINI_MODEL") or "").strip()
    flash, lite = [], []
    try:
        for m in _req("GET", "models?pageSize=200").get("models", []):
            n = m["name"].split("/")[-1]
            if "generateContent" not in m.get("supportedGenerationMethods", []):
                continue
            if "flash" not in n or re.search(r"image|tts|live|audio|thinking|exp|preview|omni", n):  # omni: not on the free tier
                continue
            (lite if "lite" in n else flash).append(n)
    except Exception as e:
        print("Could not list models:", e, flush=True)
    def ver(n):
        v = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        return float(v.group(1)) if v else 0
    key = lambda n: (ver(n), "latest" not in n)
    flash, lite = sorted(flash, key=key, reverse=True), sorted(lite, key=key, reverse=True)
    order = flash[:4] + lite[:2]          # always keep Flash-Lite as a fallback (separate free quota)
    order += [n for n in flash + lite if n not in order]
    if pinned:
        order = [pinned] + [n for n in order if n != pinned]
    if not order:
        raise RuntimeError("No Gemini Flash model available for this key")
    _model = order[:6]
    print("Gemini models to try:", ", ".join(_model), flush=True)
    return _model


def model():
    return models()[0]


def order(lite=False, search=False):
    """Model order for this call: research chunks (lite=True) use Flash-Lite first, which has far more free daily
    quota than Flash; big jobs use Flash first. Models already out of daily quota on this key today are skipped."""
    ms = list(models())
    if lite or os.environ.get("GEMINI_PREFER_LITE") == "1":
        ms = [m for m in ms if "lite" in m] + [m for m in ms if "lite" not in m]
    u = usage_today()
    done = set(u.get("doneModels", [])) | (set(u.get("doneSearch", [])) if search else set())
    return [m for m in ms if m not in done]


def _generate_guarded(prompt, system=None, search=False, json_out=False, temperature=0.8, retries=2, gen_extra=None, lite=False):
    """Returns (text, sources). sources = [(title, url)] from Google Search grounding.
    Tries each model in order(); on 429/503 moves to the next model. A model out of daily quota is not retried
    today; if every model is out, raises QuotaOut right away instead of waiting and trying again."""
    parts = prompt if isinstance(prompt, list) else [{"text": prompt}]   # a list = text + video/image parts
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": temperature, **(gen_extra or {})}}   # gen_extra e.g. {"mediaResolution": "MEDIA_RESOLUTION_LOW"}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if search:
        body["tools"] = [{"google_search": {}}]
    if json_out and not search:
        body["generationConfig"]["responseMimeType"] = "application/json"
    if search and ((not order(lite, True) and order(lite)) or _search_off()):
        print("Google Search is refused on this key today: using free web search instead", flush=True)
        return _generate_free_search(prompt, system, json_out, temperature, retries, gen_extra, lite)
    last = None
    for rnd in range(retries):
        names = order(lite, search)
        if not names:
            raise QuotaOut(f"key #{key_hash()} is out of daily quota on every model until 3 AM Toronto")
        for name in names:
            if name not in order(lite, search):
                continue
            try:
                r = _req("POST", f"models/{name}:generateContent", body)
                cand = (r.get("candidates") or [{}])[0]
                text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
                meta = cand.get("groundingMetadata") or {}
                sources = [(c["web"].get("title", ""), c["web"].get("uri", ""))
                           for c in meta.get("groundingChunks", []) if "web" in c]
                if not text.strip():
                    raise RuntimeError(f"empty reply: {json.dumps(r)[:300]}")
                if name != names[0]:
                    print(f"(answered by {name})", flush=True)
                return text, sources
            except urllib.error.HTTPError as e:
                full = e.read().decode()
                msg = full[:300]
                last = f"Gemini HTTP {e.code} on {name}: {msg}"
                if e.code == 429:   # record WHICH limit was hit (per-minute burst vs daily cap) so the schedule can be tuned
                    kind = ",".join(sorted(set(re.findall(r"(PerDay|PerMinute|PerHour)", full)))) or "unknown"
                    # key# = the key actually sent (KEY), not the env var: jobs like Cheap Growth swap keys in Python
                    line = f"{time.strftime('%F %T')} QUOTA {kind} model={name} key#{key_hash()} search={search} job={os.environ.get('AGENT_JOB', '?')}"
                    print(line, flush=True)
                    try:
                        with open(os.path.expanduser("~/logs/quota.log"), "a") as f:
                            f.write(line + "\n")
                    except OSError:
                        pass
                if e.code == 429 and search:
                    _search_off(mark=True)
                    print("Google Search refused (429): switching to free web search", flush=True)
                    return _generate_free_search(prompt, system, json_out, temperature, retries, gen_extra, lite)
                print(f"Gemini {e.code} on {name}, trying next model", flush=True)
                if e.code in (429, 503) and len(_model) > 1:  # out of quota / overloaded: stop trying it first this run
                    _model.remove(name); _model.append(name)
                if e.code not in (429, 500, 503, 404, 400):
                    raise RuntimeError(last)
            except (urllib.error.URLError, TimeoutError, RuntimeError) as e:
                last = f"{name}: {e}"
                print("Gemini error on", name, "-", str(e)[:150], flush=True)
            time.sleep(4)
        if search and order(lite):
            _search_off(mark=True)
            print("Google Search is refused on this key today: using free web search instead", flush=True)
            return _generate_free_search(prompt, system, json_out, temperature, retries, gen_extra, lite)
        if not order(lite):
            raise QuotaOut(f"key #{key_hash()} is out of daily quota on every model until 3 AM Toronto. Last error: {last}")
        if rnd < retries - 1:
            print("All models busy, waiting 60s", flush=True)
            time.sleep(60)
    raise RuntimeError("All Gemini models failed. Last error: " + str(last))



# ---- free web search fallback (Dec 1 2026) ----
# Google Search grounding is refused on the free tier for our keys (every search call 429s, plain calls work).
# When that happens we fetch live results ourselves (DuckDuckGo HTML, then Bing as backup: public pages, no key)
# and hand them to Gemini in a normal call, so research keeps real, current sources instead of guessing.
_SEARCH_OFF = os.path.expanduser("~/logs/search_off.json")


def _search_off(mark=False):
    try:
        d = json.load(open(_SEARCH_OFF))
    except Exception:
        d = {}
    day, kh = quota_day(), key_hash()
    if mark:
        d = {day: {**d.get(day, {}), kh: True}}
        try:
            json.dump(d, open(_SEARCH_OFF, "w"))
        except OSError:
            pass
    return bool(d.get(day, {}).get(kh))


def _http_get(url, timeout=20):
    import html as _h
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
                                               "Accept-Language": "en-CA,en;q=0.9"})
    return urllib.request.urlopen(req, timeout=timeout).read(600000).decode("utf-8", "ignore")


def _strip(html):
    import html as _h
    t = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", _h.unescape(t)).strip()


def _engine_ddg_lite(q):
    import html as _h
    page = _http_get("https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote_plus(q))
    out = []
    for m in re.finditer(r"(?s)<a[^>]+href=\"([^\"]+)\"[^>]*class=['\"]result-link['\"][^>]*>(.*?)</a>|<a[^>]+class=['\"]result-link['\"][^>]+href=\"([^\"]+)\"[^>]*>(.*?)</a>", page):
        url = _h.unescape(m.group(1) or m.group(3)); title = _strip(m.group(2) or m.group(4))
        u = re.search(r"uddg=([^&]+)", url)
        url = urllib.parse.unquote(u.group(1)) if u else ("https:" + url if url.startswith("//") else url)
        tail = page[m.end():m.end() + 1500]
        sn = re.search(r"(?s)class=['\"]result-snippet['\"][^>]*>(.*?)</td>", tail)
        out.append((title, url, _strip(sn.group(1)) if sn else ""))
    return out


def _engine_ddg_html(q):
    import html as _h
    page = _http_get("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote_plus(q))
    out = []
    for m in re.finditer(r'(?s)class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>', page):
        url = _h.unescape(m.group(1)); u = re.search(r"uddg=([^&]+)", url)
        url = urllib.parse.unquote(u.group(1)) if u else ("https:" + url if url.startswith("//") else url)
        out.append((_strip(m.group(2)), url, _strip(m.group(3))))
    return out


def _engine_mojeek(q):
    import html as _h
    page = _http_get("https://www.mojeek.com/search?q=" + urllib.parse.quote_plus(q))
    out = []
    for m in re.finditer(r'(?s)<li[^>]*>\s*<a[^>]+class="ob"[^>]+href="(https?://[^"]+)".*?<h2>\s*<a[^>]+>(.*?)</a>.*?<p class="s">(.*?)</p>', page):
        out.append((_strip(m.group(2)), _h.unescape(m.group(1)), _strip(m.group(3))))
    if not out:   # layout fallback: any title link + following snippet
        for m in re.finditer(r'(?s)<a[^>]+class="title"[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>.*?<p class="s">(.*?)</p>', page):
            out.append((_strip(m.group(2)), _h.unescape(m.group(1)), _strip(m.group(3))))
    return out


def _engine_bing(q):
    import html as _h, base64
    page = _http_get(f"https://www.bing.com/search?q={urllib.parse.quote_plus(q)}&setlang=en&cc=CA")
    out = []
    for m in re.finditer(r'(?s)<li class="b_algo".*?<h2[^>]*><a[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>.*?(?:<p[^>]*>(.*?)</p>|</li>)', page):
        url = _h.unescape(m.group(1))
        u = re.search(r"[?&]u=a1([A-Za-z0-9_-]+)", url)   # bing.com/ck/a?...&u=a1<base64 url>
        if u:
            try:
                b = u.group(1); url = base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
            except Exception:
                pass
        out.append((_strip(m.group(2)), url, _strip(m.group(3) or "")))
    return out


_TAVILY_USE = os.path.expanduser("~/logs/tavily_usage.json")


def _engine_tavily(q):
    """Tavily search API (free plan: 1,000 credits a month, no card; a basic search = 1 credit).
    Capped at 30 searches a day and 950 a month so it never goes past the free plan."""
    key = (os.environ.get("TAVILY_API_KEY") or "").strip()
    if not key:
        return []
    try:
        u = json.load(open(_TAVILY_USE))
    except Exception:
        u = {}
    month, day = quota_day()[:7], quota_day()
    if u.get("month") != month:
        u = {"month": month, "used": 0, "days": {}}
    if u["used"] >= 950 or u["days"].get(day, 0) >= 30:
        print("Tavily: free-plan cap reached for today/this month, using the other engines", flush=True)
        return []
    body = json.dumps({"query": q, "search_depth": "basic", "max_results": 8}).encode()
    req = urllib.request.Request("https://api.tavily.com/search", data=body,
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    r = json.load(urllib.request.urlopen(req, timeout=30))
    u["used"] += 1; u["days"] = {day: u["days"].get(day, 0) + 1}
    try:
        json.dump(u, open(_TAVILY_USE, "w"))
    except OSError:
        pass
    return [(x.get("title", ""), x.get("url", ""), (x.get("content") or "")[:400]) for x in r.get("results", [])]


ENGINES = [("tavily", _engine_tavily), ("duckduckgo-lite", _engine_ddg_lite), ("duckduckgo", _engine_ddg_html), ("mojeek", _engine_mojeek), ("bing", _engine_bing)]


def _relevant(q, results):
    """Drop results that share no real word with the query (blocked engines return random pages)."""
    words = {w for w in re.findall(r"[a-z0-9]{4,}", q.lower()) if w not in {"site", "with", "best", "from", "that", "this", "your", "2026", "2025"}}
    if not words:
        return results
    return [r for r in results if words & set(re.findall(r"[a-z0-9]{4,}", (r[0] + " " + r[2] + " " + r[1]).lower()))]


def web_search(query, n=6, debug=False):
    """Free web search: [(title, url, snippet)]. Tries each public engine until one gives RELEVANT results."""
    for name, fn in ENGINES:
        try:
            raw = fn(query)
        except Exception as e:
            raw = []
            if debug:
                print(f"  {name}: error {str(e)[:100]}")
        good = [r for r in _relevant(query, raw) if r[1].startswith("http") and "duckduckgo.com/y.js" not in r[1]]
        if debug:
            print(f"  {name}: {len(raw)} raw, {len(good)} relevant")
        if good:
            return good[:n]
    return []


def _free_search_context(prompt_text, lite):
    """Write 3 search queries for this task (1 plain Gemini call), run them for free, read the top pages.
    Returns (context_text, sources)."""
    try:
        t, _ = _generate_guarded("Write 3 short web search queries (3-7 words each) that would find current, real sources for "
                                 "this task. Include the year if recency matters. Return JSON {\"queries\": [\"...\"]}.\n\nTASK:\n"
                                 + prompt_text[:3000], None, False, True, 0.2, 2, None, True)
        qs = [q for q in (parse_json(t) or {}).get("queries", []) if isinstance(q, str)][:3]
    except Exception as e:
        print("couldn't write search queries:", str(e)[:120], flush=True)
        qs = []
    if not qs:
        qs = [" ".join(re.findall(r"[A-Za-z0-9$%.+#-]{3,}", prompt_text)[:8])]
    seen, results = set(), []
    for q in qs:
        for r in web_search(q):
            if r[1] not in seen:
                seen.add(r[1]); results.append(r)
        time.sleep(2)
    lines = []
    for i, (title, url, snip) in enumerate(results[:12]):
        body = ""
        if i < 4:   # read the top pages for substance (public pages only)
            try:
                body = _strip(_http_get(url, 15))[:1500]
            except Exception:
                pass
        lines.append(f"[{i + 1}] {title}\nURL: {url}\nSnippet: {snip}" + (f"\nPage text: {body}" if body else ""))
    print(f"free web search: {len(results)} results for {qs}", flush=True)
    ctx = ("LIVE WEB RESULTS (fetched today from public search pages, because Google Search grounding is unavailable). "
           "Use ONLY these for current facts, prices, odds, numbers, dates and links; cite their URLs. If they don't cover "
           "something, say it's unknown instead of guessing.\n\n" + ("\n\n".join(lines) or "(no results found)"))
    return ctx, [(t, u) for t, u, _ in results[:12]]


def _generate_free_search(prompt, system, json_out, temperature, retries, gen_extra, lite):
    if isinstance(prompt, list):
        text = " ".join(p.get("text", "") for p in prompt if isinstance(p, dict))
    else:
        text = prompt
    ctx, sources = _free_search_context(text, lite)
    full = (prompt + [{"text": ctx}]) if isinstance(prompt, list) else (ctx + "\n\n----\n\n" + prompt)
    out, _ = _generate_guarded(full, system, False, json_out, temperature, retries, gen_extra, lite)
    return out, sources

def guard_on():
    """The quota guard is only for the Agent HQ team jobs (they all set AGENT_JOB). Anything else that imports this
    file, like the trading bot, gets the exact original behaviour (no counting, no model skipping, no early stop)."""
    return bool(os.environ.get("AGENT_JOB"))


def _req(method, path, body=None, timeout=180):
    return (_req_guarded if guard_on() else _req_classic)(method, path, body, timeout)


def generate(prompt, system=None, search=False, json_out=False, temperature=0.8, retries=2, gen_extra=None, lite=False):
    if guard_on():
        return _generate_guarded(prompt, system, search, json_out, temperature, retries, gen_extra, lite)
    return _generate_classic(prompt, system, search, json_out, temperature, retries, gen_extra)


# ---- original client (unchanged since before Nov 30 2026), used when guard_on() is False ----
def _req_classic(method, path, body=None, timeout=180):
    url = f"{BASE}/{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json", "x-goog-api-key": KEY})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _generate_classic(prompt, system=None, search=False, json_out=False, temperature=0.8, retries=2, gen_extra=None):
    """Returns (text, sources). sources = [(title, url)] from Google Search grounding.
    Tries each model in models(); on 429/503 moves to the next model."""
    parts = prompt if isinstance(prompt, list) else [{"text": prompt}]   # a list = text + video/image parts
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": temperature, **(gen_extra or {})}}   # gen_extra e.g. {"mediaResolution": "MEDIA_RESOLUTION_LOW"}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if search:
        body["tools"] = [{"google_search": {}}]
    if json_out and not search:
        body["generationConfig"]["responseMimeType"] = "application/json"
    last = None
    for rnd in range(retries):
        for name in list(models()):
            try:
                r = _req_classic("POST", f"models/{name}:generateContent", body)
                cand = (r.get("candidates") or [{}])[0]
                text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
                meta = cand.get("groundingMetadata") or {}
                sources = [(c["web"].get("title", ""), c["web"].get("uri", ""))
                           for c in meta.get("groundingChunks", []) if "web" in c]
                if not text.strip():
                    raise RuntimeError(f"empty reply: {json.dumps(r)[:300]}")
                if name != models()[0]:
                    print(f"(answered by {name})", flush=True)
                return text, sources
            except urllib.error.HTTPError as e:
                full = e.read().decode()
                msg = full[:300]
                last = f"Gemini HTTP {e.code} on {name}: {msg}"
                if e.code == 429:   # record WHICH limit was hit (per-minute burst vs daily cap) so the schedule can be tuned
                    kind = ",".join(sorted(set(re.findall(r"(PerDay|PerMinute|PerHour)", full)))) or "unknown"
                    import hashlib
                    key = hashlib.sha1((os.environ.get("GEMINI_API_KEY") or "").encode()).hexdigest()[:6]
                    line = f"{time.strftime('%F %T')} QUOTA {kind} model={name} key#{key} search={search} job={os.environ.get('AGENT_JOB', '?')}"
                    print(line, flush=True)
                    try:
                        with open(os.path.expanduser("~/logs/quota.log"), "a") as f:
                            f.write(line + "\n")
                    except OSError:
                        pass
                print(f"Gemini {e.code} on {name}, trying next model", flush=True)
                if e.code in (429, 503) and len(_model) > 1:  # out of quota / overloaded: stop trying it first this run
                    _model.remove(name); _model.append(name)
                if e.code not in (429, 500, 503, 404, 400):
                    raise RuntimeError(last)
            except (urllib.error.URLError, TimeoutError, RuntimeError) as e:
                last = f"{name}: {e}"
                print("Gemini error on", name, "-", str(e)[:150], flush=True)
            time.sleep(4)
        if rnd < retries - 1:
            print("All models busy, waiting 60s", flush=True)
            time.sleep(60)
    raise RuntimeError("All Gemini models failed. Last error: " + str(last))


def upload_file(path, mime="video/mp4", wait=300):
    """Upload a video/image to the Gemini File API; returns a part {"file_data": ...} once it's ACTIVE."""
    size = os.path.getsize(path)
    start = urllib.request.Request(f"{BASE.replace('/v1beta', '/upload/v1beta')}/files", method="POST",
                                   data=json.dumps({"file": {"display_name": os.path.basename(path)}}).encode(),
                                   headers={"x-goog-api-key": KEY, "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                                            "X-Goog-Upload-Header-Content-Length": str(size), "X-Goog-Upload-Header-Content-Type": mime,
                                            "Content-Type": "application/json"})
    with urllib.request.urlopen(start, timeout=60) as r:
        up = r.headers["X-Goog-Upload-URL"]
    put = urllib.request.Request(up, method="POST", data=open(path, "rb").read(),
                                 headers={"Content-Length": str(size), "X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize"})
    with urllib.request.urlopen(put, timeout=600) as r:
        f = json.loads(r.read().decode())["file"]
    t0 = time.time()
    while f.get("state") == "PROCESSING" and time.time() - t0 < wait:
        time.sleep(5); f = _req("GET", f["name"])
    if f.get("state") != "ACTIVE":
        raise RuntimeError(f"Gemini file not ready: {f.get('state')}")
    return {"file_data": {"mime_type": mime, "file_uri": f["uri"]}}


def image_part(path, mime="image/jpeg"):
    import base64
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(open(path, "rb").read()).decode()}}


BAD_MODEL = re.compile(r"image|tts|live|audio|thinking|exp|preview|omni|embed|aqa|native|robotics|computer-use")


def text_model_ok(name):
    """True for normal text-chat Gemini models. TTS/image/audio/live variants claim generateContent but fail with 400."""
    return not BAD_MODEL.search(name)


def _repair_json(t):
    t = re.sub(r"//[^\n]*", "", t)                       # // comments
    t = re.sub(r",\s*([}\]])", r"\1", t)                 # trailing commas
    t = re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', t)   # unquoted keys
    return t


def parse_json(text):
    """Pull the first JSON object/array out of a reply (handles ```json fences)."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", t, re.S)
        if not m:
            raise
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            return json.loads(_repair_json(m.group(1)))   # Flash-Lite sometimes adds trailing commas / bare keys
