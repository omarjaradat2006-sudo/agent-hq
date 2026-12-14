"""DAILY META AD STUDY for Growth Architect (Dec 2026). Free tools only (Meta Ad Library API + free Gemini), zero Claude.

  ad_study.py daily      4:23 AM: for each category search its product keywords in the Ad Library (EU/UK reach only),
                         save every ad to ~/ad-study/ads.jsonl (one line per ad id, run length tracked over time),
                         drop off-topic ads (cheap word check, then a Gemini relevance check), score them, and break down
                         new winners with Gemini (hook, problem, structure, offer, CTA, product fit; OBSERVED / INFERRED).
  ad_study.py formulas   Sunday 5:23 AM: ~/ad-study/formulas.md, the winning formulas per category (3+ real ads each)
                         with a fill-in template a store owner can copy with their own product.
  ad_study.py status     rewrite + print ~/ad-study/status.md
  ad_study.py publish    copy status + formulas into data/research-dept/ad-study/ for the Agent HQ card (run_ad_study.sh commits)

Rules: save after every step (state.json + ads.jsonl rewritten atomically after each keyword), resume after a crash, log
errors to status.md, 1 Graph API request every 3 s with back-off on rate limits, Gemini capped at 20 calls a day
(GEMINI_API_KEY_RESEARCH if set, else the shared key). The token (META_ADLIB_TOKEN) is never printed, logged or saved:
the snapshot URL Meta returns contains it, so only the public Ad Library link (facebook.com/ads/library/?id=...) is kept.
Meta gives no spend or sales for commercial ads: run length (and the same creative reused) is the only winner signal.
"""
import datetime, hashlib, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, base64
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gemini as G

TZ = ZoneInfo("America/Toronto")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.expanduser(os.environ.get("AD_STUDY_DIR", "~/ad-study"))
ADS, STATE, STATUS, FORMULAS = f"{D}/ads.jsonl", f"{D}/state.json", f"{D}/status.md", f"{D}/formulas.md"
OUT = os.path.join(ROOT, "data", "research-dept", "ad-study")
API = "https://graph.facebook.com/v27.0/ads_archive"
COUNTRIES = ["FR", "DE", "NL", "IE", "ES", "IT", "SE"]
FIELDS = ("id,page_id,page_name,ad_creative_bodies,ad_creative_link_titles,ad_creative_link_descriptions,ad_snapshot_url,"
          "ad_delivery_start_time,ad_delivery_stop_time,publisher_platforms,languages")
GAP = 3.0                         # seconds between Graph API requests
GEMINI_CAP = int(os.environ.get("AD_STUDY_GEMINI_CAP", "20"))
SUNDAY_RESERVE = 10               # on Sundays the 4:23 run leaves this many calls for the 5:23 formulas
TOKEN_EXPIRES = datetime.date(2027, 2, 11)
WARN_FROM = datetime.date(2027, 2, 4)
EU_NOTE = ("Data limit: Meta's Ad Library API only returns commercial ads that reached the EU/UK, so every search here uses "
           "ad_reached_countries " + ", ".join(COUNTRIES) + ". Ads shown only in North America are not visible. Meta gives no "
           "spend or sales for commercial ads: run length (and the same creative reused) is the only winner signal.")
T0 = time.time()
MAX_SECONDS = int(os.environ.get("AD_STUDY_MAX_SECONDS", "2700"))   # stop starting new work after 45 min

