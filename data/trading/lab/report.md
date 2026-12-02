**The short answer**
Omar, your trading bot lost money because its rules were built on fast news chasing instead of proven market patterns. Out of 149 tested rules, only 5 passed strict validation. You must completely replace the bot settings with the proven rules listed below to trade safely.

**What everyone agrees on**
Across different expert traders, everyone agrees on the core themes of cutting losses fast, strictly following rules, trading with the market trend, and letting winners run. They disagree on execution details, such as how wide stop losses should be or whether to pick stocks using technical momentum or fundamental earnings growth.

**What the bot was doing wrong**
The bot post-mortem numbers show it made 44 trades and lost $7,144. It used a flawed setup of buying on news within minutes, holding for a maximum of 3 days, and using a tight 3 percent stop loss. Alternative settings like a strict 8 percent stop loss or holding for 10 days would have made positive money instead.

**Rules that passed the tests**
*   **O'Neil 8% Stop**: Return 70.12%, worst drop -17.51% (SPY: -18.74%), robustness 1.0. Passed because it made money in most periods and beat holding SPY for the risk.
*   **5_day_ma_trend_filter**: Return 84.60%, worst drop -24.48% (SPY: -18.74%), robustness 1.0. Passed because it proved consistent over time.
*   **Market Regime Filter**: Return 102.27%, worst drop -29.92% (SPY: -18.74%), robustness 1.0. Passed because it stayed on the right side of the macro trend.
*   **Donchian 4-week Rule**: Return 100.34%, worst drop -29.59% (SPY: -18.74%), robustness 0.75. Passed for capturing steady breakout momentum.
*   **Donchian Trend Following**: Return 55.36%, worst drop -20.52% (SPY: -18.74%), robustness 1.0. Passed because filtering with SPY above the 200-day moving average protected capital.

**The new playbook**
*   **Max Positions**: 10 stocks.
*   **Market Regime**: Only buy stocks when the SPY index is above its 200-day simple moving average.
*   **Stock Entry**: Buy stocks that close above their 200-day simple moving average and make a 20-day or 50-day price breakout near highs, ranked by 126-day momentum. Do not buy stocks trading below a declining 5-day moving average.
*   **Exits and Risk**: Sell immediately if a stock falls 8 percent below your purchase price. Exit when the price drops below its 40-day moving average or hits a 20-day maximum holding limit.

**What is still unproven**
Seventy-nine rules were marked as promising, but they are unproven because small changes to their numbers break them, meaning they are likely just lucky fits to past data rather than reliable edges. News-based day trading and complex multi-indicator setups also remain unproven.
