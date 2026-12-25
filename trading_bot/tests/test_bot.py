"""Offline tests: fake Alpaca + fake Gemini/TradingAgents. Run: python -m pytest trading_bot/tests -q"""
import json, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("ALPACA_API_KEY", "x"); os.environ.setdefault("ALPACA_SECRET_KEY", "y")

from trading_bot import util, config as C


@pytest.fixture(autouse=True)
def tmpdirs(tmp_path, monkeypatch):
    import trading_bot.bot as B, trading_bot.halal as H, trading_bot.report as R
    monkeypatch.setattr(util, "DATA", tmp_path / "data"); monkeypatch.setattr(util, "LOCAL", tmp_path / "local")
    monkeypatch.setattr(B, "LEDGER", tmp_path / "data" / "ledger.json"); monkeypatch.setattr(B, "STATE", tmp_path / "local" / "state.json")
    monkeypatch.setattr(B, "DATA", tmp_path / "data"); monkeypatch.setattr(R, "DATA", tmp_path / "data")
    monkeypatch.setattr(H, "UNIVERSE_FILE", tmp_path / "data" / "universe.json")
    import trading_bot.study as S
    monkeypatch.setattr(S, "STUDY_FILE", tmp_path / "data" / "study.json")      # never read the real study
    # older tests are about news trades alone: no core / trend money held back unless a test turns them on
    monkeypatch.setenv("CORE_PCT", "0"); monkeypatch.setenv("TREND_PCT", "0")
    yield tmp_path


def T(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


NOW = datetime.now(timezone.utc)


def bars_spike(price=100.0, days=10, tf_min=5, spike_mult=4, move=0.01, news_at=None):
    """Flat price/volume history, then a volume spike and a +move after news_at."""
    out, t = [], NOW - timedelta(days=days + 1)
    while t <= NOW:
        after = news_at and t >= news_at
        p = price * (1 + move) if after else price
        v = 1000 * (spike_mult if after else 1)
        out.append({"t": T(t), "o": p, "h": p * 1.001, "l": p * 0.999, "c": p, "v": v})
        t += timedelta(minutes=tf_min)
    return out


class FakeAlpaca:
    def __init__(self):
        self.equity, self.last_equity, self.cash = 100000.0, 100000.0, 100000.0
        self.pos, self.orders_, self.placed = [], {}, []
        self.is_open = True
        self.news_at = NOW - timedelta(minutes=40)

    def account(self):
        return {"equity": str(self.equity), "last_equity": str(self.last_equity), "cash": str(self.cash)}

    def clock(self):
        return {"is_open": self.is_open, "next_close": T(NOW + timedelta(hours=3))}

    def positions(self): return list(self.pos)
    def orders(self, status="open", symbols=None, limit=200): return []
    def order(self, oid): return self.orders_[oid]
    def cancel(self, oid): pass
    def asset(self, s): return {"tradable": True, "status": "active"}
    def calendar(self, a, b): return []
    def latest_price(self, s): return 101.0 if s != "SPY" else 500.0

    def stock_bars(self, syms, tf, start, end=None, limit=None, **kw):
        return {s: bars_spike(news_at=self.news_at) for s in syms}

    def crypto_bars(self, syms, tf, start, end=None, limit=None):
        return {s: bars_spike(days=7, tf_min=15, news_at=self.news_at) for s in syms}

    def buy_stock(self, sym, qty, cid):
        oid = f"o{len(self.placed)}"
        self.placed.append(("market", sym, qty))
        self.orders_[oid] = {"id": oid, "status": "filled", "filled_avg_price": "101", "filled_qty": str(qty), "legs": []}
        return {"id": oid}

    def trailing_stop(self, sym, qty, pct, cid):
        oid = f"t{len(self.placed)}"
        self.placed.append(("trailing", sym, qty, pct))
        self.orders_[oid] = {"id": oid, "status": "new", "type": "trailing_stop"}
        return {"id": oid}

    def buy_stock_bracket(self, sym, qty, stop, target, cid):
        oid = f"o{len(self.placed)}"
        self.placed.append(("bracket", sym, qty, stop, target))
        self.orders_[oid] = {"id": oid, "status": "filled", "filled_avg_price": "101", "filled_qty": str(qty),
                             "legs": [{"type": "limit", "limit_price": str(target), "status": "new"},
                                      {"type": "stop", "stop_price": str(stop), "status": "new"}]}
        return {"id": oid}

    def buy_crypto(self, sym, notional, cid):
        oid = f"o{len(self.placed)}"; self.placed.append(("crypto", sym, notional))
        self.orders_[oid] = {"id": oid, "status": "filled", "filled_avg_price": "101", "filled_qty": "49"}
        return {"id": oid}

    def crypto_stop(self, sym, qty, stop, cid):
        self.placed.append(("stop", sym, qty, stop)); self.orders_["s1"] = {"id": "s1", "status": "new", "type": "stop_limit"}
        return {"id": "s1"}

    def sell_all(self, sym):
        self.placed.append(("sell", sym)); self.pos = [p for p in self.pos if p["symbol"] != sym.replace("/", "")]

    def cancel_all_and_flatten(self): self.placed.append(("flatten",)); self.pos = []


UNIVERSE = {"builtAt": T(NOW), "stocks": {"XOM": {"theme": "oil_gas"}, "NVDA": {"theme": "tech_growth"}},
            "crypto": {"BTC/USD": {"theme": "crypto"}}}


def news_items():
    from trading_bot.news import item
    t = T(NOW - timedelta(minutes=40))
    return [item("Reuters", "news", "Drone strike hits major Saudi oil facility", "", "https://r/1", t),
            item("CNBC", "news", "Oil jumps after attack on Saudi facility", "", "https://c/1", t),
            item("X", "social", "@DeItaone: SAUDI OIL FACILITY HIT", "", "https://x/1", t)]


def wire(monkeypatch, fake, assets, ta_rating="Buy", calls=None):
    import trading_bot.bot as B, trading_bot.halal as H, trading_bot.news as N, trading_bot.triage as TR, trading_bot.deep as D
    monkeypatch.setattr("trading_bot.alpaca.Alpaca", lambda *a, **k: fake)
    monkeypatch.setattr(H, "build_universe", lambda a, force=False: UNIVERSE)
    items = news_items()
    monkeypatch.setattr(N, "collect", lambda a, s, include_social, symbols=(): items)
    reply = {"events": [{"key": "saudi-oil-attack", "is_market_news": True, "category": "oil_supply",
                         "summary": "Drone strike on Saudi oil facility", "item_ids": [i["id"] for i in items],
                         "assets": assets, "meme_coins": []}]}
    monkeypatch.setattr(TR.gemini, "generate", lambda *a, **k: (json.dumps(reply), []))
    def fake_deep(sym, trade_date=None, context=""):
        if calls is not None: calls.append(sym)
        return {"approved": ta_rating in C.DEEP["approve_ratings"], "rating": ta_rating, "summary": "ok", "error": None}
    monkeypatch.setattr(D, "run", fake_deep)
    monkeypatch.setattr("trading_bot.risk.stock_entry_window_open", lambda clock, now=None: (True, ""))
    return B


def test_full_cycle_buys_with_bracket(monkeypatch):
    monkeypatch.setenv("PER_TRADE_PCT", "5")                              # old fixed 5% sizing
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "supply shock"}])
    b = B.Bot(); b.cycle()
    kind, sym, qty, stop, target = fake.placed[0]
    assert (kind, sym) == ("bracket", "XOM")
    assert qty == int(5000 // 101)                      # 5% of 100k, whole shares
    assert stop == pytest.approx(101 * 0.92, abs=0.01) and target == pytest.approx(101 * 1.20, abs=0.01)   # -8% / +20%
    t = b.ledger["trades"][0]
    assert t["news"]["sources"] and t["reason"]["tradingAgents"] == "Buy"
    assert "Reuters" in t["reason"]["publishers"]


def test_halal_universe_blocks_unscreened_symbol(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "LMT", "direction": "up", "confidence": 0.9, "why": "defense"}])
    b = B.Bot(); b.cycle()
    assert not fake.placed                     # LMT not in the halal universe -> triage drops it


