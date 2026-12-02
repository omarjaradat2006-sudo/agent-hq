```yaml
name: trading-playbook
description: Daily operational guide for running a halal, long-only, cash-only paper trading account using proven trading rules.
```

**Daily Routine for Omar's Account**

*   **Step 1: Check Market Regime**
    *   Check if the SPY index is above its 200-day simple moving average.
    *   If SPY is below the 200-day average, raise cash, hold zero positions, and do not buy anything.
*   **Step 2: Run Stock Scans**
    *   If the market regime filter passes, scan for stocks that are closing above their 200-day simple moving average.
    *   Filter out any stock trading below a declining 5-day moving average.
    *   Select stocks breaking out to 20-day or 50-day highs, ranked by 126-day momentum.
*   **Step 3: Execute Trades**
    *   Maintain a maximum of 10 open positions in the cash-only account.
    *   Ensure all selected stocks comply with halal screening criteria (no prohibited business activities or excessive debt).
    *   Enter long positions at market close or next open according to the breakout rules.
*   **Step 4: Manage Open Positions**
    *   Set a hard stop-loss order at exactly 8 percent below the purchase price for every stock.
    *   Monitor daily closes and exit positions that fall below their 40-day moving average.
    *   Keep uninvested capital safely in cash reserves.
