from __future__ import annotations

import argparse
import os
import smtplib
import time
from datetime import datetime, time as clock_time
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

from hfcl_trading_agent import Signal, analyze


IST = ZoneInfo("Asia/Kolkata")
ALERT_ACTIONS = {"ENTER_LONG", "ENTER_SHORT"}


def load_dotenv(path: str = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


def market_is_open(now: datetime | None = None) -> bool:
    current = now.astimezone(IST) if now else datetime.now(IST)
    if current.weekday() >= 5:
        return False
    return clock_time(9, 15) <= current.time() <= clock_time(15, 30)


def alert_title(signal: Signal) -> str:
    return "HFCL BUY setup ready" if signal.action == "ENTER_LONG" else "HFCL SELL setup ready"


def alert_message(signal: Signal) -> str:
    lines = [signal.reason]
    if signal.entry_zone:
        lines.append(f"Entry: {signal.entry_zone[0]:.2f}-{signal.entry_zone[1]:.2f}")
    if signal.stop is not None:
        lines.append(f"Stop: {signal.stop:.2f}")
    if signal.target is not None:
        lines.append(f"Target: {signal.target:.2f}")
    news_line = next((detail for detail in signal.details if detail.startswith("News bias:")), None)
    if news_line:
        lines.append(news_line)
    return "\n".join(lines)


def send_windows_notification(title: str, message: str) -> bool:
    try:
        from winotify import Notification, audio
    except ImportError:
        print("Windows notification skipped: install winotify from requirements.txt.")
        return False

    toast = Notification(app_id="HFCL Trading Agent", title=title, msg=message)
    toast.set_audio(audio.Default, loop=False)
    toast.show()
    return True


def send_gmail_notification(title: str, message: str) -> bool:
    sender = os.getenv("GMAIL_SENDER")
    app_password = os.getenv("GMAIL_APP_PASSWORD")
    alert_to = os.getenv("GMAIL_ALERT_TO")
    if not sender or not app_password or not alert_to:
        print("Gmail skipped: GMAIL_SENDER, GMAIL_APP_PASSWORD, or GMAIL_ALERT_TO missing in .env.")
        return False

    email = EmailMessage()
    email["Subject"] = title
    email["From"] = sender
    email["To"] = alert_to
    email.set_content(f"{title}\n\n{message}")

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(sender, app_password)
        smtp.send_message(email)
    return True


def notify(signal: Signal, laptop: bool = True, phone: bool = True) -> None:
    title = alert_title(signal)
    message = alert_message(signal)
    sent: list[str] = []
    if laptop and send_windows_notification(title, message):
        sent.append("Windows")
    if phone and send_gmail_notification(title, message):
        sent.append("Gmail")
    print(f"Alert: {title}")
    print(message)
    print(f"Delivered to: {', '.join(sent) if sent else 'console only'}")


def monitor(poll_seconds: int, cooldown_minutes: int, laptop: bool, phone: bool, startup_notice: bool = False) -> None:
    load_dotenv()
    last_alert_key = ""
    last_alert_at = 0.0
    if startup_notice and laptop:
        send_windows_notification(
            "HFCL monitor started",
            "Watching for BUY/SELL setup-ready signals during market hours.",
        )
    print("HFCL monitor running. Alerts fire only for BUY/SELL setup-ready signals.")
    while True:
        if not market_is_open():
            now = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")
            print(f"{now} IST - market closed; waiting.")
            time.sleep(max(poll_seconds, 60))
            continue

        try:
            signal = analyze(include_news=True)
            now = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")
            print(f"{now} IST - {signal.action}: {signal.reason}")
            if signal.action in ALERT_ACTIONS:
                entry = signal.entry_zone or (None, None)
                key = f"{signal.action}:{entry[0]}:{entry[1]}:{signal.stop}:{signal.target}"
                cooldown_elapsed = (time.time() - last_alert_at) >= cooldown_minutes * 60
                if key != last_alert_key or cooldown_elapsed:
                    notify(signal, laptop=laptop, phone=phone)
                    last_alert_key = key
                    last_alert_at = time.time()
        except Exception as exc:
            print(f"Monitor check failed: {exc}")
        time.sleep(poll_seconds)


def test_notification(laptop: bool, phone: bool) -> None:
    load_dotenv()
    sample = Signal(
        action="ENTER_LONG",
        direction="long",
        confidence="test",
        reason="Test alert from HFCL monitor.",
        entry_zone=(100.0, 101.0),
        stop=98.5,
        target=104.0,
        details=["News bias: neutral - Test only."],
        news=[],
    )
    notify(sample, laptop=laptop, phone=phone)


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor HFCL and notify when a trade setup is ready.")
    parser.add_argument("--poll-seconds", type=int, default=60, help="Seconds between checks, default 60")
    parser.add_argument("--cooldown-minutes", type=int, default=10, help="Repeat-alert cooldown, default 10")
    parser.add_argument("--no-laptop", action="store_true", help="Disable Windows toast notifications")
    parser.add_argument("--no-phone", action="store_true", help="Disable Gmail phone notifications")
    parser.add_argument("--startup-notice", action="store_true", help="Show a Windows toast when monitor starts")
    parser.add_argument("--test-notification", action="store_true", help="Send a test notification and exit")
    args = parser.parse_args()

    laptop = not args.no_laptop
    phone = not args.no_phone
    if args.test_notification:
        test_notification(laptop=laptop, phone=phone)
        return
    monitor(args.poll_seconds, args.cooldown_minutes, laptop=laptop, phone=phone, startup_notice=args.startup_notice)


if __name__ == "__main__":
    main()