CATEGORIES = {
    "sports gear": ["snowboard", "yoga mat", "resistance bands", "dumbbells", "running shoes", "cycling helmet", "tennis racket",
                    "golf balls", "hiking backpack", "gym gloves", "jump rope", "climbing shoes", "ski goggles", "boxing gloves"],
    "apparel": ["hoodie", "leggings", "sneakers", "winter jacket", "jeans", "t-shirt", "linen shirt", "dress", "socks",
                "swimwear", "underwear", "beanie", "trench coat", "joggers"],
    "beauty": ["face serum", "moisturizer", "sunscreen", "lipstick", "mascara", "hair oil", "shampoo", "perfume", "skincare set",
               "eye cream", "nail polish", "hair dryer", "body lotion", "cleanser"],
    "supplements": ["protein powder", "creatine", "collagen", "magnesium", "vitamin d", "omega 3", "multivitamin", "probiotics",
                    "electrolytes", "ashwagandha", "pre workout", "greens powder"],
    "home": ["mattress", "pillow", "bed sheets", "air purifier", "robot vacuum", "candle", "rug", "coffee maker", "blender",
             "cookware set", "desk lamp", "storage boxes", "throw blanket", "shower head"],
    "tech": ["wireless earbuds", "phone case", "smartwatch", "power bank", "headphones", "phone charger", "laptop stand",
             "mechanical keyboard", "webcam", "bluetooth speaker", "tablet", "dash cam", "ring light", "smart plug"],
    "jewelry": ["necklace", "ring", "earrings", "bracelet", "watch", "gold chain", "engagement ring", "pendant", "anklet",
                "silver jewelry", "pearl earrings", "men's bracelet"],
    "pets": ["dog food", "cat litter", "dog bed", "dog harness", "cat tree", "dog treats", "pet grooming", "cat food",
             "dog toy", "pet camera", "aquarium", "dog leash"],
    "food": ["coffee beans", "protein bar", "olive oil", "tea", "chocolate", "snacks", "hot sauce", "granola", "honey",
             "meal kit", "energy drink", "pasta sauce"],
}


# ---------------------------------------------------------------- small helpers
def now():
    return datetime.datetime.now(TZ)


def today():
    return now().date()


def qday():
    return str((now() - datetime.timedelta(hours=3)).date())     # Gemini quota day starts at 3 AM Toronto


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


def token():
    return (os.environ.get("META_ADLIB_TOKEN") or "").strip()


def redact(s):
    s = str(s)
    t = token()
    if t:
        s = s.replace(t, "[token]")
    return re.sub(r"access_token=[^&\s\"']+", "access_token=[token]", s)


def say(m):
    print(f"{time.strftime('%F %T')} ad-study: {redact(m)}", flush=True)


def err(st, m):
    m = redact(m)[:300]
    say("!! " + m)
    st.setdefault("errors", []).append(f"{now():%m-%d %H:%M} {m}")
    st["errors"] = st["errors"][-40:]


def library_link(ad_id):
    return f"https://www.facebook.com/ads/library/?id={ad_id}"


def parse_day(s):
    try:
        return datetime.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


def norm_text(s):
    return re.sub(r"\s+", " ", re.sub(r"[\d€$£%.,!?:;()'\"-]+", " ", (s or "").lower())).strip()[:160]


# ---------------------------------------------------------------- storage (ads.jsonl: one line per ad id, rewritten atomically)
def load_ads():
    ads = {}
    try:
        for ln in open(ADS, encoding="utf-8"):
            try:
                a = json.loads(ln)
                ads[a["id"]] = a
            except Exception:
                continue
    except OSError:
        pass
    return ads


def save_ads(ads):
    os.makedirs(D, exist_ok=True)
    tmp = ADS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for a in ads.values():
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    os.replace(tmp, ADS)


def load_state():
    st = rjson(STATE, {}) or {}
    if st.get("day") != str(today()):
        st.update({"day": str(today()), "done": [], "pulled": 0, "newAds": 0, "newWinners": [], "apiRequests": 0,
                   "offTopic": 0, "finished": False, "errors": st.get("errors", [])[-20:]})
    return st


def save_state(st):
    wjson(STATE, st)


# ---------------------------------------------------------------- Gemini (capped)
def gemini_key():
    k = (os.environ.get("GEMINI_API_KEY_RESEARCH") or "").strip()
    return (k, "GEMINI_API_KEY_RESEARCH") if k else ((os.environ.get("GEMINI_API_KEY") or "").strip(), "GEMINI_API_KEY (shared)")


def calls_used():
    key, _ = gemini_key()
    return G.usage_today(key).get("jobs", {}).get("ad-study", 0) if key else 0


