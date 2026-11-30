"""
Phase 5 — Interactive 2-Way Telegram Bot Listener (@AILP_EWSBot)
=================================================================
Handles all 19 interactive features: commands, location pins, inline buttons,
subscriptions, storm simulation, city presets, charts, and admin test alert.

Run:
    python alerts/bot_listener.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bot_core as bc
from telegram_bot import run_alert


def handle_command(chat_id: str | int, user_name: str, text: str) -> None:
    parts = text.strip().split()
    cmd = parts[0].split("@")[0].lower()
    args = parts[1:]

    if cmd in ("/start", "/menu"):
        bc.send_message(chat_id, bc.fmt_welcome(user_name), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/help":
        bc.send_message(chat_id, bc.fmt_help(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/status":
        bc.send_message(chat_id, bc.fmt_status(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/top5":
        bc.send_message(chat_id, bc.fmt_top(5), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/top10":
        bc.send_message(chat_id, bc.fmt_top(10), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/rain":
        bc.send_message(chat_id, bc.fmt_rain(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/forecast":
        bc.send_message(chat_id, bc.fmt_forecast(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/simulate":
        try:
            mm = float(args[0]) if args else 100.0
            mm = max(0.0, min(1000.0, mm))
        except ValueError:
            bc.send_message(chat_id, "Usage: <code>/simulate 120</code> (rainfall in mm)")
            return
        bc.send_message(chat_id, bc.fmt_simulate(mm), reply_markup=bc.main_menu_keyboard())

    elif cmd in ("/check", "/nearby"):
        if len(args) < 2:
            bc.send_message(
                chat_id,
                f"Usage: <code>{cmd} 31.10 77.17</code>" + (" <code>[radius_km]</code>" if cmd == "/nearby" else "")
                + "\nOr simply send a <b>Location Pin 📍</b>!",
            )
            return
        try:
            lat, lon = float(args[0]), float(args[1])
            radius = float(args[2]) if len(args) >= 3 else 15.0
        except ValueError:
            bc.send_message(chat_id, "❌ Invalid numbers. Example: <code>/check 31.10 77.17</code>")
            return
        bc.send_message(chat_id, bc.fmt_location_check(lat, lon, radius), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/city":
        if not args:
            bc.send_message(chat_id, "🏙️ Choose a Himalayan city to inspect:", reply_markup=bc.cities_keyboard())
            return
        key = args[0].lower()
        city = bc.CITY_PRESETS.get(key)
        if not city:
            bc.send_message(chat_id, "Unknown city. Pick one below:", reply_markup=bc.cities_keyboard())
            return
        msg = bc.fmt_location_check(city["lat"], city["lon"], 20.0, title=city["name"])
        msg += "\n\n" + bc.fmt_rain(city["lat"], city["lon"], city["name"])
        bc.send_message(chat_id, msg, reply_markup=bc.cities_keyboard())

    elif cmd == "/subscribe":
        try:
            thr = float(args[0]) if args else 0.75
            thr = max(0.10, min(0.99, thr))
        except ValueError:
            thr = 0.75
        ok = bc.upsert_subscription(chat_id, user_name, thr)
        if ok:
            bc.send_message(
                chat_id,
                f"🔔 <b>Subscribed!</b> You will receive daily alerts whenever hazard score ≥ <b>{thr:.2f}</b> "
                f"or 24h rain ≥ <b>{bc.ALERT_RAIN_THRESHOLD:.0f} mm</b>.",
                reply_markup=bc.main_menu_keyboard(),
            )
        else:
            bc.send_message(chat_id, "⚠️ Could not save subscription right now.")

    elif cmd == "/unsubscribe":
        ok = bc.deactivate_subscription(chat_id)
        msg = "🔕 You have been unsubscribed from daily alerts." if ok else "⚠️ Could not update subscription."
        bc.send_message(chat_id, msg, reply_markup=bc.main_menu_keyboard())

    elif cmd == "/myalerts":
        sub = bc.get_subscription(chat_id)
        if sub and sub.get("is_active"):
            bc.send_message(
                chat_id,
                f"🔔 <b>Your Alert Settings</b>\n• Status: <b>Active</b>\n"
                f"• Score Threshold: <b>{sub.get('min_score', 0.75):.2f}</b>\n"
                f"• Chat ID: <code>{chat_id}</code>",
                reply_markup=bc.main_menu_keyboard(),
            )
        else:
            bc.send_message(chat_id, "🔕 You are not currently subscribed. Tap /subscribe to join!",
                            reply_markup=bc.main_menu_keyboard())

    elif cmd == "/history":
        bc.send_message(chat_id, bc.fmt_history(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/model":
        bc.send_message(chat_id, bc.fmt_model(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/explain":
        bc.send_message(chat_id, bc.fmt_explain(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/charts":
        out = bc.BASE_DIR / "outputs"
        p1 = out / "6model_comparison_chart.png"
        p2 = out / "6model_confusion_matrices.png"
        sent1 = bc.send_photo(chat_id, p1, "📊 6-Model ROC-AUC Comparison (Full vs No-Road vs Physical Only)")
        sent2 = bc.send_photo(chat_id, p2, "🧩 Model Confusion Matrices (Spatial Block CV)")
        if not (sent1 or sent2):
            bc.send_message(chat_id, "⚠️ Chart PNGs not found in outputs/.")

    elif cmd == "/sos":
        bc.send_message(chat_id, bc.fmt_sos(), reply_markup=bc.main_menu_keyboard())

    elif cmd == "/dashboard":
        bc.send_message(
            chat_id,
            f"🌐 <b>Live Interactive Dashboard</b>\nOpen the 6-tab Streamlit app:\n{bc.STREAMLIT_URL}",
            reply_markup={"inline_keyboard": [[{"text": "🚀 Open Dashboard", "url": bc.STREAMLIT_URL}]]},
        )

    elif cmd == "/testalert":
        if bc.OWNER_CHAT_ID and str(chat_id) != bc.OWNER_CHAT_ID:
            bc.send_message(chat_id, "⛔ Admin-only command.")
            return
        bc.send_message(chat_id, "🧪 Triggering test High-Risk alert broadcast...")
        run_alert(force_alert=True, trigger="manual_test")

    else:
        bc.send_message(chat_id, "Unknown command. Tap /help to see all commands.",
                        reply_markup=bc.main_menu_keyboard())


def handle_callback(cb: dict) -> None:
    cb_id = cb["id"]
    data = cb.get("data", "")
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    user_name = cb.get("from", {}).get("first_name", "")
    bc.answer_callback(cb_id)
    if not chat_id:
        return

    if data == "menu:cities":
        bc.send_message(chat_id, "🏙️ Choose a Himalayan city to inspect:", reply_markup=bc.cities_keyboard())
    elif data.startswith("city:"):
        city_key = data.split(":", 1)[1]
        handle_command(chat_id, user_name, f"/city {city_key}")
    elif data.startswith("cmd:"):
        cmd = "/" + data.split(":", 1)[1]
        handle_command(chat_id, user_name, cmd)


def process_update(upd: dict) -> None:
    if "callback_query" in upd:
        handle_callback(upd["callback_query"])
        return

    msg = upd.get("message")
    if not msg:
        return

    chat_id = msg["chat"]["id"]
    user_name = msg.get("from", {}).get("first_name", "")

    if "location" in msg:
        loc = msg["location"]
        reply = bc.fmt_location_check(loc["latitude"], loc["longitude"], 15.0)
        bc.send_message(chat_id, reply, reply_markup=bc.main_menu_keyboard())
        return

    text = msg.get("text", "").strip()
    if text.startswith("/"):
        handle_command(chat_id, user_name, text)
    elif text:
        bc.send_message(chat_id, bc.fmt_welcome(user_name), reply_markup=bc.main_menu_keyboard())


def run_polling() -> None:
    if not bc.BOT_TOKEN:
        print("❌ TELEGRAM_BOT_TOKEN missing in .env")
        sys.exit(1)

    ok = bc.register_commands()
    print(f"🤖 @AILP_EWSBot listener started (commands registered={ok})")
    offset = None

    while True:
        try:
            params = {"timeout": 25, "allowed_updates": ["message", "callback_query"]}
            if offset is not None:
                params["offset"] = offset
            res = bc.tg_post("getUpdates", params, timeout=35)
            if res.get("ok"):
                for upd in res.get("result", []):
                    offset = upd["update_id"] + 1
                    process_update(upd)
            else:
                time.sleep(3)
        except KeyboardInterrupt:
            print("\n🛑 Listener stopped.")
            break
        except Exception as e:
            print(f"⚠️ Polling error: {e}")
            time.sleep(5)


if __name__ == "__main__":
    run_polling()
