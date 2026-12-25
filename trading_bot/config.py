"""Omar's rules, in code. PAPER TRADING ONLY.

The numbers in RISK and HALAL are hard limits: the AI layers (Gemini triage, TradingAgents)
can only say "no" or pick from what these rules allow; nothing they return can raise a
limit, pick a blocked asset or switch to a live account.
"""
from types import MappingProxyType as _frozen

# ---------------------------------------------------------------- broker (paper only)
ALPACA_TRADING_URL = "https://paper-api.alpaca.markets"   # never the live URL
ALPACA_DATA_URL = "https://data.alpaca.markets"

# ---------------------------------------------------------------- risk limits (hard)
RISK = _frozen({
    "max_pct_per_trade": 0.05,        # 5% of account equity per trade
    "max_open_positions": 5,
    # Research Lab (Dec 2 2026): the bot's own 44 trades replayed lost -$7.1k with a -3% stop but made +$19k with -8%;
    # O'Neil's -8% / +20% rule passed every test on 3 years of prices. -3% sold normal daily wobble.
    "stop_loss_pct": 0.08,            # -8%, placed on Alpaca's side when the trade opens
    "take_profit_pct": 0.20,          # +20%
    "stock_max_hold_trading_days": 20,
    "stock_no_new_trades_before_close_min": 30,
    "stock_first_entry_after_open_min": 10,   # let opening auction noise settle
    "crypto_max_hold_hours": 240,     # 10 days (holding 10 days beat every short exit in the replay)
    "daily_loss_halt_pct": 0.03,      # down 3% on the day -> no new trades today
    "total_loss_kill_pct": 0.10,      # down 10% from the start -> sell all, lock, alert
})

def stop_label():
    return f"stop-loss -{RISK['stop_loss_pct'] * 100:g}%"


def target_label():
    return f"target +{RISK['take_profit_pct'] * 100:g}%"


def stock_limit_label():
    return f"{RISK['stock_max_hold_trading_days']} trading-day limit"


def crypto_limit_label():
    return f"{RISK['crypto_max_hold_hours'] // 24}-day limit"


# ---------------------------------------------------------------- confirmation
CONFIRM = _frozen({
    "min_publishers": 2,              # 2 different publishers...
    "min_news_publishers": 1,         # ...at least one a real news outlet (X/Reddit alone = rumour)
    "min_confidence": 0.60,           # Gemini triage confidence
    "min_rvol": 1.5,                  # volume at least 1.5x normal
    "min_move_pct": 0.003,            # moved at least +0.3% the expected way
    "max_move_pct": 0.03,             # but not more than +3% (half the profit target): too late
    "event_fresh_hours": 6,           # news older than this is stale
    "sell_min_confidence": 0.60,      # bad news on a holding: 1 credible source is enough to exit
})

# Entry-rule modes (switch with `tb rules strict|loose|any`, saved as TRADING_RULES in ~/.trading-bot.env).
# Only the ENTRY filters change. Stop-loss, 5%/trade, 5 positions, -3% day halt, -10% kill switch never change.
RULE_MODES = {
    "strict": {},                                                   # 2 publishers, volume 1.5x (the original)
    "loose": {"min_rvol": 1.2, "single_source": "reputable"},       # 1 reputable outlet is enough when price+volume confirm
    "any": {"min_rvol": 1.2, "single_source": "any_news"},          # 1 news outlet of any kind (not X/Reddit alone)
    # aggressive: 1 news outlet, NO volume rule (the free IEX feed sees ~2-3% of volume and the bot often reads
    # the news after the volume burst), price must still be moving the right way (+0.3% to +3%), and news that
    # breaks while the market is closed stays tradable until 12:00 PM New York the next trading day
    "aggressive": {"min_rvol": 0.0, "single_source": "any_news", "carry_overnight": True},
    # ultra: buy on the news itself. No volume rule, no "price must be rising" rule (only "not already up 3%+"),
    # no TradingAgents gate. Stop-loss -3%, target +6%, 5%/trade, 5 positions, -3% day halt, -10% kill switch stay.
    "ultra": {"min_rvol": 0.0, "single_source": "any_news", "carry_overnight": True, "min_move_pct": -0.03,
              "skip_deep": True},
}
REPUTABLE = {
    "benzinga", "reuters", "bloomberg", "associated press", "ap", "cnbc", "the wall street journal", "wsj",
    "financial times", "marketwatch", "barron's", "dow jones", "yahoo finance", "investor's business daily",
    "sec filing", "the new york times", "cnn business", "fox business", "axios", "nikkei", "coindesk", "the block",
}


