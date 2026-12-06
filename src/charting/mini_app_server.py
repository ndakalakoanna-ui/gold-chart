import csv
import json
import hmac
import os
import secrets
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROOT = PROJECT_ROOT / "mini_app"
DATA = PROJECT_ROOT / "data" / "processed"

FILES = {
    "base_100": ("base_100.csv", "DTWEXBGS_base_100", "DFII10_base_100"),
    "dual_axis": ("dual_axis.csv", "DTWEXBGS_index_points", "DFII10_percent"),
    "z_score_full": ("z_score_full_history.csv", "DTWEXBGS_z_score", "DFII10_z_score"),
    "z_score_rolling": ("z_score_rolling_252.csv", "DTWEXBGS_rolling_z", "DFII10_rolling_z"),
}

RANGES = {
    "1M": 30,
    "3M": 90,
    "6M": 183,
    "1Y": 365,
    "5Y": 1826,
    "MAX": None,
}

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip()
APP_URL = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")

def read_data(method, range_name):
    if method not in FILES:
        raise ValueError("Unknown chart method")
    if range_name not in RANGES:
        raise ValueError("Unknown date range")

    filename, dollar_key, tips_key = FILES[method]
    with (DATA / filename).open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    valid = []
    for row in rows:
        if not row[dollar_key] or not row[tips_key]:
            continue
        valid.append({
            "date": row["date"],
            "dollar": float(row[dollar_key]),
            "tips": float(row[tips_key]),
        })

    if not valid:
        raise ValueError("No valid observations available")

    latest_date = date.fromisoformat(valid[-1]["date"])
    days = RANGES[range_name]

    if days is not None:
        cutoff = latest_date - timedelta(days=days)
        valid = [
            row for row in valid
            if date.fromisoformat(row["date"]) >= cutoff
        ]

    if not valid:
        raise ValueError("No observations in selected date range")

    return {
        "method": method,
        "start": valid[0]["date"],
        "end": valid[-1]["date"],
        "count": len(valid),
        "dollar": [
            {"time": r["date"], "value": r["dollar"]}
            for r in valid
        ],
        "tips": [
            {"time": r["date"], "value": r["tips"]}
            for r in valid
        ],
        "latest": {
            "dollar": valid[-1]["dollar"],
            "tips": valid[-1]["tips"],
        },
    }

def telegram_api(method, params):
    if not TOKEN:
        raise RuntimeError("Telegram bot token is not configured")

    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    payload = json.dumps(params).encode("utf-8")
    request = Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=20) as response:
        result = json.loads(response.read().decode("utf-8"))

    if not result.get("ok"):
        raise RuntimeError(result.get("description", "Telegram API error"))

    return result.get("result")

def send_message(chat_id, message, with_button=False):
    params = {"chat_id": chat_id, "text": message}

    if with_button:
        if not APP_URL.startswith("https://"):
            raise RuntimeError("Render HTTPS application URL is missing")
        params["reply_markup"] = {
            "inline_keyboard": [[{
                "text": "📊 Open Gold Chart",
                "web_app": {"url": APP_URL}
            }]]
        }

    telegram_api("sendMessage", params)

def handle_telegram_update(update):
    message = update.get("message", {})
    message_text = message.get("text", "")
    chat_id = message.get("chat", {}).get("id")

    if not chat_id:
        return

    if message_text.startswith("/start"):
        send_message(
            chat_id,
            "Welcome to Gold Chart!\n\n"
            "Your macroeconomic charting dashboard is ready.\n\n"
            "Explore the US Broad Dollar Index and "
            "10-Year TIPS Real Yield.",
            with_button=True,
        )
        print("Replied to /start")

    elif message_text.startswith("/help"):
        send_message(
            chat_id,
            "Use /start to open the Gold Chart dashboard."
        )
        print("Replied to /help")

class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, content, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/health":
            self.send_bytes(b'{"status":"ok"}', "application/json")
            return

        if parsed.path == "/api/data":
            params = parse_qs(parsed.query)
            method = params.get("method", ["base_100"])[0]
            range_name = params.get("range", ["MAX"])[0]

            try:
                result = read_data(method, range_name)
                body = json.dumps(result).encode("utf-8")
                self.send_bytes(body, "application/json; charset=utf-8")
            except Exception as exc:
                print("[API ERROR]", type(exc).__name__, str(exc))
                body = json.dumps({
                    "error": "Unable to load chart data. Please try again."
                }).encode("utf-8")
                self.send_bytes(body, "application/json; charset=utf-8", 400)
            return

        routes = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/index.html": ("index.html", "text/html; charset=utf-8"),
            "/style.css": ("style.css", "text/css; charset=utf-8"),
            "/app.js": ("app.js", "application/javascript; charset=utf-8"),
            "/telegram.js": ("telegram.js", "application/javascript; charset=utf-8"),
        }

        if parsed.path not in routes:
            self.send_bytes(b"Not found", "text/plain", 404)
            return

        filename, content_type = routes[parsed.path]
        path = ROOT / filename

        if not path.exists():
            self.send_bytes(b"Application file missing", "text/plain", 404)
            return

        self.send_bytes(path.read_bytes(), content_type)

    def do_POST(self):
        if urlparse(self.path).path != "/telegram/webhook":
            self.send_bytes(b"Not found", "text/plain", 404)
            return

        supplied_secret = self.headers.get(
            "X-Telegram-Bot-Api-Secret-Token", ""
        )

        if not WEBHOOK_SECRET or not hmac.compare_digest(
            supplied_secret, WEBHOOK_SECRET
        ):
            self.send_bytes(b"Forbidden", "text/plain", 403)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_000_000:
                self.send_bytes(b"Invalid request size", "text/plain", 400)
                return

            update = json.loads(self.rfile.read(length).decode("utf-8"))
            handle_telegram_update(update)
            self.send_bytes(b"OK", "text/plain", 200)

        except Exception as exc:
            print("[WEBHOOK ERROR]", type(exc).__name__, str(exc))
            self.send_bytes(b"Webhook processing failed", "text/plain", 500)

    def log_message(self, fmt, *args):
        print("[HTTP]", fmt % args)

def register_webhook():
    if not TOKEN or not WEBHOOK_SECRET or not APP_URL.startswith("https://"):
        print("Telegram webhook not configured: check Render environment variables.")
        return

    webhook_url = APP_URL + "/telegram/webhook"

    try:
        telegram_api("setWebhook", {
            "url": webhook_url,
            "secret_token": WEBHOOK_SECRET,
            "allowed_updates": ["message"],
        })
        print("Telegram webhook registered successfully.")
    except Exception as exc:
        print("[WEBHOOK SETUP ERROR]", type(exc).__name__, str(exc))

def main():
    port = int(os.environ.get("PORT", "8765"))

    print("\nGOLD CHART — RENDER WEB SERVICE")
    print("=" * 45)
    print("Project directory:", PROJECT_ROOT)
    print("Data directory:", DATA)
    print("Listening on port:", port)

    register_webhook()

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("Gold Chart server is ready.")
    server.serve_forever()

if __name__ == "__main__":
    main()
