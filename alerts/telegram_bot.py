"""
Phase 5 — Daily Telegram Alert Broadcaster
==========================================
Broadcasts landslide hazard alerts to all active subscribers in Supabase
`alert_subscriptions` (and OWNER_CHAT_ID fallback) when hazard score or
rainfall exceeds threshold.

Run manually:
    python alerts/telegram_bot.py

Or triggered by GitHub Actions (.github/workflows/daily_alert.yml)
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_core as bc


def build_alert_message(now: str, rain: dict, top_cells: list[dict], high_count: int, max_score: float) -> str:
    r24 = rain["r24_mm"]
    api = rain["api_index"]
    rain_status = "🔴 HIGH" if r24 >= bc.ALERT_RAIN_THRESHOLD else "🟡 ELEVATED"
    risk_emoji = "🔴" if max_score >= 0.85 else "🟠"

    top_lines = ""
    for i, cell in enumerate(top_cells[:5], 1):
        score = cell.get("hazard_score", 0)
        lat = cell.get("lat", 0)
        lon = cell.get("lon", 0)
        elev = cell.get("elev_mean", 0)
        top_lines += f"\n  #{i} Score: <b>{score:.3f}</b> | {lat:.3f}°N, {lon:.3f}°E | Elev: {elev:.0f}m"

    return (
        f"🏔️ <b>LANDSLIDE EARLY WARNING ALERT</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📅 {now}\n"
        f"📍 Uttarakhand &amp; Himachal Pradesh, India\n\n"
        f"🌧️ <b>Rainfall Status:</b> {rain_status}\n"
        f"   • 24-hr Precipitation: <b>{r24} mm</b>\n"
        f"   • Antecedent API Index: <b>{api:.3f}</b>\n"
        f"   • Threshold: {bc.ALERT_RAIN_THRESHOLD:.0f} mm\n\n"
        f"{risk_emoji} <b>Top High-Risk Zones:</b> {high_count} cells above {bc.ALERT_SCORE_THRESHOLD}\n"
        f"{top_lines}\n\n"
        f"⚠️ <b>Recommended Actions:</b>\n"
        f"   • Avoid hill roads and steep slopes\n"
        f"   • Tap /sos for NDMA/SDRF helplines\n"
        f"🤖 Landslide AI EWS v1.0 | XGBoost AUC 0.875"
    )


def run_alert(force_alert: bool = False, trigger: str = "cron") -> bool:
    if not bc.BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN not set")
        sys.exit(1)

    now = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    rain = bc.fetch_rain_realtime()
    df, _ = bc.fetch_cells()

    high_df = df[df["hazard_score"] >= bc.ALERT_SCORE_THRESHOLD].sort_values("hazard_score", ascending=False)
    top_cells = high_df.head(5).to_dict(orient="records")
    high_count = len(high_df)
    max_score = float(high_df["hazard_score"].max()) if high_count else float(df["hazard_score"].max())

    subscribers = bc.get_active_subscribers()
    if not subscribers:
        print("⚠️ No active subscribers or TELEGRAM_CHAT_ID found.")
        return False

    sent_any = False
    for sub in subscribers:
        chat_id = sub["telegram_chat_id"]
        user_thr = float(sub.get("min_score") or bc.ALERT_SCORE_THRESHOLD)
        should_alert = force_alert or (rain["r24_mm"] >= bc.ALERT_RAIN_THRESHOLD) or (max_score >= user_thr)

        if should_alert:
            msg = build_alert_message(now, rain, top_cells, high_count, max_score)
        else:
            msg = (
                f"✅ <b>Daily Landslide Risk Check — All Clear</b>\n"
                f"📅 {now}\n"
                f"🌧️ 24-hr Rainfall: {rain['r24_mm']} mm (threshold: {bc.ALERT_RAIN_THRESHOLD:.0f} mm)\n"
                f"📊 Max Hazard Score: {max_score:.3f} (threshold: {user_thr:.2f})\n"
                f"🤖 Landslide AI EWS v1.0"
            )
        if bc.send_message(chat_id, msg, reply_markup=bc.main_menu_keyboard()):
            sent_any = True
            print(f"✅ Sent to {chat_id} (alert={should_alert})")
        else:
            print(f"❌ Failed for {chat_id}")

    bc.log_run_to_supabase(rain, high_count, max_score, sent_any, trigger=trigger)
    return sent_any


if __name__ == "__main__":
    run_alert()