MUST_TAKE_CONFIDENCE = 0.9    # "can't-miss" signals may also use the profits that were set aside


def invest_base(equity, start_equity, confidence=None):
    """Profit set-aside: the bot invests from the STARTING amount; anything above it is set aside as Omar's profit
    (e.g. start $100, now $120 -> it keeps investing from $100, $20 set aside). Only a can't-miss signal
    (confidence >= 0.9) may also use the set-aside profit. Below the start, it simply uses what's there."""
    if not start_equity or equity <= start_equity:
        return equity
    return equity if (confidence or 0) >= MUST_TAKE_CONFIDENCE else start_equity


def trade_weight(confidence, n_sources=1, publishers=()):
    """AUTO sizing: share of the max-invested budget one trade gets, from how strong the signal is.
    confidence 0.55 -> 10%, 0.65 -> 30%, 0.75 -> 50%, 0.9+ -> 80-100% (more sources = a bit more). Min 2%."""
    c = float(confidence or 0.6)
    w = (c - 0.5) * 2 * (1 + 0.2 * min(max(int(n_sources or 1), 1) - 1, 3))
    co = coach()
    w *= float((co.get("knobs") or {}).get("aggression", 1.0))          # Coach: bigger when winning
    tr = [float((co.get("trust") or {}).get(p, 1.0)) for p in publishers or ()]
    if tr:
        w *= max(tr)                                                     # Coach: sources that paid off
    return max(0.02, min(1.0, w))


def sizing():
    """(per-trade fraction or None for AUTO, max invested fraction). Set with `tb size <max %> [per-trade %|auto]`.
    The ONLY hard limit is how much of the account is invested. No limit on the number of trades; in AUTO the bot
    sizes each trade from its confidence (a tiny slice up to the whole remaining budget), cash only."""
    import os
    if (os.environ.get("PER_TRADE_PCT") or "auto").strip().lower() in ("", "auto"):
        try:
            cap = float(os.environ.get("INVEST_PCT") or 25)
        except ValueError:
            cap = 25.0
        return None, max(0.5, min(100.0, cap)) / 100
    def f(name, default):
        try:
            v = float(os.environ.get(name) or default)
        except ValueError:
            v = default
        return max(0.5, min(100.0, v)) / 100
    return f("PER_TRADE_PCT", 5), f("INVEST_PCT", 25)


def rules_mode():
    import os
    m = (os.environ.get("TRADING_RULES") or "strict").strip().lower()
    return m if m in RULE_MODES else "strict"


# Core holding: part of the invested budget always sits in the halal market ETFs so a green market day makes money
# (news trades alone sit mostly in cash). `tb core <percent of the budget>` (CORE_PCT, default 50; 0 = off).
CORE_ETFS = ("SPUS", "HLAL")
MAX_TRADE_SHARE = 1 / 3    # AUTO sizing: one news trade gets at most a third of the invested budget


def core_share():
    import os
    try:
        v = float(os.environ.get("CORE_PCT") or 30)
    except ValueError:
        v = 30.0
    return max(0.0, min(90.0, v)) / 100


