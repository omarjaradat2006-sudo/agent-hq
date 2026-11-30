"""Forward paper test (shadow simulation): would the Research Lab's post-mortem settings have done better, going FORWARD?

The lab's post-mortem replayed the bot's 40 closed trades with other exits: actual -$7,160, 8% stop +$3,854,
2x ATR stop +$4,665, hold 10 days +$8,305. That was hindsight. This checks it on NEW trades, starting now:
every trade the real bot opens after START is copied into 3 simulated lanes at the same entry price and size; only the
exit rule differs. The real bot is the 4th line. Results go to data/trading/shadow.json (the Trading Desk "Forward test"
tab); the bot's own GitHub saves carry that file to the site a few times a day.

  lane       exit rule (same as the lab's post-mortem)
  bot        what the real bot actually did (its -3% stop / trailing stop / bad-news exits)
  stop8      sell if the price touches 8% below the buy price, otherwise sell at the close of the 10th trading day
  atr2       sell if the price touches buy price minus 2x the 14-day ATR, otherwise sell after 10 trading days
  hold10     no stop at all, sell at the close of the 10th trading day  (note: Omar's rules keep a stop-loss)
Every lane also has Omar's account brakes: no new copies on a day the lane is down 3%, and a lane that falls 10% from its
start is closed out for the rest of the test (kill switch).

NEVER places, changes or cancels an order. Reads prices with the Alpaca PAPER data keys only. 0 Gemini calls.
    python -m trading_bot.shadow          update now (the systemd timer runs this every 15 minutes)
    python -m trading_bot.shadow status
    python -m trading_bot.shadow restart  start the forward test again from now (old results kept in history)
"""
import sys
from datetime import timedelta
from .alpaca import Alpaca
from .util import load_env, read_json, write_json, iso, now_utc, now_et, parse_time, DATA, ET

SHADOW = DATA / "shadow.json"
LEDGER = DATA / "ledger.json"
LANES = {
    "bot": "Bot now (real paper trades)",
    "stop8": "8% stop, sell after 10 days",
    "atr2": "2x ATR stop, sell after 10 days",
    "hold10": "Hold 10 days, no stop",
}
HOLD_DAYS = 10
DAY_HALT = -3.0          # % of the lane's equity at the start of the day
KILL = -10.0             # % from the lane's start
START_EQUITY = 100000.0  # each lane is scored on the same paper-sized account as the bot


def fresh(start=None):
    return {"startedAt": iso(start or now_utc()), "plannedEnd": iso((start or now_utc()) + timedelta(days=14)),
            "lanes": {k: {"name": v, "killed": False, "trades": []} for k, v in LANES.items()},
            "curve": [], "history": [], "note": "Forward test: lanes copy the bot's NEW trades only. Simulation, no orders."}


def bars_since(a, sym, start):
    """Hourly bars from the buy time on, plus 40 days of daily bars for the ATR."""
    s0 = iso(start - timedelta(minutes=5))
    d0 = iso(start - timedelta(days=40))
    if "/" in sym:
        hb = a.crypto_bars([sym], "1Hour", s0).get(sym, [])
        db = a.crypto_bars([sym], "1Day", d0).get(sym, [])
    else:
        hb = a.stock_bars([sym], "1Hour", s0).get(sym, [])
        db = a.stock_bars([sym], "1Day", d0, adjustment="all").get(sym, [])
    return sorted(hb, key=lambda b: b["t"]), sorted(db, key=lambda b: b["t"])


def atr14(daily, before):
    rows = [b for b in daily if b["t"][:10] < before]
    if len(rows) < 15:
        return None
    tr = [max(float(b["h"]) - float(b["l"]), abs(float(b["h"]) - float(p["c"])), abs(float(b["l"]) - float(p["c"])))
          for p, b in zip(rows[:-1], rows[1:])]
    return sum(tr[-14:]) / 14