def calls_left(reserve=0):
    return max(0, GEMINI_CAP - reserve - calls_used())


def ask(prompt, parts=None, lite=True, max_tokens=8192):
    key, _ = gemini_key()
    G.KEY = key
    os.environ["AGENT_JOB"] = "ad-study"
    body = (parts or []) + [{"text": prompt}] if parts else prompt
    text, _ = G.generate(body, "You analyse real ads from Meta's public Ad Library. Never invent numbers, brands, results or "
                               "links. Only Meta's dates are facts about performance; everything else you conclude is INFERRED.",
                         json_out=True, temperature=0.2, retries=1, lite=lite, gen_extra={"maxOutputTokens": max_tokens})
    return G.parse_json(text)


# ---------------------------------------------------------------- Meta Ad Library API (1 request / 3 s, back-off on limits)
_last = [0.0]
RATE_CODES = {4, 17, 32, 613, 80000, 80001, 80002, 80003, 80004, 80005, 80006, 80008, 80009, 80014}


def graph(url, st):
    """GET with the token added here only. Returns (json, None) or (None, reason). Waits 3 s between requests and backs off
    60 / 180 / 420 s on rate limits; gives up (and the run resumes from the saved cursor later) after that."""
    for attempt, pause in enumerate((0, 60, 180, 420)):
        if pause:
            say(f"rate limited: waiting {pause}s (try {attempt + 1}/4)")
            time.sleep(pause)
        wait = GAP - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        st["apiRequests"] = st.get("apiRequests", 0) + 1
        full = url + ("&" if "?" in url else "?") + "access_token=" + urllib.parse.quote(token())
        try:
            with urllib.request.urlopen(urllib.request.Request(full, headers={"User-Agent": "agent-hq-ad-study/1.0"}), timeout=60) as r:
                usage = r.headers.get("x-business-use-case-usage") or r.headers.get("x-app-usage") or ""
                j = json.loads(r.read().decode("utf-8", "ignore"))
            pct = [int(x) for x in re.findall(r'"(?:call_count|total_time|total_cputime)":\s*(\d+)', usage)]
            if pct and max(pct) >= 90:
                say(f"Meta usage at {max(pct)}%: pausing 5 min")
                time.sleep(300)
            return j, None
        except urllib.error.HTTPError as e:
            try:
                e_j = json.loads(e.read().decode("utf-8", "ignore")).get("error", {})
            except Exception:
                e_j = {}
            code, msg = e_j.get("code"), redact(e_j.get("message", ""))[:200]
            if code == 190:
                return None, f"token rejected (code 190: expired or invalid): {msg}"
            if code in RATE_CODES or e.code == 429 or "limit" in msg.lower():
                continue
            return None, f"HTTP {e.code} code {code}: {msg}"
        except Exception as e:
            if attempt >= 1:
                return None, f"network: {redact(e)[:150]}"
    return None, "rate limit still hit after backing off 11 min: stopped, resumes from the saved cursor"


def search(keyword, st):
    params = {"search_terms": keyword, "ad_reached_countries": json.dumps(COUNTRIES), "ad_active_status": "ALL",
              "ad_type": "ALL", "fields": FIELDS, "limit": "100"}
    return graph(API + "?" + urllib.parse.urlencode(params), st)


# ---------------------------------------------------------------- scoring
def run_days(a):
    s = parse_day(a.get("start"))
    if not s:
        return None
    e = parse_day(a.get("stop")) if a.get("stop") else None
    end = e if e and e < today() else today()
    return (end - s).days


def active(a):
    e = parse_day(a.get("stop")) if a.get("stop") else None
    return not e or e >= today()