# Trailing stop (let winners run): instead of selling at a fixed +6%, the stop-loss follows the price up and only
# sells once the stock falls TRAIL_PCT from its high. Starts as the same -3% stop. `tb trail <pct>` (0 = off,
# back to the fixed -3% / +6% bracket). Stocks: Alpaca's own trailing-stop order (lives on Alpaca's servers).
# Coins: the bot raises the stop itself. A news trade that is up 2%+ is not sold by the time limit.
# Since Dec 2 2026 the default is OFF (fixed -8% / +20% bracket): the Research Lab found tight stops lost money.
# Market Study trend sleeve (study.py). Off until `tb trend <pct>`. Budget order: core first, then trend, then news.
# Since Dec 2 2026 the sleeve runs William O'Neil's rule, the safest of the 5 rules that passed the Research Lab:
# price over its 200-day average and within 10% of its 1-year high, only while SPY is over its 200-day average,
# top 10 by 6-month momentum, -8% stop / +20% target. (+70% vs SPY +48.5% over ~3 years, worst drop -17.5% vs -18.7%.)
# Coins: 0 until the crypto study week tests a crypto rule that passes.
TREND = {"stocks": 10, "coins": 0, "trail_pct": 0, "stop_pct": 8, "target_pct": 20, "near_high_pct": 10}

# Cash mode (Faber / Paul Tudor Jones 200-day rule, "cash is a position" in the Research Lab): when SPY closes under
# its 200-day average CASH_MODE_DAYS days in a row, sell the core, trend and dip holdings and hold cash; buy again
# after SPY closes back over it CASH_MODE_DAYS days in a row (3 days so one noisy day doesn't flip it).
# Dec 25 2026: OFF (0). Lab test on ~3 years: holding SPUS+HLAL +47% (worst -22%); with 3-day cash mode +26% (worst
# -17%, and worse in the last 60 days); O'Neil picks +70% without it vs +38% with it. It sold the Dec 11 low and missed
# the rebound. Set to a number of days only if a later Lab test shows it beats staying invested.
CASH_MODE_DAYS = 0

# Only news about the company itself sells a stock. Fed / oil / "market" headlines sold good holdings all week.
NEWS_SELL_CATEGORIES = ("company_bad_news", "earnings_miss")


def trend_share():
    """Share of the invested budget for the trend sleeve (TREND_PCT, default 50; 0 = off). Core + trend never exceed 95%."""
    import os
    try:
        v = float(os.environ.get("TREND_PCT") or 50)
    except ValueError:
        v = 50.0
    return max(0.0, min(95.0 - core_share() * 100, v)) / 100


def trail_pct():
    import os
    try:
        v = float(os.environ.get("TRAIL_PCT") or 0)
    except ValueError:
        v = 0.0
    return max(0.0, min(15.0, v))


# Buy-the-dip: when the whole market (SPY) is down 1.5%+ today, buy the halal Shariah ETFs with part of the
# budget and hold them for days, with a wider stop than news trades. Once per day.
DIP = _frozen({"spy_drop_pct": 0.015, "budget_share": 0.5, "stop_pct": 0.07, "target_pct": 0.04, "max_hold_days": 10})


