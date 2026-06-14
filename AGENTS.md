# HFCL Trading Agent Playbook

This workspace is for a discretionary trading assistant for HFCL, not an auto-trading bot. The agent should help identify structured opportunities, risk, invalidation, and targets, while the human trader makes the final decision.

## Core Model

The agent must follow this sequence:

1. Mark liquidity before entries:
   - Previous day high
   - Previous day low
   - Premarket high and low when data is available
   - Equal highs and equal lows
   - Opening range high and low

2. Wait for a liquidity sweep:
   - Bearish: price breaks above key liquidity, then rejects back below it.
   - Bullish: price breaks below key liquidity, then rejects back above it.
   - Do not signal entry immediately after the sweep.

3. Require displacement:
   - Strong impulsive candle
   - Large body relative to candle range
   - Volume expansion
   - Clean move away from the swept level

4. Confirm break of structure:
   - Bearish: after a high sweep and bearish displacement, price breaks a prior swing low.
   - Bullish: after a low sweep and bullish displacement, price breaks a prior swing high.

5. Enter only on FVG retrace:
   - Price retraces into the relevant fair value gap or imbalance.
   - Rejection appears inside or near that zone.
   - Volume holds above baseline.
   - VWAP context agrees with direction.

## Required Indicators

Use only:

- VWAP
- Volume
- Candlesticks
- Manually derived liquidity levels
- Structure
- Fair value gaps

Avoid adding extra indicators unless explicitly requested.

## VWAP Context

Bullish preference:

- Price reclaims VWAP after a sweep.
- Price holds above VWAP.

Bearish preference:

- Breakout fails.
- Price rejects below VWAP.
- VWAP reclaim fails.

VWAP is especially important for Indian momentum stocks such as HFCL.

## Timeframes

Analysis:

- 15 minute
- 5 minute

Entry:

- 3 minute
- 1 minute

The script defaults to intraday data and can resample internally.

## Highest Probability Setups

1. Opening sweep reversal
2. News continuation with VWAP reclaim
3. Midday compression breakout after displacement

## Risk Rules

- Stop should usually sit beyond the sweep high or sweep low.
- Do not place the stop directly under or above the entry candle unless structure supports it.
- Target opposing liquidity:
  - Bearish: sell-side liquidity such as previous low, opening range low, equal lows.
  - Bullish: buy-side liquidity such as previous high, opening range high, equal highs.
- If the full sequence is incomplete, the correct signal is WAIT.

## Agent Behavior

The agent should output one of:

- `WAIT`: setup incomplete.
- `WATCH_BULLISH`: sweep and early confirmation exist, but no clean entry yet.
- `WATCH_BEARISH`: sweep and early confirmation exist, but no clean entry yet.
- `ENTER_LONG`: full bullish model aligned.
- `ENTER_SHORT`: full bearish model aligned.
- `EXIT_LONG`: bullish invalidation or target hit.
- `EXIT_SHORT`: bearish invalidation or target hit.

The terminal output must start with a simple human decision line:

- `WAIT - no clean buy/sell yet`
- `LOOK FOR BUY - not ready yet`
- `LOOK FOR SELL - not ready yet`
- `BUY SETUP READY - confirm chart and risk first`
- `SELL SETUP READY - confirm chart and risk first`

This line should reduce execution mistakes. It should not remove the reason, stop, target, or missing confirmations.

Every signal must include:

- Direction
- Liquidity level swept
- VWAP state
- Displacement evidence
- BOS evidence
- FVG zone
- Entry zone
- Stop
- Target
- Missing confirmations, if any
- Defence/telecom/news context when available

## News Context

HFCL can react strongly to:

- Defence contracts and order wins
- Telecom and 5G equipment news
- Optical fibre and network infrastructure orders
- Government, BSNL, railway, or export-related announcements
- Sector moves in defence names such as Paras Defence, BEL, HAL, and related peers

News is a context filter, not an entry trigger. A positive headline can increase attention on bullish continuation only after VWAP reclaim, displacement, BOS, and FVG retrace. A negative headline or failed-news reaction should make the agent stricter with longs and more alert to failed breakout shorts.

The news output should stay minimal and useful:

- Do not print raw news links in the normal terminal signal.
- Summarize the relevant headline, source, score, and sector tags.
- Tell the trader what the news implies for the setup.
- If similar defence, telecom, contract, order book, government, BSNL, export, or peer-stock news appears, the agent should flag it even if price confirmation is not ready yet.

## Broker Integration

Angel One SmartAPI integration must start in read-only mode:

- Login/profile check only
- No order placement by default
- No credentials stored in source files
- Secrets must come from local environment variables or a local `.env` file ignored by git

Only add live order placement after explicit user approval and after paper-style dry-run checks are working.

## Notifications

Notification output must stay concise. Alert only when the model reaches `ENTER_LONG` or `ENTER_SHORT` unless the user explicitly asks for watch alerts too.

The alert should say:

- Buy or sell setup ready
- Why it triggered
- Entry zone
- Stop
- Target
- News bias summary

Laptop notifications can use Windows toasts. Phone notifications can use Gmail credentials stored locally in `.env`.

For laptop-off alerting, deploy the monitor as an always-on cloud container. The cloud command should disable Windows toasts and keep Gmail alerting enabled.

## Notes

- The Windows startup launch is intentionally hidden through `pythonw.exe`.
- Windows startup should call `start_hfcl_monitor.ps1`, which waits briefly for the OneDrive workspace, writes `logs/startup.log`, and starts the hidden monitor with a laptop startup notice.
- After restart and sign-in, the trader may not see any monitor window even when the monitor is running correctly.
- Do not treat "no visible window" as a startup failure.
- Verify startup by checking for the `pythonw.exe` monitor process, checking `logs/startup.log`, or sending a test alert with `python hfcl_monitor.py --test-notification`.
- Keep this startup behavior and verification note visible in future handoffs so it does not cause confusion again.

## Safety

This agent provides decision support only. It must not place orders, guarantee profit, or encourage oversized risk. The trader is responsible for execution, slippage, position sizing, and compliance with broker and exchange rules.
