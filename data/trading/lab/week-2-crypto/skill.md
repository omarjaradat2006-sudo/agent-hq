```yaml
name: trading-playbook
description: Daily execution script for halal, long-only, cash-only paper trading account following validated rules.
```
# Trading Playbook Execution

## Daily Routine
1. Check if the market index is above its two-hundred-day moving average. If not, stay in cash.
2. Scan the allowed universe for assets closing above their twenty-day moving average.
3. Filter for assets breaking above their twenty-day high.
4. Execute paper trades only on the long side with cash-only funds (no leverage, no shorting, no non-halal assets).
5. Apply a strict eight-percent stop-loss and a twenty-day maximum hold time on all open positions.