def simulate(lane, entry, opened, hourly, daily, crypto):
    """Returns dict(status, exitPrice, exitAt, why, lastPrice) for one copied trade in one lane."""
    stop = None
    if lane == "stop8":
        stop = entry * 0.92
    elif lane == "atr2":
        a = atr14(daily, opened.astimezone(ET).date().isoformat())
        stop = entry - 2 * a if a else entry * 0.92
    bars = [b for b in hourly if parse_time(b["t"]) >= opened.replace(minute=0, second=0, microsecond=0)]
    if not bars:
        return {"status": "open", "lastPrice": entry, "stop": stop}
    days, last_day = 0, None
    d_open = opened.astimezone(ET).date().isoformat()
    for b in bars:
        day = parse_time(b["t"]).astimezone(ET).date().isoformat()
        if day != last_day:
            if last_day is not None and day > d_open:
                days += 1
            last_day = day
        if stop and float(b["l"]) <= stop:
            return {"status": "closed", "exitPrice": min(float(b["o"]), stop), "exitAt": b["t"], "why": "stop hit", "stop": stop}
        if crypto and parse_time(b["t"]) >= opened + timedelta(days=HOLD_DAYS):
            return {"status": "closed", "exitPrice": float(b["c"]), "exitAt": b["t"], "why": f"{HOLD_DAYS} days up", "stop": stop}
    if not crypto and days >= HOLD_DAYS:
        # sell at the close of the 10th trading day after the buy day
        seen, lastd = [], None
        for b in bars:
            d = parse_time(b["t"]).astimezone(ET).date().isoformat()
            if d > d_open and d not in seen:
                seen.append(d)
        tenth = seen[HOLD_DAYS - 1] if len(seen) >= HOLD_DAYS else None
        if tenth:
            last = [b for b in bars if parse_time(b["t"]).astimezone(ET).date().isoformat() == tenth][-1]
            return {"status": "closed", "exitPrice": float(last["c"]), "exitAt": last["t"], "why": f"{HOLD_DAYS} trading days up", "stop": stop}
    return {"status": "open", "lastPrice": float(bars[-1]["c"]), "stop": stop}


def lane_equity(L, prices):
    pnl = 0.0
    for t in L["trades"]:
        if t.get("skipped"):
            continue
        px = t.get("exitPrice") if t["status"] == "closed" else prices.get(t["symbol"], t.get("lastPrice") or t["entry"])
        pnl += (px / t["entry"] - 1) * t["cost"]
    return START_EQUITY + pnl


def day_start_equity(st, lane):
    today = now_et().date().isoformat()
    pts = [p for p in st["curve"] if parse_time(p["t"]).astimezone(ET).date().isoformat() == today]
    return (pts[0][lane] if pts and lane in pts[0] else None)


