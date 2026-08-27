# HFCL Trading Agent

Decision-support monitor for HFCL using a liquidity sweep model, VWAP, volume, FVG retraces, structure shifts, and defence/telecom/order-flow news context.

> A local-first, decision-support monitor that combines price structure, news context and timely alerts—while keeping the final trading decision with the user.

**Built with:** Python · Yahoo Finance · Google News RSS · Gmail alerts · Windows notifications · Docker

> [!WARNING]
> This repository is an educational decision-support tool, not financial advice or automated trading software. Review [DISCLAIMER.md](DISCLAIMER.md) before use.

The first line of output is intentionally simple:

```text
Decision: WAIT - no clean buy/sell yet
Decision: LOOK FOR BUY - not ready yet
Decision: LOOK FOR SELL - not ready yet
Decision: BUY SETUP READY - confirm chart and risk first
Decision: SELL SETUP READY - confirm chart and risk first
```

Read [DISCLAIMER.md](DISCLAIMER.md) before using this with real money.

## Features

- HFCL intraday signal scan using Yahoo Finance data.
- Liquidity levels: previous day high/low, opening range, equal highs/lows.
- Confirmation model: sweep, displacement, BOS, VWAP context, FVG retrace.
- Minimal news scan for HFCL defence, telecom, contracts, orders, and related sector headlines.
- Gmail phone alerts and Windows laptop notifications when a trade-ready setup appears.
- Windows startup launcher with logging.
- Optional Angel One read-only login/profile check.
- Dockerfile for cloud deployment.

## Install

```powershell
git clone https://github.com/nehalsinghpunjabi/hfcl-trading-agent.git
cd hfcl-trading-agent
python -m pip install -r requirements.txt
copy .env.example .env
notepad .env
```

## Run

```powershell
python hfcl_trading_agent.py
```

Optional examples:

```powershell
python hfcl_trading_agent.py --timeframe 1min
python hfcl_trading_agent.py --symbol PARAS.NS --timeframe 3min
python hfcl_trading_agent.py --no-news
```

## Signal Meaning

- `WAIT`: no clean setup.
- `WATCH_BULLISH`: sweep found, long setup still missing confirmation.
- `WATCH_BEARISH`: sweep found, short setup still missing confirmation.
- `ENTER_LONG`: full bullish confluence detected.
- `ENTER_SHORT`: full bearish confluence detected.

The script also prints a simplified decision line at the top:

- `WAIT - no clean buy/sell yet`
- `LOOK FOR BUY - not ready yet`
- `LOOK FOR SELL - not ready yet`
- `BUY SETUP READY - confirm chart and risk first`
- `SELL SETUP READY - confirm chart and risk first`

This tool does not place orders. Always confirm the chart, risk, spread, liquidity, and market condition manually.

## News Layer

The agent scans Google News RSS for HFCL, defence, telecom, order, and contract headlines. News does not create entries by itself. It changes the context:

- Positive defence/telecom/order headlines make bullish VWAP reclaim setups more interesting.
- Negative/risk headlines reduce long confidence and make failed reclaim shorts more important.
- Price confirmation still leads.

The normal output stays minimal: it prints headline context and source, not raw links.

## Notifications

`hfcl_monitor.py` keeps checking the HFCL agent during Indian market hours and alerts only when the model reaches a trade-ready buy or sell setup.

Laptop alerts use Windows toast notifications:

```powershell
python hfcl_monitor.py --test-notification --no-phone
python hfcl_monitor.py
```

Phone alerts use Gmail when Gmail notifications are enabled on your phone and these values are filled in `.env`:

```text
GMAIL_SENDER=
GMAIL_APP_PASSWORD=
GMAIL_ALERT_TO=
```

Use a Gmail app password locally instead of your normal Gmail password, then test:

```powershell
python hfcl_monitor.py --test-notification
```

The monitor defaults to one check per minute and suppresses repeated setup alerts for ten minutes:

```powershell
python hfcl_monitor.py --poll-seconds 30 --cooldown-minutes 5
```

To keep alerts working while your laptop is off, deploy the monitor container with the files in `DEPLOY.md`.

## Windows Startup

Install the startup shortcut:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_windows_startup.ps1
```

`start_hfcl_monitor.ps1` is the Windows startup launcher. It waits briefly after sign-in, starts the hidden monitor, shows a Windows startup notice, and records launcher status in `logs/startup.log`.

Remove startup later:

```powershell
powershell -ExecutionPolicy Bypass -File .\remove_windows_startup.ps1
```

## Angel One Read-Only Setup

Angel One support is scaffolded as read-only login/profile checking.

```powershell
python -m pip install -r requirements-angelone.txt
copy .env.example .env
notepad .env
python angelone_connector.py
```

Fill `.env` locally with your SmartAPI key, client code, PIN, and TOTP secret. Do not share those credentials in chat.

## Repository Files

- `hfcl_trading_agent.py`: one-time signal scanner.
- `hfcl_monitor.py`: continuous monitor and alert sender.
- `angelone_connector.py`: optional Angel One read-only profile login.
- `AGENTS.md`: trading model and behavior notes for future agents.
- `DEPLOY.md`: cloud container deployment notes.
- `GITHUB_UPLOAD.md`: commands for uploading this repo to GitHub.
- `.env.example`: safe template for local secrets.

## GitHub Upload

Follow [GITHUB_UPLOAD.md](GITHUB_UPLOAD.md). Never commit `.env`.