def score_all(ads):
    """WINNER = still running 30+ days, or the same creative reused 3+ times by the brand; LIKELY LOSER = stopped within
    7 days; TOO NEW = running under 14 days; MIDDLE = everything else. Off-topic / not-yet-checked ads are not scored."""
    reuse = {}
    for a in ads.values():
        if a.get("relevant") is True:
            k = (a.get("page_id"), norm_text(a.get("body")))
            if k[1]:
                reuse[k] = reuse.get(k, 0) + 1
    for a in ads.values():
        if a.get("relevant") is not True:
            a["score"] = "OFF-TOPIC" if a.get("relevant") is False else "UNCHECKED"
            continue
        d, on = run_days(a), active(a)
        n = reuse.get((a.get("page_id"), norm_text(a.get("body"))), 1)
        a["runDays"], a["active"], a["reuseCount"] = d, on, n
        if d is None:
            a["score"] = "MIDDLE"
        elif on and d >= 30:
            a["score"], a["why"] = "WINNER", f"still running after {d} days"
        elif n >= 3:
            a["score"], a["why"] = "WINNER", f"same creative used in {n} ads by this brand"
        elif not on and d <= 7:
            a["score"], a["why"] = "LIKELY LOSER", f"stopped after {d} days"
        elif on and d < 14:
            a["score"], a["why"] = "TOO NEW", f"running {d} days"
        else:
            a["score"], a["why"] = "MIDDLE", (f"running {d} days" if on else f"ran {d} days, then stopped")


# ---------------------------------------------------------------- relevance (cheap word check first, then Gemini in batches)
def stem_hit(keyword, a):
    text = " ".join([a.get("body", ""), a.get("title", ""), a.get("desc", ""), a.get("page_name", "")]).lower()
    words = [w for w in re.findall(r"[a-z]{3,}", keyword.lower()) if w not in ("the", "and", "for", "men")]
    return any(w[:max(4, len(w) - 2)] in text for w in words) if words else True


def relevance(ads, st, reserve):
    """Gemini checks ads the word check let through: is this an ad for a PHYSICAL product of this category and product type?
    Courses, coaching, apps, services and dropshipping-guru ads are dropped (product-vs-product only)."""
    todo = [a for a in ads.values() if a.get("relevant") is None]
    by_cat = {}
    for a in todo:
        by_cat.setdefault(a["category"], []).append(a)
    for cat, items in by_cat.items():
        for i in range(0, len(items), 60):
            if calls_left(reserve) <= 2 or time.time() - T0 > MAX_SECONDS:      # keep 2 for winner breakdowns
                return
            batch = items[i:i + 60]
            lines = "\n".join(f'{a["id"]} | keyword: {a["keyword"]} | brand: {a.get("page_name", "")[:40]} | '
                              f'{(a.get("title", "") + " / " + a.get("body", ""))[:260].replace(chr(10), " ")}' for a in batch)
            try:
                j = ask(f"""Category: {cat}. For each ad below decide if it is an ad SELLING A PHYSICAL PRODUCT of this category
whose product type matches its keyword (e.g. keyword 'snowboard' -> a snowboard or snowboard gear; a headphones brand is NOT a
match). Not a match: courses, coaching, apps, software, services, dropshipping / 'make money' ads, events, unrelated brands.
Return ONLY JSON: {{"ads":[{{"id":"...","match":true,"product":"2-5 word product type"}}]}} with one entry per ad id.

{lines}""", max_tokens=6000)
            except G.QuotaOut as e:
                err(st, f"Gemini quota out during relevance: {e}")
                return
            except Exception as e:
                err(st, f"relevance batch failed ({cat}): {e}")
                continue
            got = {str(x.get("id")): x for x in (j or {}).get("ads", []) if isinstance(x, dict)}
            for a in batch:
                x = got.get(a["id"])
                if x is None:
                    continue                                   # Gemini skipped it: checked again tomorrow
                a["relevant"] = bool(x.get("match"))
                a["product"] = str(x.get("product", ""))[:60]
                if not a["relevant"]:
                    st["offTopic"] = st.get("offTopic", 0) + 1
            save_ads(ads)