def update():
    load_env()
    st = read_json(SHADOW, None) or fresh()
    ledger = read_json(LEDGER, {}) or {}
    start = parse_time(st["startedAt"])
    a = Alpaca()
    new = [t for t in ledger.get("trades", []) if t.get("entryPrice") and t.get("cost") and t.get("openedAt")
           and parse_time(t["openedAt"]) >= start]
    cache, prices = {}, {}
    for t in new:
        sym = t["symbol"]
        if sym not in cache:
            try:
                cache[sym] = bars_since(a, sym, parse_time(t["openedAt"]))
            except Exception as e:  # noqa: BLE001
                print(f"no prices for {sym}: {e}", flush=True)
                cache[sym] = ([], [])
        try:
            p = a.latest_price(sym)
            if p:
                prices[sym] = p
        except Exception:  # noqa: BLE001
            pass
    for lane, L in st["lanes"].items():
        have = {x["id"]: x for x in L["trades"]}
        out = []
        for t in new:
            entry, opened, crypto = float(t["entryPrice"]), parse_time(t["openedAt"]), "/" in t["symbol"]
            rec = have.get(t["id"]) or {"id": t["id"], "symbol": t["symbol"], "entry": entry, "cost": float(t["cost"]),
                                        "openedAt": t["openedAt"]}
            if t["id"] not in have and lane != "bot":
                # account brakes for the simulated lanes, decided once when the trade is first copied
                eq = lane_equity(L, prices)
                d0 = day_start_equity(st, lane)
                if L["killed"]:
                    rec["skipped"] = "kill switch (lane down 10%)"
                elif d0 and (eq / d0 - 1) * 100 <= DAY_HALT:
                    rec["skipped"] = "day halt (lane down 3% today)"
            if rec.get("skipped") or (rec.get("status") == "closed" and lane != "bot"):
                out.append(rec); continue
            if lane == "bot":
                if t["status"] == "closed":
                    rec.update(status="closed", exitPrice=float(t.get("exitPrice") or entry), exitAt=t.get("closedAt"),
                               why=(t.get("exitReason") or "")[:90])
                else:
                    rec.update(status="open", lastPrice=prices.get(t["symbol"], entry))
            else:
                hb, db = cache.get(t["symbol"], ([], []))
                rec.update(simulate(lane, entry, opened, hb, db, crypto))
            if rec.get("status") == "closed":
                rec["pnl"] = round((rec["exitPrice"] / entry - 1) * rec["cost"], 2)
            out.append(rec)
        L["trades"] = out
        eq = lane_equity(L, prices)
        if lane != "bot" and not L["killed"] and (eq / START_EQUITY - 1) * 100 <= KILL:
            L["killed"] = iso()
            for r in L["trades"]:       # close everything at the current price
                if r.get("status") == "open" and not r.get("skipped"):
                    px = prices.get(r["symbol"], r.get("lastPrice") or r["entry"])
                    r.update(status="closed", exitPrice=px, exitAt=iso(), why="lane kill switch (-10%)",
                             pnl=round((px / r["entry"] - 1) * r["cost"], 2))
        live = [r for r in L["trades"] if not r.get("skipped")]
        closed = [r for r in live if r.get("status") == "closed"]
        L["summary"] = {"equity": round(eq, 2), "pnl": round(eq - START_EQUITY, 2), "pnlPct": round((eq / START_EQUITY - 1) * 100, 2),
                        "trades": len(live), "open": len(live) - len(closed), "closed": len(closed),
                        "wins": sum(1 for r in closed if r.get("pnl", 0) > 0), "skipped": len(L["trades"]) - len(live)}
    point = {"t": iso()}
    for lane, L in st["lanes"].items():
        point[lane] = L["summary"]["equity"]
    if not st["curve"] or parse_time(point["t"]) - parse_time(st["curve"][-1]["t"]) >= timedelta(minutes=14):
        st["curve"].append(point)
    st["curve"] = st["curve"][-2000:]
    st["updatedAt"] = iso()
    st["copied"] = len(new)
    best = max(st["lanes"].items(), key=lambda kv: kv[1]["summary"]["equity"])
    st["leader"] = {"lane": best[0], "name": best[1]["name"], "pnlPct": best[1]["summary"]["pnlPct"]}
    days = (now_utc() - start).days
    st["verdict"] = (f"Day {days} of ~14. {len(new)} new bot trades copied. " +
                     ("Too early to judge: wait for at least 10 closed trades in each lane." if
                      min(L["summary"]["closed"] for L in st["lanes"].values()) < 10 else
                      f"Leading: {best[1]['name']} ({best[1]['summary']['pnlPct']:+.2f}%)."))
    write_json(SHADOW, st)
    print(st["verdict"], " | ".join(f"{k} {L['summary']['pnlPct']:+.2f}%" for k, L in st["lanes"].items()), flush=True)


def status():
    st = read_json(SHADOW, None)
    if not st:
        print("Forward test not started yet: python -m trading_bot.shadow")
        return
    print(f"Started {st['startedAt']}, planned end {st['plannedEnd']}, updated {st.get('updatedAt')}")
    print(st.get("verdict", ""))
    for k, L in st["lanes"].items():
        s = L.get("summary", {})
        print(f"  {L['name']:34} {s.get('pnlPct', 0):+6.2f}%  ${s.get('pnl', 0):+10,.2f}  trades {s.get('trades', 0)} "
              f"(open {s.get('open', 0)}, wins {s.get('wins', 0)}/{s.get('closed', 0)}){'  KILLED' if L.get('killed') else ''}")


def restart():
    old = read_json(SHADOW, None)
    st = fresh()
    if old:
        st["history"] = ([{"startedAt": old.get("startedAt"), "endedAt": iso(),
                           "lanes": {k: L.get("summary") for k, L in old.get("lanes", {}).items()}}] + old.get("history", []))[:10]
    write_json(SHADOW, st)
    print("Forward test restarted from now.")


if __name__ == "__main__":
    {"status": status, "restart": restart}.get(sys.argv[1] if len(sys.argv) > 1 else "", update)()