def test_tradingagents_rejection_means_no_trade(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}], ta_rating="Hold")
    b = B.Bot(); b.cycle()
    assert not fake.placed
    assert b.ledger["decisions"][0]["outcome"] == "rejected"


def test_low_confidence_and_single_source(monkeypatch):
    fake = FakeAlpaca()
    calls = []
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.4, "why": "x"}], calls=calls)
    B.Bot().cycle()
    assert not fake.placed and not calls


def test_already_moved_too_far(monkeypatch):
    fake = FakeAlpaca()
    calls = []
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}], calls=calls)
    orig = fake.stock_bars
    fake.stock_bars = lambda syms, *a, **k: {s: bars_spike(move=0.05, news_at=fake.news_at) for s in syms}
    b = B.Bot(); b.cycle()
    assert not fake.placed and not calls
    assert "too late" in b.ledger["decisions"][0]["why"]


def test_no_volume_spike(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    fake.stock_bars = lambda syms, *a, **k: {s: bars_spike(spike_mult=1, news_at=fake.news_at) for s in syms}
    B.Bot().cycle()
    assert not fake.placed


def test_max_invested_budget_not_a_trade_count(monkeypatch):
    monkeypatch.setenv("PER_TRADE_PCT", "5")                              # old fixed 5% sizing
    held = [{"symbol": s, "qty": "1"} for s in ["AAPL", "MSFT", "AMD", "LLY", "CAT", "COP", "DE"]]
    fake = FakeAlpaca(); fake.pos = held; fake.cash = 76000.0              # 24% invested, default max 25%
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.cycle()
    assert not fake.placed and "invested" in b.ledger["decisions"][0]["why"]
    monkeypatch.setenv("INVEST_PCT", "50")                                 # tb size 50: 7 holdings is fine
    monkeypatch.delenv("PER_TRADE_PCT")
    fake2 = FakeAlpaca(); fake2.pos = held; fake2.cash = 76000.0
    B = wire(monkeypatch, fake2, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    B.Bot().cycle()
    assert fake2.placed
    assert C.sizing() == (None, 0.5)                                       # AUTO per-trade size
    monkeypatch.setenv("PER_TRADE_PCT", "10")
    assert C.sizing() == (0.10, 0.5)


def test_daily_halt(monkeypatch):
    fake = FakeAlpaca(); fake.equity = 96900.0
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.ledger["startEquity"] = 100000.0; b.cycle()
    assert not fake.placed


def test_kill_switch(monkeypatch):
    fake = FakeAlpaca(); fake.equity = 89000.0; fake.last_equity = 89500.0
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    monkeypatch.setattr(B, "alert_popup", lambda m: None)
    b = B.Bot(); b.ledger["startEquity"] = 100000.0; b.cycle()
    assert ("flatten",) in fake.placed and b.ledger["killed"]
    assert not [p for p in fake.placed if p[0] == "bracket"]


def test_crypto_buy_then_server_side_stop(monkeypatch):
    monkeypatch.setenv("PER_TRADE_PCT", "5")                              # old fixed 5% sizing
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "BTC/USD", "direction": "up", "confidence": 0.8, "why": "ETF inflows"}])
    b = B.Bot(); b.cycle()
    assert fake.placed[0][:2] == ("crypto", "BTC/USD") and fake.placed[0][2] == pytest.approx(5000)
    fake.pos = [{"symbol": "BTCUSD", "qty": "49", "qty_available": "49", "current_price": "101", "unrealized_plpc": "0"}]
    b2 = B.Bot(); b2.reconcile(fake.positions())
    stop = [p for p in fake.placed if p[0] == "stop"][0]
    assert stop[3] == pytest.approx(101 * 0.92, abs=0.01)


