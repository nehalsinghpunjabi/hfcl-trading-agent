from __future__ import annotations

import os
from pathlib import Path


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


def login_read_only():
    try:
        import pyotp
        from SmartApi import SmartConnect
    except ImportError as exc:
        raise RuntimeError(
            "Angel One dependencies are not installed. Run: "
            "python -m pip install -r requirements-angelone.txt"
        ) from exc

    load_dotenv()
    api_key = os.getenv("ANGELONE_API_KEY")
    client_code = os.getenv("ANGELONE_CLIENT_CODE")
    pin = os.getenv("ANGELONE_PIN")
    totp_secret = os.getenv("ANGELONE_TOTP_SECRET")
    missing = [
        name
        for name, value in {
            "ANGELONE_API_KEY": api_key,
            "ANGELONE_CLIENT_CODE": client_code,
            "ANGELONE_PIN": pin,
            "ANGELONE_TOTP_SECRET": totp_secret,
        }.items()
        if not value
    ]
    if missing:
        raise RuntimeError(f"Missing Angel One env values: {', '.join(missing)}")

    smart_api = SmartConnect(api_key)
    totp = pyotp.TOTP(totp_secret).now()
    session = smart_api.generateSession(client_code, pin, totp)
    if not session.get("status"):
        raise RuntimeError(f"Angel One login failed: {session}")

    refresh_token = session["data"]["refreshToken"]
    profile = smart_api.getProfile(refresh_token)
    return smart_api, profile


def main() -> None:
    _, profile = login_read_only()
    exchanges = profile.get("data", {}).get("exchanges", [])
    name = profile.get("data", {}).get("name", "Angel One user")
    print(f"Logged in read-only as: {name}")
    print(f"Enabled exchanges: {', '.join(exchanges)}")
    print("Order placement is intentionally not implemented in this connector.")


if __name__ == "__main__":
    main()
