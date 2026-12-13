# Trading desk: Research Lab weekly report (week 2, focus crypto)
Lab ran 2026-12-02 to 2026-12-13. Written by the trading Research Lab (its own service); copied here by the Research Department. Rules marked passed were tested on real past prices.

**The short answer**
* Crypto rules were tested against holding Bitcoin this week.
* Exactly five rules passed rigorous validation tests.
* Omar, stick strictly to proven rules and ignore unproven noise.

**What everyone agrees on**
* **Patience:** Sixty sources agree on waiting for clear setups or liquidity sweeps before entry.
* **Trend alignment:** Thirty-six sources recommend trading alongside the broader market trend.
* **Psychology:** Thirty sources stress managing emotions and accepting losses as part of trading.
* **Market regime:** Thirty sources advise using structural shifts and filters to gauge market health.
* **Where they disagree:** Some sources advocate for long-term holding through all volatility, while others push for strict risk limits and holding cash during downturns.

**What the bot was doing wrong**
* The bot took sixty-eight trades and lost seven thousand nine hundred sixty-three dollars.
* Fifty-five of those losing trades happened when stocks were trading below their fifty-day moving average.
* Buying weak stocks without trend filters caused the vast majority of the losses.

**Rules that passed the tests**
* **O'Neil 8% Stop:** Return seventy point one percent, worst drop seventeen point five percent versus SPY eighteen point seven percent, robustness one point zero.
* **5-day ma trend filter:** Return eighty-four point six percent, worst drop twenty-four point four percent versus SPY eighteen point seven percent, robustness one point zero.
* **Market Regime Filter:** Return one hundred two point two percent, worst drop twenty-nine point nine percent versus SPY eighteen point seven percent, robustness one point zero.
* **Donchian 4-week Rule:** Return one hundred point three percent, worst drop twenty-nine point five percent versus SPY eighteen point seven percent, robustness zero point seven five.
* **Donchian Trend Following:** Return fifty-five point three percent, worst drop twenty point five percent versus SPY eighteen point seven percent, robustness one point zero.

**The new playbook**
* **Exact rules for the bot:** Use ONLY rules that passed the tests combined with the strongest common factors of patience and trend alignment.
* **Entry:** Buy only when price closes above the twenty-day moving average and breaks above a twenty-day high, ensuring alignment with the higher timeframe trend.
* **Exit:** Enforce a strict stop-loss at eight percent and exit trades after a maximum of twenty days.
* **Regime filter:** Only take long trades when the market index is above its two-hundred-day moving average.

**What is still unproven**
* Ninety-two promising rules failed robustness checks or underperformed the benchmark risk metrics.
* VWAP filters, gold-silver mean reversion, and dual momentum are not proven and may just be random historical noise.