def test_stock_stop_hit_is_recorded(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.cycle()
    fake.pos = []                                            # bracket stop fired on Alpaca's side
    o = fake.orders_["o0"]; o["legs"][1].update({"status": "filled", "filled_avg_price": "97.97"})
    b2 = B.Bot(); b2.reconcile([])
    t = b2.ledger["trades"][0]
    assert t["status"] == "closed" and "stop" in t["exitReason"] and t["pnl"] < 0


def test_bad_news_sells_holding(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.cycle()
    b.ledger["trades"][0]["openedAt"] = T(NOW - timedelta(hours=2))
    b.s["events"]["xom-lawsuit"] = {"key": "xom-lawsuit", "summary": "XOM hit with huge lawsuit", "category": "company_bad_news",
                                     "firstSeen": T(NOW), "items": [{"id": "1", "publisher": "Reuters", "kind": "news", "title": "", "url": ""}],
                                     "assets": {"XOM": {"direction": "down", "confidence": 0.8, "why": ""}}, "memes": []}
    fake.pos = [{"symbol": "XOM", "qty": "49", "current_price": "101", "unrealized_plpc": "0"}]
    b.reconcile(fake.positions()); b.bad_news_exits()
    assert ("sell", "XOM") in fake.placed and b.ledger["trades"][0]["exitReason"].startswith("bad news")


def test_meme_coins_never_traded(monkeypatch):
    from trading_bot import halal
    assert not halal.allowed("DOGE/USD", {"crypto": {"DOGE/USD": {}}})
    assert not halal.allowed("SPY", {"stocks": {"SPY": {}}})
    assert not halal.allowed("AAVE/USD", {"crypto": {"AAVE/USD": {}}})
    assert halal.allowed("BTC/USD", UNIVERSE)


def test_watch_mode(monkeypatch):
    from trading_bot import watch
    prices = iter([1.0, 1.21])
    monkeypatch.setattr(watch, "_cg_id", lambda t, n, c: "dogecoin")
    monkeypatch.setattr(watch, "_prices", lambda ids: {"dogecoin": next(prices)})
    s = {}
    ev = {"k": {"key": "k", "summary": "Celebrity pumps DOGE", "memes": [{"ticker": "DOGE", "direction": "up"}]}}
    watch.update(s, ev); watch.update(s, ev)
    w = s["watch"][0]
    assert w["status"] == "closed" and w["exitReason"] == "target +20%" and w["pnlPct"] == 20.0


def test_halal_screen_rules():
    from trading_bot import halal
    assert halal.sic_reason(6021) and halal.sic_reason(2082) and halal.sic_reason(3761)
    assert halal.sic_reason(1311) is None and halal.sic_reason(3674) is None
    ok, why, _ = halal.screen_stock("LMT", {}, 400)
    assert not ok and "nuclear" in why
    facts = {"facts": {"us-gaap": {"LongTermDebt": {"units": {"USD": [{"val": 50e9, "end": "2026-06-30", "form": "10-Q", "filed": "x"}]}}},
                       "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [{"val": 1e9, "end": "2026-07-01"}]}}}}}
    assert halal.total_debt(facts) == 50e9 and halal.shares_out(facts) == 1e9


def test_rss_parsing():
    from trading_bot.news import parse_rss
    xml = """<rss><channel><item><title>Fed cuts rates by half a point - Reuters</title><link>https://news.google.com/x</link>
             <pubDate>Mon, 09 Nov 2026 14:00:00 GMT</pubDate><source url="https://www.reuters.com">Reuters</source></item></channel></rss>"""
    it = parse_rss(xml, "Google News")[0]
    assert it["publisher"] == "Reuters" and it["title"] == "Fed cuts rates by half a point"


def test_report_and_publish_schedule(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    from trading_bot import report, publish
    b = B.Bot(); b.universe = UNIVERSE; b.cycle()
    st = report.write(b)
    assert st["team"] == "trading" and st["account"]["equity"] == 100000.0 and st["positions"]
    assert publish.due({"publishNow": True})
    assert not publish.due({"publishNow": True, "lastPublish": util.iso()})


def test_paper_only_guard():
    from trading_bot.alpaca import Alpaca
    with pytest.raises(SystemExit):
        Alpaca(key="a", secret="b", trading_url="https://api.alpaca.markets")


def test_backtest_exit_logic():
    from trading_bot.backtest import exit_for, stats
    t0 = NOW - timedelta(days=2)
    bars = [{"t": T(t0 + timedelta(minutes=5 * i)), "o": 100, "h": 100.5 + i * 1.0, "l": 99.5, "c": 100} for i in range(30)]
    ex = exit_for({"t": T(t0), "symbol": "BTC/USD", "entry": 100.0}, bars, [])
    assert ex["exitReason"] == "target +20%" and ex["exit"] == pytest.approx(120)
    s = stats([{"pnl": 300, "pnlPct": 6, "exitT": T(NOW), "exitReason": "target +6%"}])
    assert s["winRate"] == 100 and s["totalPct"] == 0.3


# ---------------------------------------------------------------- server move (Nov 9): bug fix, event log, 7-day report, long backtest
def test_triage_model_is_a_list_of_flash_lite(monkeypatch):
    import trading_bot.triage as TR
    monkeypatch.setattr(TR.gemini, "_triage_set", False, raising=False)
    monkeypatch.setattr(TR.gemini, "_model", None)
    monkeypatch.setattr(TR.gemini, "_req", lambda *a, **k: {"models": [
        {"name": "models/gemini-2.5-flash", "supportedGenerationMethods": ["generateContent"]},
        {"name": "models/gemini-2.5-flash-lite", "supportedGenerationMethods": ["generateContent"]}]})
    TR.use_triage_model()
    assert TR.gemini._model == ["gemini-2.5-flash-lite"]          # a list, and never the teams' Flash model
    assert TR.gemini.model() == "gemini-2.5-flash-lite"


def test_paper_url_is_hardcoded():
    assert C.ALPACA_TRADING_URL == "https://paper-api.alpaca.markets"


def test_risk_vetoes_are_logged_and_reported(monkeypatch, tmpdirs):
    import trading_bot.weekly as W
    monkeypatch.setattr(W, "LEDGER", tmpdirs / "data" / "ledger.json")
    fake = FakeAlpaca()
    fake.equity = 96000.0; fake.last_equity = 100000.0          # down 4% today -> daily halt
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.ledger["startEquity"] = 100000.0; b.ledger["startedAt"] = T(NOW - timedelta(days=1)); b.cycle()
    assert not fake.placed
    rules = {e["rule"] for e in util.read_events()}
    assert "daily_loss_halt" in rules
    r = W.build(None, now=NOW + timedelta(minutes=1))
    assert r["status"] == "running" and r["day"] == 2
    assert any(g["rule"] == "daily_loss_halt" for g in r["riskRules"])
    assert "Every risk-rule trigger" in W.markdown(r)


def test_weekly_report_numbers(monkeypatch, tmpdirs):
    import trading_bot.weekly as W
    led = tmpdirs / "data" / "ledger.json"
    monkeypatch.setattr(W, "LEDGER", led)
    s = NOW - timedelta(days=8)
    util.write_json(led, {"startEquity": 100000.0, "startedAt": T(s), "spyStart": 500.0,
        "equity": [{"t": T(s + timedelta(days=1)), "equity": 101000.0, "spy": 505.0},
                   {"t": T(s + timedelta(days=2)), "equity": 98980.0, "spy": 501.0},
                   {"t": T(s + timedelta(days=6)), "equity": 100500.0, "spy": 510.0},
                   {"t": T(s + timedelta(days=7, hours=5)), "equity": 90000.0, "spy": 400.0}],   # after the week: ignored
        "trades": [
            {"symbol": "XOM", "status": "closed", "openedAt": T(s + timedelta(days=1)), "closedAt": T(s + timedelta(days=2)),
             "entryPrice": 100, "exitPrice": 106, "qty": 10, "pnl": 60.0, "pnlPct": 6.0, "exitReason": "target +6% hit"},
            {"symbol": "NVDA", "status": "closed", "openedAt": T(s + timedelta(days=2)), "closedAt": T(s + timedelta(days=3)),
             "entryPrice": 100, "exitPrice": 97, "qty": 10, "pnl": -30.0, "pnlPct": -3.0, "exitReason": "stop-loss -3% hit"},
            {"symbol": "AMD", "status": "cancelled", "openedAt": T(s + timedelta(days=2))}]})
    util.event("risk", "stop_loss_-3%", "x", "NVDA")
    util.event("error", "cycle", "boom")
    r = W.build(None, now=NOW)
    assert r["status"] == "final"
    assert r["trades"]["opened"] == 2 and r["trades"]["winRate"] == 50.0 and r["trades"]["realizedPnl"] == 30.0
    assert r["account"]["maxDrawdownPct"] == pytest.approx(-2.0, abs=0.01)    # 101000 -> 98980
    assert r["account"]["spyPct"] == 2.0                                       # 500 -> 510, last point in the week
    # events were written "now" (after the week ended) so they fall outside the window
    assert r["errors"] == []


def test_backtest_triage_budget_and_resume(monkeypatch, tmpdirs):
    import trading_bot.backtest as BT, trading_bot.triage as TR
    monkeypatch.setattr(BT, "CACHE", tmpdirs / "local" / "bt.json")
    calls = []
    def fake_triage(batch, ev, uni, held, raise_on_fail=False):
        calls.append(len(batch))
        return [{"key": "k" + batch[0]["id"], "is_market_news": True, "summary": "s", "item_ids": [b["id"] for b in batch],
                 "assets": [{"symbol": "XOM", "direction": "up", "confidence": 0.8}]}]
    monkeypatch.setattr(TR, "triage", fake_triage)
    by_day = {f"2026-0{m}-01": [{"id": f"{m}{i}", "time": f"2026-0{m}-01T15:0{i}:00Z", "symbols": []} for i in range(3)]
              for m in range(1, 6)}
    ev, info = BT.triage_all(by_day, UNIVERSE, max_calls=2)
    assert info["calls"] == 2 and info["daysRead"] == 2 and "budget" in info["stopped"]
    ev, info = BT.triage_all(by_day, UNIVERSE, max_calls=10)        # next run: only the 3 new days cost calls
    assert info["calls"] == 3 and info["daysRead"] == 5 and not info["stopped"] and len(calls) == 5
    assert all(e["confirmedAt"] for e in ev.values())


def test_backtest_simulation_applies_risk_rules(monkeypatch):
    monkeypatch.setenv("PER_TRADE_PCT", "5")                              # old fixed 5% sizing
    import trading_bot.backtest as BT
    news_at = (NOW - timedelta(days=4)).replace(hour=15, minute=0, second=0, microsecond=0)   # 10-11 AM New York
    while news_at.weekday() >= 5:
        news_at -= timedelta(days=1)
    class A(FakeAlpaca):
        def stock_bars(self, syms, tf, start, end=None, limit=None, **kw):
            return {s: bars_spike(news_at=news_at, days=12) for s in syms}
    syms = ["XOM", "CVX", "COP", "OXY", "EOG", "DVN", "XOM"]
    events = {}
    for i, s in enumerate(syms):
        t = news_at - timedelta(minutes=1)
        events[f"e{i}"] = {"key": f"e{i}", "summary": "oil", "firstSeen": T(t), "confirmedAt": T(t + timedelta(minutes=1)),
                           "items": [{"time": T(t)}, {"time": T(t)}], "assets": {s: {"direction": "up", "confidence": 0.9}}}
    trades, rules = BT.simulate(A(), events, NOW - timedelta(days=10), NOW)
    assert 0 < len(trades) <= C.RISK["max_open_positions"]
    assert rules.get("max invested", 0) + rules.get("already holding it", 0) >= 1
    for t in trades:
        assert t["qty"] * t["entry"] <= 100000 * 0.05 + 1


def test_live_key_refused():
    from trading_bot.alpaca import Alpaca
    with pytest.raises(SystemExit):
        Alpaca(key="AKLIVE123", secret="b")


# ---------------------------------------------------------------- Nov 10: empty watchlist (SEC 403) + plain-words tab
def test_sec_user_agent_has_contact_email():
    import trading_bot.halal as H
    assert "@" in H.sec_ua()          # the SEC answers 403 to any User-Agent without a contact email


def test_sec_down_still_trades_coins_and_etfs_and_retries_hourly(monkeypatch, tmpdirs):
    import trading_bot.halal as H
    calls = []
    def boom(url):
        calls.append(url)
        raise util.HttpError(403, "<!DOCTYPE html><html>Undeclared Automated Tool</html>", url)
    monkeypatch.setattr(H, "_sec", boom)
    u = H.build_universe(FakeAlpaca())
    assert u["partial"] and len(u["crypto"]) == len(C.CRYPTO_ALLOWED)
    assert set(u["stocks"]) == set(C.SHARIAH_ETFS) - set(C.BLOCKLIST)
    assert "DOCTYPE" not in u["problem"]
    H.build_universe(FakeAlpaca())              # inside the hour: no new SEC call
    assert len(calls) == 1
    u2 = util.read_json(H.UNIVERSE_FILE); u2["retryAt"] = T(NOW - timedelta(minutes=1)); util.write_json(H.UNIVERSE_FILE, u2)
    H.build_universe(FakeAlpaca())              # after the hour: tries again
    assert len(calls) == 2
    assert H.allowed("BTC/USD", u) and not H.allowed("XOM", u)     # company stocks stay blocked until verified


def test_sec_works_builds_full_list(monkeypatch, tmpdirs):
    import trading_bot.halal as H
    def sec(url):
        if "company_tickers" in url:
            return {"0": {"ticker": "XOM", "cik_str": 34088}}
        if "submissions" in url:
            return {"sic": "2911", "sicDescription": "Petroleum Refining"}
        return {"facts": {"us-gaap": {"LongTermDebt": {"units": {"USD": [{"form": "10-K", "end": "2026-06-30", "val": 4e10}]}}},
                          "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [{"end": "2026-06-30", "val": 4e9}]}}}}}
    monkeypatch.setattr(H, "_sec", sec)
    monkeypatch.setattr(C, "THEMES", {"oil_gas": ["XOM"], "shariah_etfs": ["SPUS"]})
    class A(FakeAlpaca):
        def get(self, path, params=None, data=False): return {"trades": {"XOM": {"p": 110.0}}}
    u = H.build_universe(A())
    assert not u.get("partial") and "XOM" in u["stocks"]


def test_plain_words_summary(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "supply shock"}])
    import trading_bot.report as R
    b = B.Bot(); b.cycle()
    fake.equity = 100250.0
    st = R.write(b)
    p = st["plain"]
    assert p["top"].startswith("Up $250.00 since start")
    assert any("Scanned the news" in x for x in p["today"])
    assert p["holding"] and "Allowed to trade" in p["watchlist"]


def test_backtest_skips_a_broken_gemini_reply(monkeypatch, tmpdirs):
    import trading_bot.backtest as BT, trading_bot.triage as TR
    monkeypatch.setattr(BT, "CACHE", tmpdirs / "local" / "bt.json")
    n = []
    def flaky(batch, ev, uni, held, raise_on_fail=False):
        n.append(1)
        if batch[0]["id"] == "a0":
            raise ValueError("Expecting ':' delimiter")
        return []
    monkeypatch.setattr(TR, "triage", flaky)
    by_day = {"2026-01-01": [{"id": "a0", "time": "2026-01-01T15:00:00Z", "symbols": []}],
              "2026-01-02": [{"id": "b0", "time": "2026-01-02T15:00:00Z", "symbols": []}]}
    ev, info = BT.triage_all(by_day, UNIVERSE, max_calls=10)
    assert info["daysRead"] == 2 and not info["stopped"] and len(n) == 3     # retried once, skipped, carried on


# ---------------------------------------------------------------- Nov 11: rule modes, replay, new sources
def test_rule_modes_only_change_entry_filters(monkeypatch):
    for m in ("strict", "loose", "any"):
        monkeypatch.setenv("TRADING_RULES", m)
        R = C.confirm_rules()
        assert R["mode"] == m and R["max_move_pct"] == 0.03
    assert C.confirm_rules("loose")["min_rvol"] == 1.2 and C.confirm_rules("strict")["min_rvol"] == 1.5
    assert C.RISK["stop_loss_pct"] == 0.08 and C.RISK["daily_loss_halt_pct"] == 0.03 and C.RISK["total_loss_kill_pct"] == 0.10
    S, L, A = (C.confirm_rules(m) for m in ("strict", "loose", "any"))
    one_bz, one_247, one_x = {"Benzinga"}, {"24/7 Wall St."}, {"X"}
    assert not C.sources_ok(one_bz, one_bz, S)[0]
    assert C.sources_ok(one_bz, one_bz, L)[0] and not C.sources_ok(one_247, one_247, L)[0]
    assert C.sources_ok(one_247, one_247, A)[0]
    assert not C.sources_ok(one_x, set(), A)[0]                          # X/Reddit alone is never enough


def test_replay_builds_events_per_mode():
    import trading_bot.replay as RP
    dec = [{"t": T(NOW - timedelta(hours=3)), "symbol": "TSLA", "outcome": "waiting", "why": "only 1 source(s) so far: 24/7 Wall St.", "event": "e1"},
           {"t": T(NOW - timedelta(hours=2)), "symbol": "XOM", "outcome": "waiting", "why": "only 1 source(s) so far: Benzinga", "event": "e2"},
           {"t": T(NOW - timedelta(hours=1)), "symbol": "CVX", "outcome": "waiting", "why": "volume only 0.9x normal (need 1.5x)", "event": "e3"}]
    rows = RP.stories(dec, NOW - timedelta(days=1))
    assert {k: len(RP.events_for(rows, k)) for k in ("strict", "loose", "any")} == {"strict": 1, "loose": 2, "any": 3}


def test_yahoo_and_reddit_sources(monkeypatch):
    import trading_bot.news as N
    rss = ('<rss><channel><item><title>Exxon raises output</title><link>https://x</link>'
           f'<pubDate>{NOW.strftime("%a, %d %b %Y %H:%M:%S +0000")}</pubDate></item></channel></rss>')
    monkeypatch.setattr(N, "http", lambda *a, **k: rss)
    got = N.yahoo_news(["XOM", "CVX", "BTC/USD"], NOW - timedelta(hours=1))
    assert got and got[0]["publisher"] == "Yahoo Finance"
    post = {"data": {"children": [{"data": {"title": "XOM to the moon", "created_utc": NOW.timestamp(), "permalink": "/r/x"}}]}}
    monkeypatch.setattr(N, "_reddit_request", lambda *a, **k: post)
    monkeypatch.setattr(N.time, "sleep", lambda s: None)
    st = {}
    got = N.reddit_direct(NOW - timedelta(hours=1), st)
    assert got and got[0]["kind"] == "social" and st["socialStatus"]["items"] == len(got)


def test_reddit_user_agent_and_backoff(monkeypatch):
    import io, urllib.error, urllib.request
    import trading_bot.news as N
    monkeypatch.delenv("REDDIT_USER_AGENT", raising=False)
    assert N.reddit_ua().startswith("linux:agent-hq-news-scout:") and "(by /u/" in N.reddit_ua()
    monkeypatch.setenv("REDDIT_USER_AGENT", "linux:my-bot:2.0 (by /u/omar)")
    assert N.reddit_ua() == "linux:my-bot:2.0 (by /u/omar)"
    calls, waits = [], []

    class Resp(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_open(req, timeout=None):
        calls.append(req.get_header("User-agent"))
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 429 if len(calls) == 1 else 403, "x",
                                         {"Retry-After": "5"} if len(calls) == 1 else {}, io.BytesIO(b""))
        return Resp(b'{"ok": 1}')
    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(N.time, "sleep", waits.append)
    assert N._reddit_request("https://www.reddit.com/r/x/new.json") == {"ok": 1}
    assert calls == ["linux:my-bot:2.0 (by /u/omar)"] * 3
    assert waits[0] == 5.0 and 4 <= waits[1] <= 5                      # Retry-After honoured, then 2*2^1 + jitter

    def always_403(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 403, "x", {}, io.BytesIO(b"blocked"))
    monkeypatch.setattr(urllib.request, "urlopen", always_403)
    try:
        N._reddit_request("https://www.reddit.com/r/x/new.json")
        assert False, "should raise"
    except N.HttpError as e:
        assert e.code == 403


def test_aggressive_carries_overnight_news_to_next_morning():
    from trading_bot import market as M
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    night = datetime(2026, 11, 10, 20, 0, tzinfo=ny)                 # Tuesday 8 PM
    ch = M.next_session_checks(night)
    assert ch[0] == datetime(2026, 11, 11, 9, 40, tzinfo=ny) and ch[-1].hour == 11
    fri = datetime(2026, 11, 13, 18, 0, tzinfo=ny)                   # Friday evening -> Monday
    assert M.next_session_checks(fri)[0].weekday() == 0
    assert M.carry_ok(night, datetime(2026, 11, 11, 10, 0, tzinfo=ny))
    assert not M.carry_ok(night, datetime(2026, 11, 11, 14, 0, tzinfo=ny))
    assert not M.carry_ok(datetime(2026, 11, 11, 10, 0, tzinfo=ny), datetime(2026, 11, 11, 10, 30, tzinfo=ny))
    R = C.confirm_rules("aggressive")
    assert R["min_rvol"] == 0.0 and R["carry_overnight"] and C.RISK["stop_loss_pct"] == 0.08


def test_aggressive_ignores_volume_but_still_needs_price_move():
    from trading_bot import market as M
    news_at = (NOW - timedelta(days=4)).replace(hour=15, minute=0, second=0, microsecond=0)   # 10 AM New York
    while news_at.weekday() >= 5:
        news_at -= timedelta(days=1)
    at = news_at + timedelta(hours=1)
    flat = [b for b in bars_spike(news_at=news_at, days=12) if util.parse_time(b["t"]) <= at]
    for b in flat:
        b["v"] = 100                                                 # volume never above normal
    R = C.confirm_rules("aggressive")
    assert M.confirm(None, "XOM", "up", T(news_at), now=at, bars=flat, rules=R)["passed"]
    assert not M.confirm(None, "XOM", "up", T(news_at), now=at, bars=flat, rules=C.confirm_rules("any"))["passed"]


def test_ultra_buys_on_news_even_if_price_dips_but_keeps_risk_limits(monkeypatch):
    from trading_bot import market as M
    news_at = NOW - timedelta(hours=2)
    bars = bars_spike(news_at=news_at, days=12)
    for b in bars:
        if util.parse_time(b["t"]) > news_at:
            for k in ("o", "h", "l", "c"):
                b[k] = float(b[k]) * 0.985                           # falls 1.5% after the news
    U = C.confirm_rules("ultra")
    assert M.confirm(None, "XOM", "up", T(news_at), now=NOW, bars=bars, rules=U)["passed"]
    assert not M.confirm(None, "XOM", "up", T(news_at), now=NOW, bars=bars, rules=C.confirm_rules("aggressive"))["passed"]
    assert U["skip_deep"] and C.RISK["stop_loss_pct"] == 0.08 and C.RISK["total_loss_kill_pct"] == 0.10


def test_ultra_mode_buys_without_tradingagents(monkeypatch, tmpdirs):
    monkeypatch.setenv("TRADING_RULES", "ultra")
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "supply shock"}])
    import trading_bot.deep as D
    monkeypatch.setattr(D, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("TradingAgents should not run")))
    B.Bot().cycle()
    assert fake.placed


def test_wsb_buzz_only_new_or_jumping_halal_tickers(monkeypatch):
    import trading_bot.news as N
    rows = [{"ticker": "TSLA", "no_of_comments": 120, "sentiment": "Bullish", "sentiment_score": 0.21},
            {"ticker": "GME", "no_of_comments": 300, "sentiment": "Bullish", "sentiment_score": 0.4},   # not on halal list
            {"ticker": "XOM", "no_of_comments": 5, "sentiment": "Bearish", "sentiment_score": -0.1}]   # too quiet
    seen = {}
    monkeypatch.setattr(N, "http", lambda *a, **k: (seen.update(k), rows)[1])
    st = {}
    got = N.wsb_buzz(st, ["TSLA", "XOM", "BTC/USD"])
    assert [g["symbols"] for g in got] == [["TSLA"]] and got[0]["kind"] == "social" and got[0]["publisher"] == "Reddit"
    assert N.wsb_buzz(st, ["TSLA"]) == []                                  # same buzz: not repeated
    rows[0]["no_of_comments"] = 200
    assert len(N.wsb_buzz(st, ["TSLA"])) == 1                              # jumped 120 -> 200
    monkeypatch.setenv("TRADESTIE_API_KEY", "k")
    N.wsb_buzz(st, ["TSLA"])
    assert seen["headers"] == {"X-Api-Key": "k"}


def test_auto_sizing_scales_with_confidence_inside_the_cap(monkeypatch):
    from trading_bot import risk
    monkeypatch.delenv("PER_TRADE_PCT", raising=False); monkeypatch.setenv("INVEST_PCT", "25")
    acct = {"equity": "100000", "last_equity": "100000", "cash": "100000"}
    weak, _ = risk.size_order(acct, 100, confidence=0.55)
    strong, _ = risk.size_order(acct, 100, confidence=0.95)
    assert 400 < weak < 3000 and 8000 < strong <= 25000 / 3 + 1           # 25% cap = $25,000, one trade max 1/3
    acct2 = {"equity": "100000", "last_equity": "100000", "cash": "80000"}  # $20k already invested
    left, _ = risk.size_order(acct2, 100, confidence=0.95)
    assert left <= 5000.01                                                 # never past the 25% cap


def test_profit_is_set_aside_unless_cant_miss(monkeypatch):
    from trading_bot import risk
    monkeypatch.delenv("PER_TRADE_PCT", raising=False); monkeypatch.setenv("INVEST_PCT", "100")
    acct = {"equity": "120", "last_equity": "120", "cash": "120"}               # started at $100, now $120
    normal, _ = risk.size_order(acct, 10, confidence=0.75, start_equity=100)
    cant_miss, _ = risk.size_order(acct, 10, confidence=0.95, start_equity=100)
    assert normal <= 100 / 3 + 0.01                                         # from the $100 base, not $120 (max 1/3 a trade)
    assert cant_miss > 100 / 3 + 1                                          # can use the $20 set aside
    full = {"equity": "120", "last_equity": "120", "cash": "1"}             # $119 already invested
    ok, why = risk.can_open("XOM", full, [], [], {}, 100, confidence=0.7)
    assert not ok and "set aside" in why
    assert risk.can_open("XOM", full, [], [], {}, 100, confidence=0.95)[0]
    down = {"equity": "90", "last_equity": "90", "cash": "90"}               # below the start: uses what's there
    assert C.invest_base(90, 100, 0.6) == 90


# ---------------------------------------------------------------- Nov 20: Coach (learns from its own trades) + buy the dip
def _closed(sym, pnl, conf=0.65, pubs=("Benzinga",), days_ago=2):
    t = NOW - timedelta(days=days_ago)
    return {"symbol": sym, "status": "closed", "openedAt": T(t - timedelta(hours=3)), "closedAt": T(t), "pnl": pnl,
            "pnlPct": pnl / 50, "reason": {"confidence": conf, "publishers": list(pubs)}}


def test_coach_learns_inside_safe_limits(monkeypatch, tmpdirs):
    import trading_bot.coach as CO
    class A(FakeAlpaca):
        def stock_bars(self, syms, tf, start, end=None, limit=None, **kw): return {}
    losers = [_closed("TSLA", -60, 0.62, days_ago=d) for d in (5, 4, 3)] + [_closed("XOM", -40, 0.6, ("24/7 Wall St.",), d) for d in (6, 2)]
    r = CO.run(A(), {"trades": losers}, now=NOW)
    k = r["knobs"]
    assert k["aggression"] < 1.0 and k["min_confidence"] > 0.6                # losing -> smaller, pickier
    assert "TSLA" in r["avoid"] and r["history"] and r["lessons"]
    for _ in range(30):                                                       # never past the safe ranges
        r = CO.run(A(), {"trades": losers}, now=NOW)
    assert r["knobs"]["aggression"] >= 0.5 and r["knobs"]["min_confidence"] <= 0.8
    assert C.confirm_rules("ultra")["min_confidence"] == r["knobs"]["min_confidence"]
    assert C.RISK["stop_loss_pct"] == 0.08 and C.RISK["total_loss_kill_pct"] == 0.10   # Omar's limits untouched
    CO.reset()
    assert C.coach()["knobs"] == CO.DEFAULTS


def test_coach_winning_trades_bigger_and_trust(monkeypatch, tmpdirs):
    import trading_bot.coach as CO
    class A(FakeAlpaca):
        def stock_bars(self, syms, tf, start, end=None, limit=None, **kw): return {}
    winners = [_closed(s, 80, 0.75, ("Reuters",), d) for s, d in zip(["XOM", "CVX", "AMD", "NVDA", "LLY"], range(1, 6))]
    r = CO.run(A(), {"trades": winners}, now=NOW)
    assert r["knobs"]["aggression"] > 1.0 and r["trust"]["Reuters"] > 1.0
    assert C.trade_weight(0.75, 1, ["Reuters"]) > C.trade_weight(0.75, 1, ["Nobody"])


def test_coach_checks_missed_opportunities(monkeypatch, tmpdirs):
    import trading_bot.coach as CO
    day0 = (NOW - timedelta(days=3)).replace(hour=16)
    for i, s in enumerate(["AMD", "NVDA", "MU", "INTC", "AMAT"]):
        CO.log_decision({"t": T(day0 + timedelta(minutes=i)), "symbol": s, "outcome": "skipped",
                         "why": "moved +3.40% while being analysed, too late", "event": "chips rally"})
    class A(FakeAlpaca):
        def stock_bars(self, syms, tf, start, end=None, limit=None, **kw):
            return {s: [{"t": T(day0.replace(hour=5)), "c": 100.0}, {"t": T((day0 + timedelta(days=1)).replace(hour=5)), "c": 103.0}] for s in syms}
    r = CO.run(A(), {"trades": []}, now=NOW)
    assert r["knobs"]["max_move_pct"] > 0.03 and r["missed"] and r["missed"][0]["nextDayPct"] == 3.0


def test_dip_buy_when_market_falls(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    b = B.Bot()
    b.universe = {"stocks": {"SPUS": {}, "HLAL": {}, "XOM": {}}, "crypto": {}}
    today = util.now_et().date()
    monkeypatch.setattr(fake, "stock_bars", lambda syms, tf, start, end=None, limit=None:
                        {"SPY": [{"t": T(NOW - timedelta(days=1, hours=2)), "c": 500.0}]} if tf == "1Day" else {})
    monkeypatch.setattr(fake, "latest_price", lambda s: 490.0 if s == "SPY" else 40.0)        # SPY -2% today
    import trading_bot.risk as RK
    monkeypatch.setattr(RK, "stock_entry_window_open", lambda clock, now=None: (True, ""))
    b.dip_buys({"equity": "100000", "last_equity": "100000", "cash": "100000"}, {"is_open": True})
    bought = sorted(p[1] for p in fake.placed)
    assert bought == ["HLAL", "SPUS"]
    t = [x for x in b.ledger["trades"] if x.get("strategy") == "dip"][0]
    assert t["stop"] == pytest.approx(40 * 0.93, abs=0.01)
    b.dip_buys({"equity": "100000", "last_equity": "100000", "cash": "100000"}, {"is_open": True})
    assert len(fake.placed) == 2                                                               # once a day


def test_ape_buzz_flags_jumps_once_a_day(monkeypatch):
    import trading_bot.news as N
    data = {"all-stocks": {"results": [
                {"rank": "5", "ticker": "TSLA", "name": "Tesla", "mentions": "300", "mentions_24h_ago": "100", "rank_24h_ago": "6"},
                {"rank": "1", "ticker": "GME", "mentions": "900", "mentions_24h_ago": "100", "rank_24h_ago": "40"},   # not halal-listed
                {"rank": "8", "ticker": "NVDA", "mentions": "200", "mentions_24h_ago": "180", "rank_24h_ago": "9"}]},  # no jump
            "all-crypto": {"results": [{"rank": "12", "ticker": "SOL", "mentions": "60", "mentions_24h_ago": "50", "rank_24h_ago": "40"}]}}
    monkeypatch.setattr(N, "http", lambda m, url, **k: data[url.rsplit("/", 1)[1]])
    st = {}
    got = N.ape_buzz(st, ["TSLA", "NVDA"], crypto=["SOL/USD", "BTC/USD"])
    assert sorted(g["symbols"][0] for g in got) == ["SOL/USD", "TSLA"] and all(g["kind"] == "social" for g in got)
    assert N.ape_buzz(st, ["TSLA", "NVDA"], crypto=["SOL/USD"]) == []          # once per ticker per day


def test_no_direct_reddit_without_keys(monkeypatch):
    import trading_bot.news as N
    monkeypatch.delenv("REDDIT_CLIENT_ID", raising=False)
    monkeypatch.setattr(N, "agent_reach_available", lambda: False)
    monkeypatch.setattr(N, "reddit_direct", lambda *a: (_ for _ in ()).throw(AssertionError("should not call Reddit")))
    st = {}
    assert N.social_news(NOW, st) == [] and "ApeWisdom" in st["socialStatus"]["source"]


# ---------------------------------------------------------------- Nov 23: returning stories are NEW news; retry failed triage
def test_returning_story_is_a_new_wave(monkeypatch):
    from trading_bot import triage as TR
    old = T(NOW - timedelta(days=11))
    events = {"nvda-surge": {"key": "nvda-surge", "category": "x", "summary": "old", "firstSeen": old, "lastSeen": T(NOW - timedelta(hours=1)),
                             "items": [{"id": "a", "time": old}], "assets": {"NVDA": {"direction": "up", "confidence": 0.9, "why": ""}}, "memes": []}}
    new = {"b": {"id": "b", "publisher": "Reuters", "kind": "news", "title": "Huang back as CEO", "url": "u", "time": T(NOW - timedelta(minutes=5))}}
    TR.merge(events, [{"key": "nvda-surge", "summary": "Nvidia surges", "item_ids": ["b"],
                       "assets": [{"symbol": "NVDA", "direction": "up", "confidence": 0.95}]}], new)
    waves = [k for k in events if k.startswith("nvda-surge@")]
    assert len(waves) == 1
    w = events[waves[0]]
    assert w["firstSeen"] == new["b"]["time"] and [i["id"] for i in w["items"]] == ["b"]     # fresh, own key
    # more headlines an hour later join the same new wave
    more = {"c": {"id": "c", "publisher": "CNBC", "kind": "news", "title": "Nvidia +25%", "url": "u", "time": T(NOW + timedelta(minutes=50))}}
    TR.merge(events, [{"key": "nvda-surge", "item_ids": ["c"], "assets": []}], more)
    assert [i["id"] for i in events[waves[0]]["items"]] == ["b", "c"]


def test_failed_triage_headlines_are_retried(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    import trading_bot.triage as TR
    def boom(items, *a, **k):
        TR.FAILED_IDS.clear(); TR.FAILED_IDS.extend(i["id"] for i in items); return []
    monkeypatch.setattr(TR, "triage", boom)
    import trading_bot.news as N
    monkeypatch.setattr(N, "collect", lambda a, s, include_social, symbols=(): (s.setdefault("seenNews", []).insert(0, "x1"), [{"id": "x1"}])[1])
    b = B.Bot(); b.cycle()
    assert "x1" not in b.s["seenNews"]


def test_core_holding_rides_the_market(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    import trading_bot.risk as RK
    monkeypatch.setattr(RK, "stock_entry_window_open", lambda clock, now=None: (True, ""))
    monkeypatch.setattr(fake, "latest_price", lambda s: 50.0)
    plain = []
    fake.buy_stock = lambda sym, qty, cid: (plain.append((sym, qty)), {"id": "o-" + sym})[1]
    monkeypatch.setenv("INVEST_PCT", "50"); monkeypatch.delenv("CORE_PCT", raising=False)
    b = B.Bot(); b.universe = {"stocks": {"SPUS": {}, "HLAL": {}, "XOM": {}}, "crypto": {}}
    acct = {"equity": "100000", "last_equity": "100000", "cash": "100000"}
    b.core_buys(acct, {"is_open": True})
    assert sorted(p[0] for p in plain) == ["HLAL", "SPUS"]
    assert sum(q * 50 for _, q in plain) == pytest.approx(15000, abs=100)     # default 30% of the 50% budget
    assert all(t["strategy"] == "core" for t in b.ledger["trades"])
    b.core_buys(acct, {"is_open": True})
    assert len(plain) == 2                                                    # once a day
    monkeypatch.setenv("CORE_PCT", "0")
    b.s["coreDate"] = None; b.ledger["trades"] = []; plain.clear()
    b.core_buys(acct, {"is_open": True})
    assert plain == []                                                        # tb core 0 = off


def test_ultra_skips_falling_knives():
    from trading_bot import market as M
    news_at = (NOW - timedelta(days=4)).replace(hour=15, minute=0, second=0, microsecond=0)
    while news_at.weekday() >= 5:
        news_at -= timedelta(days=1)
    at = news_at + timedelta(hours=1)
    bars = [b for b in bars_spike(news_at=news_at, days=12) if util.parse_time(b["t"]) <= at]
    for b in bars:
        if util.parse_time(b["t"]) > news_at:
            for k in ("o", "h", "l", "c"):
                b[k] = float(b[k]) * 0.95                                  # -5% after the news (like CRWD)
    assert not M.confirm(None, "CRWD", "up", T(news_at), now=at, bars=bars, rules=C.confirm_rules("ultra"))["passed"]


def test_triage_retries_when_gemini_overloaded(monkeypatch):
    import trading_bot.triage as TR
    calls = []
    def gen(prompt, **k):
        calls.append(list(TR.gemini._model or []))
        if len(calls) == 1:
            raise RuntimeError("All Gemini models failed. Last error: Gemini HTTP 503 UNAVAILABLE overloaded")
        return '{"events": []}', None
    monkeypatch.setattr(TR.gemini, "generate", gen)
    monkeypatch.setattr(TR, "use_triage_model", lambda: None)
    monkeypatch.setattr(TR.gemini, "_model", ["lite-x"])
    monkeypatch.setattr(TR, "FLASH_BACKUP", ["flash-y"])
    import time as _t
    monkeypatch.setattr(_t, "sleep", lambda s: None)
    TR.triage([{"id": "1", "publisher": "Reuters", "time": T(NOW), "title": "x", "summary": "", "symbols": []}], {}, UNIVERSE, [])
    assert len(calls) == 2 and calls[1] == ["lite-x", "flash-y"] and TR.FAILED_IDS == []
    assert TR.gemini._model == ["lite-x"]                                     # restored afterwards



@pytest.fixture(autouse=True)
def _fixed_bracket_by_default(monkeypatch):
    """Older tests check the fixed -3% / +6% bracket; trailing-stop tests turn it on themselves."""
    monkeypatch.setenv("TRAIL_PCT", "0")


def test_trailing_stop_lets_winners_run(monkeypatch, tmpdirs):
    monkeypatch.setenv("TRAIL_PCT", "3")
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.cycle()
    assert fake.placed and fake.placed[0][0] == "market"                       # plain buy, no +6% take-profit
    t = b.ledger["trades"][0]
    assert t["trail"] == 3
    fake.pos = [{"symbol": "XOM", "qty": str(t["qty"]), "qty_available": str(t["qty"]), "current_price": "101",
                 "unrealized_plpc": "0"}]
    b.reconcile(fake.pos)
    assert ("trailing", "XOM", t["qty"], 3.0) in fake.placed and t["stopOrderId"] and t["target"] is None
    # Alpaca's trailing stop fills after a big run-up
    fake.orders_[t["stopOrderId"]].update({"status": "filled", "filled_avg_price": "128.0"})
    fake.pos = []
    b.reconcile([])
    assert t["status"] == "closed" and t["exitReason"].startswith("trailing stop hit (+26.7%")


def test_crypto_trailing_raises_stop(monkeypatch, tmpdirs):
    monkeypatch.setenv("TRAIL_PCT", "3")
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    b = B.Bot()
    calls = []
    fake.cancel = lambda oid: calls.append(("cancel", oid))
    fake.crypto_stop = lambda sym, qty, stop, cid: (calls.append(("stop", stop)), {"id": "s2"})[1]
    t = {"id": "c1", "symbol": "BTC/USD", "asset": "crypto", "entryPrice": 100.0, "stop": 97.0, "qty": 1.0, "trail": 3.0,
         "stopOrderId": "s1", "target": 106.0}
    b.trail_crypto(t, 120.0)
    assert t["stop"] == pytest.approx(116.4) and ("cancel", "s1") in calls
    b.trail_crypto(t, 119.0)                                                     # no new high: stop stays
    assert t["stop"] == pytest.approx(116.4)


def test_dashboard_with_open_holdings_trailing_and_bracket(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    import trading_bot.report as R
    b = B.Bot()
    base = {"asset": "stock", "status": "open", "qty": 10, "entryPrice": 100.0, "openedAt": T(NOW), "stop": 97.0,
            "news": {"summary": "x"}, "reason": {}}
    b.ledger["trades"] = [{**base, "id": "a", "symbol": "NVDA", "trail": 3.0, "target": None},
                          {**base, "id": "b", "symbol": "XOM", "target": 106.0}]
    st = R.write(b)
    h = " | ".join(st["plain"]["holding"])
    assert "NVDA" in h and "trailing stop" in h and "sells at $106.00" in h


# ---------------------------------------------------------------- Market Study (trend + momentum + quality)
def _daily(prices, start="2025-01-01"):
    from datetime import date, timedelta as TD
    d0, out, d = date.fromisoformat(start), [], 0
    for p in prices:
        day = d0 + TD(days=d)
        while day.weekday() >= 5:
            d += 1; day = d0 + TD(days=d)
        out.append({"t": f"{day.isoformat()}T05:00:00Z", "o": p, "h": p, "l": p, "c": p, "v": 1000})
        d += 1
    return out


def test_study_scores_uptrends_and_downtrends():
    from trading_bot import study as S
    up = [100 * (1.002 ** i) * (1 + 0.01 * ((-1) ** i)) for i in range(300)]
    down = [100 * (0.998 ** i) * (1 + 0.01 * ((-1) ** i)) for i in range(300)]
    cu, cd = S.score(up, debt=0.05), S.score(down, debt=0.05)
    assert cu["uptrend"] and not cd["uptrend"]
    assert cu["score"] > 0 > cd["score"]
    assert S.score(up, debt=0.0)["score"] > S.score(up, debt=0.3)["score"]      # less debt ranks higher
    assert S.score(up[:30]) is None                                              # not enough history
    assert S.regime_on(up) and not S.regime_on(down)


def test_study_backtest_follows_trend_and_goes_to_cash():
    from trading_bot import study as S
    n = 520
    rise = [100 * (1.003 ** i) for i in range(n)]
    crash = [100 * (1.003 ** i) if i < 380 else 100 * (1.003 ** 380) * (0.99 ** (i - 380)) for i in range(n)]
    bars = {"SPY": _daily(rise), "SPUS": _daily(rise), "AAA": _daily(rise), "BBB": _daily(crash)}
    r = S.simulate(bars, {"stocks": {"AAA": {"debtToMarketCap": 0.1}, "BBB": {"debtToMarketCap": 0.1}}}, 12, n_s=2, n_c=0)
    assert r["returnPct"] > 0 and r["trades"] >= 1
    assert "BBB" not in r["holdingNow"]                      # the crashing stock was sold when its trend broke
    assert any(t["symbol"] == "BBB" for t in r["lastTrades"])
    assert r["spyReturnPct"] > 0


def test_trend_sleeve_runs_oneil_rule_with_bracket(monkeypatch, tmpdirs):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    import trading_bot.risk as RK
    from trading_bot import study as S
    monkeypatch.setattr(RK, "stock_entry_window_open", lambda clock, now=None: (True, ""))
    monkeypatch.setattr(fake, "latest_price", lambda s: 50.0)
    monkeypatch.setenv("INVEST_PCT", "50"); monkeypatch.setenv("CORE_PCT", "0")
    today = util.now_et().date().isoformat()
    card = lambda s, px=60: {"symbol": s, "crypto": False, "uptrend": True, "oneil": True, "score": 1.0, "price": px, "ma50": 55, "r6": 20}
    st = {"date": today, "regime": {"stocks": True, "coins": True},
          "picks": {"stocks": ["NVDA", "AVGO"], "coins": []}, "ranked": [card("NVDA"), card("AVGO")]}
    util.write_json(S.STUDY_FILE, st)
    b = B.Bot(); b.universe = {"stocks": {"NVDA": {}, "AVGO": {}}, "crypto": {"BTC/USD": {}}}
    acct = {"equity": "100000", "last_equity": "100000", "cash": "100000"}
    monkeypatch.setenv("TREND_PCT", "0")
    b.trend_sleeve(acct, {"is_open": True})
    assert fake.placed == [] and b.reserved(acct) == 0                    # tb trend 0 = off
    monkeypatch.setenv("TREND_PCT", "50")
    slot = 50000 * 0.5 / 10                                                # 10 O'Neil slots
    assert b.reserved(acct) == pytest.approx(2 * slot)                     # news trades leave the picks' money alone
    b.trend_sleeve(acct, {"is_open": True})
    br = sorted((p[1], p[3], p[4]) for p in fake.placed if p[0] == "bracket")
    assert [x[0] for x in br] == ["AVGO", "NVDA"]
    assert all(x[1] == pytest.approx(46.0) and x[2] == pytest.approx(60.0) for x in br)   # -8% stop / +20% target
    tr = [t for t in b.ledger["trades"] if t["strategy"] == "trend"]
    assert all(t["trail"] is None for t in tr) and sum(t["cost"] for t in tr) == pytest.approx(2 * slot, abs=100)
    # the next day nothing is sold by the study: only the bracket (stop / target) decides
    for t in tr: t["status"] = "open"
    st["ranked"] = [card("NVDA", px=40), card("AVGO")]; st["picks"]["stocks"] = ["AVGO"]
    util.write_json(S.STUDY_FILE, st)
    closed = []
    monkeypatch.setattr(b, "close", lambda t, why: closed.append(t["symbol"]))
    b.s["trendDate"] = None
    b.trend_sleeve(acct, {"is_open": True})
    assert closed == []
    # falling market: no new picks are bought
    st["regime"]["stocks"] = False; st["picks"]["stocks"] = ["MSFT"]; util.write_json(S.STUDY_FILE, st)
    b.s["trendDate"] = None; n = len(fake.placed)
    b.trend_sleeve(acct, {"is_open": True})
    assert len(fake.placed) == n


def test_market_wide_headlines_dont_sell_and_core_is_never_sold_on_news(monkeypatch):
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.8, "why": "x"}])
    b = B.Bot(); b.cycle()
    b.ledger["trades"][0]["openedAt"] = T(NOW - timedelta(hours=2))
    fed = {"key": "fed", "summary": "Odds of a December Fed rate cut fall", "category": "central_bank_hawkish", "firstSeen": T(NOW),
           "items": [{"id": "1", "publisher": "Reuters", "kind": "news", "title": "", "url": ""}], "memes": [],
           "assets": {s: {"direction": "down", "confidence": 0.9, "why": ""} for s in ("XOM", "SPY", "QQQ", "HLAL")}}
    b.s["events"]["fed"] = fed
    fake.pos = [{"symbol": "XOM", "qty": "49", "current_price": "101", "unrealized_plpc": "0"}]
    b.reconcile(fake.positions()); b.bad_news_exits()
    assert ("sell", "XOM") not in fake.placed                     # a Fed headline is not news about XOM
    b.s["events"]["oil"] = {**fed, "key": "oil", "summary": "Global oil prices remain under pressure", "category": "oil_supply",
                            "assets": {"XOM": fed["assets"]["XOM"]}}  # even when it names only this one stock
    b.bad_news_exits()
    assert ("sell", "XOM") not in fake.placed
    b.ledger["trades"][0]["strategy"] = "core"
    b.s["events"]["fed"] = {**fed, "key": "x", "category": "company_bad_news", "assets": {"XOM": fed["assets"]["XOM"]}}
    b.bad_news_exits()
    assert ("sell", "XOM") not in fake.placed                     # core / dip / trend never sell on headlines


def test_falling_market_blocks_new_news_buys(monkeypatch, tmpdirs):
    from trading_bot import study as S
    monkeypatch.setenv("PER_TRADE_PCT", "5")
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.9, "why": "big contract"}])
    util.write_json(S.STUDY_FILE, {"date": "x", "regime": {"stocks": False, "coins": True}})
    b = B.Bot(); b.s["studyDate"] = util.now_et().date().isoformat()     # keep this study (don't rebuild it)
    b.cycle()
    assert not [p for p in fake.placed if p[0] in ("bracket", "market")]
    assert any("downtrend" in (d.get("why") or "") for d in b.ledger["decisions"])