def coach():
    """The Coach's learned settings (data/trading/coach.json), or {} before its first review."""
    import json
    from . import util
    try:
        return json.loads((util.DATA / "coach.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def confirm_rules(mode=None):
    r = dict(CONFIRM)
    k = coach().get("knobs") or {}
    for name in ("min_confidence", "max_move_pct"):        # learned by the Coach, inside fixed safe ranges
        if name in k:
            r[name] = k[name]
    r.update(RULE_MODES[mode or rules_mode()])
    r["mode"] = mode or rules_mode()
    return r


def sources_ok(pubs, news_pubs, rules):
    """(ok, label). 2+ publishers incl. 1 news outlet always passes; loose/any also accept a single outlet."""
    if len(pubs) >= rules["min_publishers"] and len(news_pubs) >= rules["min_news_publishers"]:
        return True, f"{len(pubs)} sources"
    one = rules.get("single_source")
    if one == "any_news" and news_pubs:
        return True, "1 news source"
    if one == "reputable" and any(p.lower() in REPUTABLE for p in news_pubs):
        return True, "1 reputable source"
    return False, None


DEEP = _frozen({
    "max_per_day": 5,                 # TradingAgents runs per day (Gemini free tier)
    "approve_ratings": ("Buy", "Overweight"),
    "timeout_min": 20,
})

# ---------------------------------------------------------------- halal rules (hard)
HALAL = _frozen({
    "no_margin": True, "no_short": True, "no_options": True, "no_futures": True, "no_leverage": True,
    "max_debt_to_market_cap": 0.33,   # AAOIFI-style ratio
    "allow_conventional_defense": True,  # defense tech without weapons of mass harm (PLTR, AVAV, KTOS)
})

# SEC industry (SIC) codes that fail the business screen.
SIC_EXCLUDED = [
    (6000, 6799, "banks, lenders, insurance, finance"),
    (2080, 2085, "alcohol"), (5180, 5182, "alcohol wholesale"), (5921, 5921, "liquor stores"),
    (2100, 2199, "tobacco"),
    (7990, 7999, "gambling / casinos"), (7011, 7011, "hotels and casinos"),
    (2011, 2013, "meat packing (pork)"),
    (3480, 3489, "ordnance / weapons"), (3760, 3769, "guided missiles"), (3795, 3795, "tanks"),
]

# Named companies that fail even if their industry code looks fine.
BLOCKLIST = {
    # weapons of mass harm: nuclear weapons, ICBMs, missiles
    "LMT": "nuclear weapons / missiles", "NOC": "nuclear ICBMs", "GD": "nuclear submarines",
    "RTX": "missiles", "BA": "ICBMs / military", "HII": "nuclear submarines", "LHX": "missiles",
    "BWXT": "naval nuclear", "HON": "manages a nuclear weapons plant", "LDOS": "nuclear weapons work",
    # alcohol / pork / gambling / adult
    "BUD": "alcohol", "STZ": "alcohol", "TAP": "alcohol", "DEO": "alcohol", "SAM": "alcohol", "BF.B": "alcohol",
    "TSN": "pork", "HRL": "pork", "LVS": "casinos", "WYNN": "casinos", "MGM": "casinos", "CZR": "casinos",
    "DKNG": "gambling", "PENN": "gambling", "RCI": "adult",
    # interest-based
    "COIN": "large interest income (USDC reserves)", "SOFI": "lender", "PYPL": "lending/credit",
    "UNH": "conventional insurance",
}
CONVENTIONAL_DEFENSE = {"PLTR", "AVAV", "KTOS"}

# ---------------------------------------------------------------- what it can trade
# Candidate universe by theme. The weekly halal screen removes anything that fails.
THEMES = {
    "oil_gas": ["XOM", "CVX", "COP", "OXY", "EOG", "DVN", "FANG", "SLB", "HAL", "BKR", "VLO", "PSX", "MPC", "APA", "CTRA"],
    "gold_miners": ["NEM", "AEM", "B", "KGC", "AU", "FNV", "WPM", "RGLD"],
    "defense_tech": sorted(CONVENTIONAL_DEFENSE),
    "tech_growth": ["AAPL", "MSFT", "NVDA", "AMD", "AVGO", "GOOGL", "META", "AMZN", "TSLA", "CRM", "ADBE",
                     "QCOM", "MU", "INTC", "AMAT", "LRCX", "KLAC", "NOW", "PANW", "CRWD", "SNOW", "SHOP", "ANET", "SMCI", "ANT"],
    "healthcare": ["LLY", "JNJ", "ABBV", "MRK", "PFE", "TMO", "ISRG", "VRTX", "REGN", "ABT", "MDT"],
    "industrials": ["CAT", "DE", "GE", "ETN", "UNP", "FDX", "UPS"],
    "consumer": ["COST", "NKE", "HD", "LOW", "PG", "KO", "PEP", "SBUX", "TJX"],
    "crypto_miners": ["MARA", "RIOT", "CLSK"],
    "materials": ["FCX", "LIN", "NUE", "SCCO"],
    # Shariah ETFs (already screened by their index; no debt check needed)
    "shariah_etfs": ["SPUS", "HLAL", "UMMA", "SPTE", "SPWO"],
}
SHARIAH_ETFS = set(THEMES["shariah_etfs"])

# Major, established coins only. Lending/interest tokens are excluded on purpose.
CRYPTO_ALLOWED = ["BTC/USD", "ETH/USD", "SOL/USD", "LTC/USD", "LINK/USD", "AVAX/USD", "XRP/USD", "BCH/USD", "DOT/USD"]
CRYPTO_BLOCKED = {"AAVE/USD": "interest-based lending", "COMP/USD": "interest-based lending", "MKR/USD": "interest-based lending"}

# Meme coins and brand-new celebrity coins: WATCH MODE ONLY, never traded, not even on paper.
MEME_COINS = {"DOGE", "SHIB", "PEPE", "TRUMP", "MELANIA", "BONK", "WIF", "FLOKI", "BRETT", "POPCAT", "MOG", "TURBO", "PENGU"}

BENCHMARK = "SPY"   # comparison only, never traded

# ---------------------------------------------------------------- playbook (given to Gemini)
PLAYBOOK = """
- War / conflict escalation, attacks on oil supply, OPEC cuts -> oil & gas company stocks UP, defense tech UP, gold miners UP; broad tech often DOWN.
- Peace deal / ceasefire / de-escalation -> the reverse: those war plays DOWN (take profits).
- Fed / central-bank rate CUT or dovish surprise -> tech/growth UP, crypto UP, gold miners UP. Rate HIKE or hawkish surprise -> the reverse.
- Hot inflation (CPI/PCE above expectations) -> treat like hawkish. Cool inflation -> treat like dovish.
- Company earnings beat with raised guidance, or a major contract / partnership -> that stock UP (and named close suppliers UP).
- Earnings miss, guidance cut, scandal, lawsuit, fraud, recall, CEO exit, downgrade -> that stock DOWN.
- Tariffs / trade-war escalation -> affected importers and chip stocks DOWN; tariff relief -> UP.
- Major crypto news: spot ETF approvals / big inflows, large adoption (a country, a mega-corp treasury), clear friendly regulation -> BTC/ETH/SOL UP. Hacks, bans, hostile regulation, exchange collapse -> DOWN.
- Big oil supply increase / demand collapse -> oil & gas DOWN.
- Opinion pieces, recaps of old moves, price-target tweaks, rumours with no source, and general market commentary are NOT market-moving news.
- When unsure -> no trade. No trade is a valid decision.
"""

# ---------------------------------------------------------------- news sources
GOOGLE_NEWS_QUERIES = [
    "site:reuters.com when:1h", "site:apnews.com when:1h",
    "oil OR OPEC OR crude when:1h", "Federal Reserve OR rate cut OR rate hike when:1h",
    "war OR missile OR ceasefire OR attack when:1h", "earnings beat OR guidance when:1h",
    "bitcoin OR ethereum OR crypto ETF when:1h", "tariff OR sanctions when:1h",
]
CNBC_FEEDS = {
    "CNBC Top News": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114",
    "CNBC World": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362",
    "CNBC Finance": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664",
    "CNBC Earnings": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839135",
}
# X accounts read through Agent Reach (Omar's SECONDARY X account).
X_ACCOUNTS = ["realDonaldTrump", "WhiteHouse", "federalreserve", "SECGov", "elonmusk", "Reuters", "AP", "CNBC",
              "DeItaone", "FirstSquawk", "OPECSecretariat", "business"]
SUBREDDITS = ["wallstreetbets", "stocks", "CryptoCurrency", "worldnews"]
SOCIAL_PUBLISHERS = {"X", "Reddit"}

# ---------------------------------------------------------------- loop timing (laptop / server)
LOOP = _frozen({
    "market_minutes": 5,       # one cycle every 5 min while the US market is open
    "offhours_minutes": 15,    # crypto + watch mode the rest of the time
    "social_minutes": 15,      # X/Reddit through Agent Reach (secondary accounts)
    # Results are saved to GitHub only a few times a day (Toronto/New York time):
    "publish_times_et": ["09:50", "12:00", "14:00", "16:10", "20:00"],
})