# ---------------------------------------------------------------- winner breakdowns (text + snapshot image when it loads)
def snapshot_image(a):
    """The snapshot page needs the token; we only read its first ad image URL from it (never saved)."""
    if not a.get("snapshot"):
        return None
    try:
        url = a["snapshot"] + "&access_token=" + urllib.parse.quote(token())
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(2_000_000).decode("utf-8", "ignore")
        m = re.search(r'https://scontent[^"\'\s<>]+?\.(?:jpg|png)[^"\'\s<>]*', raw.replace("\\/", "/").replace("&amp;", "&"))
        if not m:
            return None
        img = urllib.request.urlopen(urllib.request.Request(m.group(0), headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read(1_500_000)
        return {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(img).decode()}}
    except Exception:
        return None


FIELD_TAG = '{"text":"...","tag":"OBSERVED|INFERRED"}'


def breakdowns(ads, st, reserve):
    todo = [a for a in ads.values() if a.get("score") == "WINNER" and not a.get("breakdown")]
    todo.sort(key=lambda a: -(a.get("runDays") or 0))
    for i in range(0, len(todo), 4):
        if calls_left(reserve) <= 0 or time.time() - T0 > MAX_SECONDS:
            return
        batch = todo[i:i + 4]
        parts, lines = [], []
        for n, a in enumerate(batch, 1):
            img = snapshot_image(a)
            if img:
                parts += [{"text": f"Image for ad {a['id']}:"}, img]
            lines.append(f"AD {a['id']} | brand {a.get('page_name')} | category {a['category']} | product {a.get('product') or a['keyword']} | "
                         f"{'running' if a.get('active') else 'ran'} {a.get('runDays')} days from {a.get('start')} | used in {a.get('reuseCount', 1)} ads | "
                         f"platforms {', '.join(a.get('platforms') or [])} | image attached: {'yes' if img else 'no'}\n"
                         f"  headline: {a.get('title', '')[:200]}\n  text: {a.get('body', '')[:1200]}\n  link description: {a.get('desc', '')[:200]}")
        try:
            j = ask(f"""Break down each of these Meta ads that kept running (a sign they work). Tag every field OBSERVED (seen in the
ad's text, image or dates) or INFERRED (your interpretation). Never invent numbers or results.
Return ONLY JSON: {{"ads":[{{"id":"...","hook":{FIELD_TAG},"problem":{FIELD_TAG},
"structure":{{"steps":["hook","problem","demo","proof","offer","CTA" or other names, in the ad's real order],"tag":"OBSERVED|INFERRED"}},
"offer":{FIELD_TAG},"offerWhere":{FIELD_TAG},"cta":{FIELD_TAG},"visual":{FIELD_TAG},
"productFit":{FIELD_TAG},"whyItLikelyWorks":{{"text":"...","tag":"INFERRED"}}}}]}}
hook = the first line exactly as written (OBSERVED). offerWhere = headline, first line, last line, image... cta = exact wording.
If no image was attached, say so in visual and tag what you guess INFERRED.

{chr(10).join(lines)}""", parts=parts or None)
        except G.QuotaOut as e:
            err(st, f"Gemini quota out during breakdowns: {e}")
            return
        except Exception as e:
            err(st, f"breakdown batch failed: {e}")
            continue
        got = {str(x.get("id")): x for x in (j or {}).get("ads", []) if isinstance(x, dict)}
        for a in batch:
            if a["id"] in got:
                a["breakdown"] = got[a["id"]]
                a["breakdownAt"] = str(today())
                st.setdefault("newWinners", []).append(a["id"])
        save_ads(ads)
        save_state(st)


# ---------------------------------------------------------------- daily run
def daily():
    os.makedirs(D, exist_ok=True)
    st = load_state()
    if not token():
        err(st, "META_ADLIB_TOKEN is missing from ~/.agent-hq.env: nothing pulled")
        save_state(st)
        write_status(st)
        return
    ads = load_ads()
    reserve = SUNDAY_RESERVE if today().weekday() == 6 else 0
    st["finished"] = False
    for cat, kws in CATEGORIES.items():
        for kw in kws:
            tag = f"{cat}|{kw}"
            if tag in st["done"]:
                continue                                         # already done today (resume after a crash)
            if time.time() - T0 > MAX_SECONDS:
                err(st, "time limit reached: the rest of today's keywords are skipped")
                break
            j, why = search(kw, st)
            if j is None:
                err(st, f"search '{kw}' failed: {why}")
                save_state(st)
                if "token" in why or "rate limit" in why:
                    write_status(st)
                    return finish_day(ads, st, reserve)
                st["done"].append(tag)
                continue
            n_new = 0
            for x in j.get("data", []):
                aid = str(x.get("id") or "")
                if not aid:
                    continue
                a = ads.get(aid)
                rec = {"id": aid, "page_id": x.get("page_id"), "page_name": x.get("page_name", ""),
                       "body": " || ".join(dict.fromkeys(x.get("ad_creative_bodies") or []))[:3000],
                       "title": " || ".join(dict.fromkeys(x.get("ad_creative_link_titles") or []))[:500],
                       "desc": " || ".join(dict.fromkeys(x.get("ad_creative_link_descriptions") or []))[:500],
                       "start": x.get("ad_delivery_start_time"), "stop": x.get("ad_delivery_stop_time"),
                       "platforms": x.get("publisher_platforms") or [], "languages": x.get("languages") or [],
                       "snapshot": redact(re.sub(r"[?&]access_token=[^&]+", "", x.get("ad_snapshot_url") or "")).replace("access_token=[token]", ""),
                       "link": library_link(aid)}
                if a is None:
                    a = dict(rec, category=cat, keyword=kw, firstSeen=str(today()), relevant=None, seen=[])
                    if not stem_hit(kw, a):
                        a["relevant"], a["product"] = False, "word check: keyword not in the ad"
                        st["offTopic"] = st.get("offTopic", 0) + 1
                    ads[aid] = a
                    n_new += 1
                else:
                    a.update({k: v for k, v in rec.items() if v not in (None, "", [])})
                    a["stop"] = rec["stop"]                      # a stop date can appear later: that's how run length is tracked
                a["lastSeen"] = str(today())
                a.setdefault("seen", [])
                if not a["seen"] or a["seen"][-1][0] != str(today()):
                    a["seen"] = (a["seen"] + [[str(today()), active(a)]])[-60:]
            st["pulled"] = st.get("pulled", 0) + len(j.get("data", []))
            st["newAds"] = st.get("newAds", 0) + n_new
            st["done"].append(tag)
            save_ads(ads)                                        # save after every keyword
            save_state(st)
            say(f"{cat} / {kw}: {len(j.get('data', []))} ads ({n_new} new)")
    finish_day(ads, st, reserve)


def finish_day(ads, st, reserve):
    try:
        relevance(ads, st, reserve)
    except Exception as e:
        err(st, f"relevance step failed: {e}")
    score_all(ads)
    save_ads(ads)
    try:
        breakdowns(ads, st, reserve)
    except Exception as e:
        err(st, f"breakdown step failed: {e}")
    st["finished"] = True
    st["finishedAt"] = now().strftime("%Y-%m-%d %H:%M")
    save_ads(ads)
    save_state(st)
    write_status(st)
    say(f"done: {st.get('pulled', 0)} pulled, {st.get('newAds', 0)} new, {len(set(st.get('newWinners', [])))} new winners broken down, "
        f"{calls_used()}/{GEMINI_CAP} Gemini calls")


# ---------------------------------------------------------------- status.md
def token_line():
    left = (TOKEN_EXPIRES - today()).days
    if left < 0:
        return left, f"**TOKEN EXPIRED on {TOKEN_EXPIRES}.** Make a new Ad Library token and replace META_ADLIB_TOKEN in ~/.agent-hq.env."
    if today() >= WARN_FROM:
        return left, f"**WARNING: the Meta token expires {TOKEN_EXPIRES} ({left} days left).** Make a new one and replace META_ADLIB_TOKEN."
    return left, f"Token days left: {left} (expires {TOKEN_EXPIRES})."


def write_status(st=None):
    st = st or load_state()
    ads = load_ads()
    counts, by_cat = {}, {}
    for a in ads.values():
        counts[a.get("score", "UNCHECKED")] = counts.get(a.get("score", "UNCHECKED"), 0) + 1
        if a.get("score") == "WINNER":
            by_cat[a["category"]] = by_cat.get(a["category"], 0) + 1
    left, tline = token_line()
    _, kname = gemini_key()
    new_w = [ads[i] for i in dict.fromkeys(st.get("newWinners", [])) if i in ads]
    md = [f"# Meta Ad Study: daily status {st.get('day')}", "",
          f"_{EU_NOTE}_", "", tline, "",
          f"- Run: {'finished ' + st.get('finishedAt', '') if st.get('finished') else 'not finished (resumes next run)'}",
          f"- Keywords searched today: {len(st.get('done', []))} of {sum(len(v) for v in CATEGORIES.values())}",
          f"- Ads pulled today: {st.get('pulled', 0)} ({st.get('newAds', 0)} new), Graph API requests: {st.get('apiRequests', 0)}",
          f"- Dropped as off-topic today: {st.get('offTopic', 0)}",
          f"- New winners broken down today: {len(new_w)}",
          f"- Gemini calls used today: {calls_used()} / {GEMINI_CAP} ({kname})",
          f"- All ads stored: {len(ads)}. By score: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())),
          "- Winners by category: " + (", ".join(f"{k} {v}" for k, v in sorted(by_cat.items())) or "none yet"), ""]
    if new_w:
        md += ["## New winners today", ""] + [f"- [{a.get('page_name')}]({a['link']}) | {a['category']} / {a.get('product') or a['keyword']} | "
                                               f"{a.get('why', '')} | hook: {((a.get('breakdown') or {}).get('hook') or {}).get('text', '')[:120]}"
                                               for a in new_w[:40]] + [""]
    md += ["## Errors", ""] + ([f"- {e}" for e in st.get("errors", [])[-15:]] or ["- none"])
    os.makedirs(D, exist_ok=True)
    open(STATUS, "w", encoding="utf-8").write("\n".join(md) + "\n")
    wjson(f"{D}/status.json", {"day": st.get("day"), "finished": st.get("finished"), "finishedAt": st.get("finishedAt"),
                               "pulled": st.get("pulled", 0), "newAds": st.get("newAds", 0), "newWinners": len(new_w),
                               "offTopic": st.get("offTopic", 0), "geminiUsed": calls_used(), "geminiCap": GEMINI_CAP,
                               "tokenDaysLeft": left, "tokenWarning": today() >= WARN_FROM, "totalAds": len(ads),
                               "winners": counts.get("WINNER", 0), "errors": st.get("errors", [])[-5:],
                               "formulasAt": (rjson(f"{D}/formulas.json", {}) or {}).get("at")})
    return "\n".join(md)


# ---------------------------------------------------------------- weekly formulas.md
def formulas():
    st = load_state()
    ads = load_ads()
    score_all(ads)
    left, tline = token_line()
    out = [f"# Winning Meta ad formulas by category ({today()})", "", f"_{EU_NOTE}_", "", tline, "",
           "How to read this: every formula is built from 3 or more real ads that kept running 30+ days (or were reused 3+ times "
           "by the brand). OBSERVED = seen in the ad itself; INFERRED = our interpretation. Product-vs-product only: physical "
           "products matched by product type and the problem they solve.", ""]
    made = 0
    for cat in CATEGORIES:
        win = [a for a in ads.values() if a.get("category") == cat and a.get("score") == "WINNER" and a.get("breakdown")]
        win.sort(key=lambda a: -(a.get("runDays") or 0))
        out += [f"## {cat.title()}", ""]
        if len(win) < 3:
            out += [f"Not enough broken-down winners yet ({len(win)} of 3 needed). Nothing is guessed: this section fills in as the "
                    "daily study finds more.", ""]
            continue
        if calls_left() <= 0:
            out += ["(Gemini cap reached today: this category is written next Sunday.)", ""]
            continue
        lines = "\n".join(f"{a['id']} | brand {a.get('page_name')} | product {a.get('product') or a['keyword']} | "
                          f"{a.get('why')} | breakdown {json.dumps(a['breakdown'], ensure_ascii=False)[:900]}" for a in win[:40])
        try:
            j = ask(f"""Category: {cat}. These are real Meta ads that kept running (winners) with their breakdowns.
Group them into 1-4 WINNING FORMULAS. A formula must be backed by at least 3 of these ads (use their exact ids), and its ads must
sell the same kind of physical product or solve the same problem (product-vs-product: never mix in course/coaching style ads).
For each formula give a fill-in template a store owner can film on a phone with their own product.
Return ONLY JSON: {{"formulas":[{{"name":"...","productTypes":"which products this suits","problem":"problem it solves",
"structure":["hook","problem",...],"whyItWorks":"INFERRED reasons, plain words","examples":["ad id","ad id","ad id"],
"template":{{"hook":"fill-in first line with [PRODUCT] / [PROBLEM] blanks","shots":["phone shot 1 (what to film, how long)", "..."],
"lines":["line to say or show on screen", "..."],"offer":"where and how to put the offer","cta":"CTA wording"}}}}]}}

ADS:
{lines}""", lite=False, max_tokens=8192)
        except Exception as e:
            err(st, f"formulas for {cat} failed: {e}")
            out += [f"(Couldn't write this category: {redact(e)[:120]})", ""]
            continue
        ids = {a["id"]: a for a in win}
        for f in (j or {}).get("formulas", []):
            ex = [ids[str(i)] for i in f.get("examples", []) if str(i) in ids]
            if len(ex) < 3:
                continue                                         # not backed by 3 real ads: dropped
            made += 1
            t = f.get("template") or {}
            out += [f"### {f.get('name', 'Formula')}", "",
                    f"**Suits:** {f.get('productTypes', '')}  ", f"**Problem it solves:** {f.get('problem', '')}  ",
                    f"**Structure:** {' > '.join(f.get('structure') or [])}  ",
                    f"**Why it likely works (INFERRED):** {f.get('whyItWorks', '')}", "", "**Real examples:**"]
            out += [f"- [{a.get('page_name')}]({a['link']}): {a.get('product') or a['keyword']}, {a.get('why')} "
                    f"(started {a.get('start')}). Hook (OBSERVED): \"{((a['breakdown'].get('hook') or {}).get('text') or '')[:140]}\"" for a in ex]
            out += ["", "**Copy this with your own product:**", f"- Hook: {t.get('hook', '')}", "- Phone shot list:"]
            out += [f"  {n}. {s}" for n, s in enumerate(t.get("shots") or [], 1)]
            out += ["- Lines to say or show:"] + [f"  - {s}" for s in t.get("lines") or []]
            out += [f"- Offer: {t.get('offer', '')}", f"- CTA: {t.get('cta', '')}", ""]
    open(FORMULAS, "w", encoding="utf-8").write("\n".join(out) + "\n")
    wjson(f"{D}/formulas.json", {"at": str(today()), "formulas": made})
    save_state(st)
    write_status(st)
    say(f"formulas.md written: {made} formulas")


# ---------------------------------------------------------------- publish for the Agent HQ card (no ads.jsonl, no token)
def publish():
    os.makedirs(OUT, exist_ok=True)
    write_status()
    for src, dst in ((STATUS, "status.md"), (f"{D}/status.json", "status.json"), (FORMULAS, "formulas.md")):
        if os.path.exists(src):
            txt = redact(open(src, encoding="utf-8").read())
            open(os.path.join(OUT, dst), "w", encoding="utf-8").write(txt)
    print("published ad-study status to data/research-dept/ad-study/", flush=True)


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
    if cmd == "daily":
        daily()
    elif cmd == "formulas":
        formulas()
    elif cmd == "publish":
        publish()
    elif cmd == "status":
        print(write_status())
    else:
        raise SystemExit(__doc__)