def test_news_buys_need_stock_and_spy_over_50_day(monkeypatch, tmpdirs):
    from trading_bot import study as S
    monkeypatch.setenv("PER_TRADE_PCT", "5")
    for st, why in (({"stocks": True, "coins": True, "spy50": True}, {"XOM": False}), ({"stocks": True, "coins": True, "spy50": False}, {})):
        fake = FakeAlpaca()
        B = wire(monkeypatch, fake, [{"symbol": "XOM", "direction": "up", "confidence": 0.9, "why": "big contract"}])
        util.write_json(S.STUDY_FILE, {"date": "x", "regime": st, "above50": why})
        b = B.Bot(); b.s["studyDate"] = util.now_et().date().isoformat()
        b.cycle()
        assert not [p for p in fake.placed if p[0] in ("bracket", "market")]
        assert any("50-day" in (d.get("why") or "") for d in b.ledger["decisions"])


def test_cash_mode_needs_3_days_each_way(monkeypatch):
    from trading_bot import study as S
    monkeypatch.setattr(C, "CASH_MODE_DAYS", 3)
    base = [100.0] * 250
    assert S.cash_mode(base + [90, 90])[0] is False                        # 2 days under: not yet
    assert S.cash_mode(base + [90, 90, 90]) == (True, 3, 0)                # 3 days under: cash
    assert S.cash_mode(base + [90, 90, 90, 120, 120])[0] is True           # 2 days back over: still cash
    assert S.cash_mode(base + [90, 90, 90, 120, 120, 120])[0] is False     # 3 days over: invested again


