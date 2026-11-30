"""
Phase 5 — Telegram Alert Bot
=============================
Sends landslide hazard alerts to subscribed Telegram users
when hazard score > threshold OR rainfall > threshold.

Run manually:
    python alerts/telegram_bot.py

Or triggered by GitHub Actions (.github/workflows/daily_alert.yml)
"""

import os, sys, json, requests
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN   = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID     = os.getenv("TELEGRAM_CHAT_ID")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")

ALERT_SCORE_THRESHOLD = float(os.getenv("ALERT_SCORE_THRESHOLD", "0.80"))
ALERT_RAIN_THRESHOLD  = float(os.getenv("ALERT_RAIN_THRESHOLD_MM", "50"))

BASE_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"


# ── Helpers ───────────────────────────────────────────────────

def send_message(chat_id: str, text: str, parse_mode: str = "HTML") -> bool:
    """Send a Telegram message."""
    resp = requests.post(f"{BASE_URL}/sendMessage", json={
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }, timeout=10)
    return resp.ok


def fetch_rain_realtime() -> dict:
    """Fetch current 24-hr rainfall from Open-Meteo (Shimla area)."""
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=31.1&longitude=77.17"
        "&hourly=precipitation"
        "&forecast_days=2"
        "&timezone=Asia%2FKolkata"
    )
    try:
        r = requests.get(url, timeout=15)
        r.raise_for_status()
        data = r.json()
        hourly_rain = data["hourly"]["precipitation"]
        r24 = sum(hourly_rain[-24:])   # last 24 hours
        r72 = sum(hourly_rain[-72:])   # last 72 hours
        api_index = min(1.0, r72 / 300.0)
        return {"r24_mm": round(r24, 1), "r72_mm": round(r72, 1), "api_index": round(api_index, 3)}
    except Exception as e:
        print(f"⚠️ Rain API failed: {e}")
        return {"r24_mm": 0.0, "r72_mm": 0.0, "api_index": 0.0}


def fetch_high_risk_cells() -> list[dict]:
    """Fetch High-Alert cells from Supabase."""
    if not SUPABASE_URL:
        # Fallback: read from local CSV
        import pandas as pd
        csv = Path(__file__).parent.parent / "outputs" / "streamlit_app" / "high_risk_zones.csv"
        df = pd.read_csv(csv)
        high = df[df["hazard_score"] >= ALERT_SCORE_THRESHOLD]
        return high.head(5).to_dict(orient="records")

    headers = {"apikey": SUPABASE_ANON_KEY, "Authorization": f"Bearer {SUPABASE_ANON_KEY}"}
    url = (f"{SUPABASE_URL}/rest/v1/hexagon_cells"
           f"?hazard_score=gte.{ALERT_SCORE_THRESHOLD}"
           f"&order=hazard_score.desc&limit=5")
    try:
        r = requests.get(url, headers=headers, timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"⚠️ Supabase fetch failed: {e}")
        return []


def log_run_to_supabase(rain: dict, high_count: int, max_score: float, alert_sent: bool):
    """Log this prediction run to Supabase prediction_logs table."""
    if not SUPABASE_URL:
        return
    headers = {
        "apikey": SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {SUPABASE_ANON_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal",
    }
    payload = {
        "trigger": "cron",
        "r24_mm": rain["r24_mm"],
        "api_value": rain["api_index"],
        "high_alert_count": high_count,
        "max_score": max_score,
        "alert_sent": alert_sent,
        "alert_sent_at": datetime.now(timezone.utc).isoformat() if alert_sent else None,
    }
    try:
        requests.post(f"{SUPABASE_URL}/rest/v1/prediction_logs",
                      headers=headers, json=payload, timeout=10)
    except Exception as e:
        print(f"⚠️ Log to Supabase failed: {e}")


# ── Main Alert Logic ──────────────────────────────────────────

def run_alert():
    if not BOT_TOKEN or not CHAT_ID:
        print("❌ TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not set in .env")
        sys.exit(1)

    now = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    rain = fetch_rain_realtime()
    top_cells = fetch_high_risk_cells()

    r24 = rain["r24_mm"]
    api = rain["api_index"]
    max_score = max((c.get("hazard_score", 0) for c in top_cells), default=0.0)
    high_count = len(top_cells)

    # Decide whether to send alert
    should_alert = (r24 >= ALERT_RAIN_THRESHOLD) or (max_score >= ALERT_SCORE_THRESHOLD)

    print(f"🌧️  R24={r24} mm | API={api:.3f} | High cells={high_count} | Max score={max_score:.3f}")
    print(f"🚨 Alert needed: {should_alert}")

    alert_sent = False

    if should_alert:
        # Build alert message
        rain_status = "🔴 HIGH" if r24 >= ALERT_RAIN_THRESHOLD else "🟡 ELEVATED"
        risk_emoji = "🔴" if max_score >= 0.85 else "🟠"

        top_lines = ""
        for i, cell in enumerate(top_cells[:5], 1):
            score = cell.get("hazard_score", 0)
            lat = cell.get("lat", 0)
            lon = cell.get("lon", 0)
            elev = cell.get("elev_mean", 0)
            top_lines += f"\n  #{i} Score: <b>{score:.3f}</b> | {lat:.3f}°N, {lon:.3f}°E | Elev: {elev:.0f}m"

        message = f"""
🏔️ <b>LANDSLIDE EARLY WARNING ALERT</b>
━━━━━━━━━━━━━━━━━━━━━━━━━━━
📅 {now}
📍 Uttarakhand &amp; Himachal Pradesh, India

🌧️ <b>Rainfall Status:</b> {rain_status}
   • 24-hr Precipitation: <b>{r24} mm</b>
   • Antecedent API Index: <b>{api:.3f}</b>
   • Threshold: {ALERT_RAIN_THRESHOLD} mm

{risk_emoji} <b>Top High-Risk Zones:</b> {high_count} cells above {ALERT_SCORE_THRESHOLD}
{top_lines}

⚠️ <b>Recommended Actions:</b>
   • Avoid hill roads and steep slopes
   • Monitor local authority advisories
   • Check NDMA: https://ndma.gov.in

🤖 Landslide AI EWS v1.0 | XGBoost AUC 0.875
━━━━━━━━━━━━━━━━━━━━━━━━━━━
""".strip()

        ok = send_message(CHAT_ID, message)
        alert_sent = ok
        if ok:
            print(f"✅ Alert sent to chat {CHAT_ID}")
        else:
            print(f"❌ Failed to send Telegram message")
    else:
        # Send daily status (no alert)
        message = f"""
✅ <b>Daily Landslide Risk Check — All Clear</b>
📅 {now}
🌧️ 24-hr Rainfall: {r24} mm (threshold: {ALERT_RAIN_THRESHOLD} mm)
📊 Max Hazard Score: {max_score:.3f} (threshold: {ALERT_SCORE_THRESHOLD})
No immediate landslide risk detected for Uttarakhand/Himachal Pradesh.
🤖 Landslide AI EWS v1.0
""".strip()
        send_message(CHAT_ID, message)
        print("✅ Daily all-clear message sent.")
        alert_sent = False

    # Log to Supabase
    log_run_to_supabase(rain, high_count, max_score, alert_sent)
    return alert_sent


if __name__ == "__main__":
    run_alert()