def test_cash_mode_sells_core_trend_dip_and_blocks_their_buys(monkeypatch, tmpdirs):
    from trading_bot import study as S
    monkeypatch.setattr(C, "CASH_MODE_DAYS", 3)
    import trading_bot.risk as RK
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    monkeypatch.setattr(RK, "stock_entry_window_open", lambda clock, now=None: (True, ""))
    util.write_json(S.STUDY_FILE, {"date": util.now_et().date().isoformat(), "regime": {"stocks": False, "cashMode": True}})
    b = B.Bot(); b.universe = {"stocks": {"SPUS": {}, "HLAL": {}}, "crypto": {}}
    for sym, strat in (("SPUS", "core"), ("MRK", "trend"), ("UMMA", "dip"), ("XOM", None)):
        b.ledger["trades"].insert(0, {"id": sym, "symbol": sym, "asset": "stock", "status": "open", "strategy": strat,
                                      "qty": 10, "cost": 1000, "entryPrice": 100, "stop": 92, "target": 120, "openedAt": T(NOW)})
    sold = []
    monkeypatch.setattr(b, "close", lambda t, why: sold.append(t["symbol"]))
    b.cash_mode_exits({"is_open": True})
    assert sorted(sold) == ["MRK", "SPUS", "UMMA"]                         # news trade XOM keeps its own stop
    monkeypatch.setenv("CORE_PCT", "30"); monkeypatch.setenv("TREND_PCT", "50")
    acct = {"equity": "100000", "last_equity": "100000", "cash": "100000"}
    n = len(fake.placed)
    b.core_buys(acct, {"is_open": True}); b.trend_sleeve(acct, {"is_open": True}); b.dip_buys(acct, {"is_open": True})
    assert len(fake.placed) == n                                           # nothing bought back while in cash mode


def test_cash_mode_is_off_by_default(monkeypatch, tmpdirs):
    from trading_bot import study as S
    fake = FakeAlpaca()
    B = wire(monkeypatch, fake, [])
    util.write_json(S.STUDY_FILE, {"date": "x", "regime": {"stocks": False, "cashMode": True}})
    assert C.CASH_MODE_DAYS == 0 and B.Bot().cash_mode() is False
