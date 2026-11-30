"""
Shared core for Landslide AI Telegram Bot (@AILP_EWSBot)
========================================================
Provides data loading (Supabase + CSV fallback), Open-Meteo weather/forecast,
spatial queries, rainfall simulation, inline keyboards, and all 19 feature handlers.
"""

import os
import math
import time
import json
import requests
import pandas as pd
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OWNER_CHAT_ID = str(os.getenv("TELEGRAM_CHAT_ID", "")).strip()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY", "")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
STREAMLIT_URL = os.getenv("STREAMLIT_URL", "https://ailp-ews-bdyau2etc6yhcey5n5bwwr.streamlit.app")

ALERT_SCORE_THRESHOLD = float(os.getenv("ALERT_SCORE_THRESHOLD", "0.80"))
ALERT_RAIN_THRESHOLD = float(os.getenv("ALERT_RAIN_THRESHOLD_MM", "50"))

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

CITY_PRESETS = {
    "shimla":    {"name": "Shimla, HP",          "lat": 31.1048, "lon": 77.1734},
    "dehradun":  {"name": "Dehradun, UK",        "lat": 30.3165, "lon": 78.0322},
    "manali":    {"name": "Manali, HP",          "lat": 32.2432, "lon": 77.1892},
    "nainital":  {"name": "Nainital, UK",        "lat": 29.3919, "lon": 79.4542},
    "joshimath": {"name": "Joshimath, UK",       "lat": 30.5506, "lon": 79.5660},
    "gangtok":   {"name": "Gangtok, Sikkim",     "lat": 27.3389, "lon": 88.6065},
}

_CELL_CACHE: dict = {"ts": 0.0, "df": None, "source": "local"}


# ── Telegram API Helpers ──────────────────────────────────────

def tg_post(method: str, payload: dict, timeout: int = 15) -> dict:
    try:
        r = requests.post(f"{TG_API}/{method}", json=payload, timeout=timeout)
        return r.json()
    except Exception as e:
        return {"ok": False, "description": str(e)}


def send_message(chat_id: str | int, text: str, reply_markup: dict | None = None,
                 parse_mode: str = "HTML") -> bool:
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = tg_post("sendMessage", payload)
    return bool(res.get("ok"))


def send_photo(chat_id: str | int, photo_path: Path, caption: str = "") -> bool:
    if not photo_path.exists():
        return False
    try:
        with open(photo_path, "rb") as f:
            r = requests.post(
                f"{TG_API}/sendPhoto",
                data={"chat_id": chat_id, "caption": caption, "parse_mode": "HTML"},
                files={"photo": f},
                timeout=30,
            )
        return r.ok
    except Exception:
        return False


def answer_callback(callback_id: str, text: str = "") -> None:
    tg_post("answerCallbackQuery", {"callback_query_id": callback_id, "text": text})


def register_commands() -> bool:
    commands = [
        {"command": "start",       "description": "Welcome & interactive menu"},
        {"command": "status",      "description": "Live system & Supabase summary"},
        {"command": "top5",        "description": "Top 5 highest-risk zones"},
        {"command": "top10",       "description": "Top 10 highest-risk zones"},
        {"command": "rain",        "description": "Live 24h/72h rainfall & API"},
        {"command": "forecast",    "description": "7-day Himalayan rain forecast"},
        {"command": "simulate",    "description": "Simulate storm: /simulate 120"},
        {"command": "check",       "description": "Check coordinates: /check 31.1 77.2"},
        {"command": "nearby",      "description": "Radius scan: /nearby 31.1 77.2 15"},
        {"command": "city",        "description": "Quick Himalayan city check"},
        {"command": "subscribe",   "description": "Subscribe to daily alerts"},
        {"command": "unsubscribe", "description": "Stop daily alerts"},
        {"command": "myalerts",    "description": "View your alert settings"},
        {"command": "history",     "description": "Last 5 prediction runs"},
        {"command": "model",       "description": "Model AUC & physics mask stats"},
        {"command": "explain",     "description": "Top SHAP feature drivers"},
        {"command": "charts",      "description": "Send model benchmark charts"},
        {"command": "sos",         "description": "NDMA/SDRF emergency helplines"},
        {"command": "dashboard",   "description": "Open live Streamlit dashboard"},
        {"command": "help",        "description": "Show all commands"},
    ]
    res = tg_post("setMyCommands", {"commands": commands})
    return bool(res.get("ok"))


# ── Inline Keyboards ──────────────────────────────────────────

def main_menu_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "📊 Status",      "callback_data": "cmd:status"},
                {"text": "🏆 Top 5 Zones", "callback_data": "cmd:top5"},
                {"text": "🌧️ Live Rain",   "callback_data": "cmd:rain"},
            ],
            [
                {"text": "📅 7-Day Forecast", "callback_data": "cmd:forecast"},
                {"text": "🏙️ Check City",     "callback_data": "menu:cities"},
            ],
            [
                {"text": "🧠 Model & SHAP", "callback_data": "cmd:explain"},
                {"text": "📈 Charts",       "callback_data": "cmd:charts"},
                {"text": "📜 History",      "callback_data": "cmd:history"},
            ],
            [
                {"text": "🔔 Subscribe",    "callback_data": "cmd:subscribe"},
                {"text": "🆘 SOS Helplines", "callback_data": "cmd:sos"},
                {"text": "🌐 Dashboard",    "url": STREAMLIT_URL},
            ],
        ]
    }


def cities_keyboard() -> dict:
    return {
        "inline_keyboard": [
            [
                {"text": "🏔️ Shimla",    "callback_data": "city:shimla"},
                {"text": "🌲 Dehradun",  "callback_data": "city:dehradun"},
                {"text": "❄️ Manali",    "callback_data": "city:manali"},
            ],
            [
                {"text": "🌊 Nainital",  "callback_data": "city:nainital"},
                {"text": "⛰️ Joshimath", "callback_data": "city:joshimath"},
                {"text": "🌿 Gangtok",   "callback_data": "city:gangtok"},
            ],
            [{"text": "⬅️ Main Menu", "callback_data": "cmd:menu"}],
        ]
    }


# ── Data & Supabase Helpers ───────────────────────────────────

def _sb_headers(service: bool = False) -> dict:
    key = SUPABASE_SERVICE_KEY if (service and SUPABASE_SERVICE_KEY) else SUPABASE_ANON_KEY
    return {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def _clean_risk(val: str) -> str:
    s = str(val).lower()
    if "youden" in s or s.startswith("high"):
        return "High"
    if "elevated" in s or "recall" in s or "medium" in s or "moderate" in s:
        return "Moderate"
    return "Low"


def fetch_cells(force: bool = False) -> tuple[pd.DataFrame, str]:
    now = time.time()
    if not force and _CELL_CACHE["df"] is not None and (now - _CELL_CACHE["ts"] < 300):
        return _CELL_CACHE["df"], _CELL_CACHE["source"]

    if SUPABASE_URL and SUPABASE_ANON_KEY:
        cols = "h3_id,lat,lon,hazard_score,risk_level,elev_mean,slope_max,clay_pct,api_index,dist_to_train_km"
        all_rows, offset, page = [], 0, 1000
        try:
            while True:
                url = (f"{SUPABASE_URL}/rest/v1/hexagon_cells?select={cols}"
                       f"&order=hazard_score.desc&limit={page}&offset={offset}")
                r = requests.get(url, headers=_sb_headers(False), timeout=10)
                if not r.ok:
                    raise RuntimeError(f"HTTP {r.status_code}")
                batch = r.json()
                if not batch:
                    break
                all_rows.extend(batch)
                if len(batch) < page:
                    break
                offset += page
            if all_rows:
                df = pd.DataFrame(all_rows)
                df["risk_level"] = df["risk_level"].apply(_clean_risk)
                _CELL_CACHE.update({"ts": now, "df": df, "source": "Supabase Live DB"})
                return df, "Supabase Live DB"
        except Exception:
            pass

    csv_path = BASE_DIR / "outputs" / "streamlit_app" / "high_risk_zones.csv"
    df = pd.read_csv(csv_path)
    df["risk_level"] = df["risk_level"].apply(_clean_risk)
    _CELL_CACHE.update({"ts": now, "df": df, "source": "Local CSV"})
    return df, "Local CSV"


def fetch_logs(limit: int = 5) -> list[dict]:
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return []
    url = f"{SUPABASE_URL}/rest/v1/prediction_logs?order=run_at.desc&limit={limit}"
    try:
        r = requests.get(url, headers=_sb_headers(False), timeout=10)
        return r.json() if r.ok else []
    except Exception:
        return []


def log_run_to_supabase(rain: dict, high_count: int, max_score: float, alert_sent: bool,
                        trigger: str = "cron", notes: str = "") -> None:
    if not SUPABASE_URL:
        return
    headers = _sb_headers(service=True)
    headers["Prefer"] = "return=minimal"
    payload = {
        "trigger": trigger,
        "r24_mm": rain["r24_mm"],
        "api_value": rain["api_index"],
        "high_alert_count": high_count,
        "max_score": max_score,
        "alert_sent": alert_sent,
        "alert_sent_at": datetime.now(timezone.utc).isoformat() if alert_sent else None,
        "notes": notes or None,
    }
    try:
        requests.post(f"{SUPABASE_URL}/rest/v1/prediction_logs",
                      headers=headers, json=payload, timeout=10)
    except Exception:
        pass


def upsert_subscription(chat_id: str | int, name: str, min_score: float = 0.75) -> bool:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return False
    headers = _sb_headers(service=True)
    headers["Prefer"] = "resolution=merge-duplicates,return=minimal"
    payload = {
        "telegram_chat_id": str(chat_id),
        "name": name or "Telegram User",
        "min_score": float(min_score),
        "is_active": True,
    }
    try:
        r = requests.post(
            f"{SUPABASE_URL}/rest/v1/alert_subscriptions?on_conflict=telegram_chat_id",
            headers=headers, json=payload, timeout=10,
        )
        return r.ok
    except Exception:
        return False


def deactivate_subscription(chat_id: str | int) -> bool:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return False
    try:
        r = requests.patch(
            f"{SUPABASE_URL}/rest/v1/alert_subscriptions?telegram_chat_id=eq.{chat_id}",
            headers=_sb_headers(service=True),
            json={"is_active": False},
            timeout=10,
        )
        return r.ok
    except Exception:
        return False


def get_subscription(chat_id: str | int) -> dict | None:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        return None
    try:
        r = requests.get(
            f"{SUPABASE_URL}/rest/v1/alert_subscriptions?telegram_chat_id=eq.{chat_id}&limit=1",
            headers=_sb_headers(service=True), timeout=10,
        )
        rows = r.json() if r.ok else []
        return rows[0] if rows else None
    except Exception:
        return None


def get_active_subscribers() -> list[dict]:
    subs = []
    if SUPABASE_URL and SUPABASE_SERVICE_KEY:
        try:
            r = requests.get(
                f"{SUPABASE_URL}/rest/v1/alert_subscriptions?is_active=eq.true",
                headers=_sb_headers(service=True), timeout=10,
            )
            if r.ok:
                subs = r.json()
        except Exception:
            pass
    if OWNER_CHAT_ID and not any(str(s.get("telegram_chat_id")) == OWNER_CHAT_ID for s in subs):
        subs.append({"telegram_chat_id": OWNER_CHAT_ID, "min_score": ALERT_SCORE_THRESHOLD, "name": "Owner"})
    return subs


# ── Weather, Forecast & Simulation ────────────────────────────

def fetch_rain_realtime(lat: float = 31.1, lon: float = 77.17) -> dict:
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&hourly=precipitation&past_days=3&forecast_days=1&timezone=Asia%2FKolkata"
    )
    try:
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        vals = [v or 0.0 for v in r.json()["hourly"]["precipitation"]]
        r24 = sum(vals[-24:])
        r72 = sum(vals[-72:])
        api_index = min(1.0, r72 / 300.0)
        return {"r24_mm": round(r24, 1), "r72_mm": round(r72, 1), "api_index": round(api_index, 3), "ok": True}
    except Exception as e:
        return {"r24_mm": 0.0, "r72_mm": 0.0, "api_index": 0.0, "ok": False, "error": str(e)}


def fetch_rain_forecast(lat: float = 31.1, lon: float = 77.17) -> list[dict]:
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&daily=precipitation_sum,precipitation_probability_max&forecast_days=7&timezone=Asia%2FKolkata"
    )
    try:
        r = requests.get(url, timeout=12)
        r.raise_for_status()
        d = r.json()["daily"]
        out = []
        for dt, mm, prob in zip(d["time"], d["precipitation_sum"], d["precipitation_probability_max"]):
            out.append({"date": dt, "mm": round(mm or 0.0, 1), "prob": int(prob or 0)})
        return out
    except Exception:
        return []


def simulate_rain_impact(r24_mm: float) -> dict:
    df, _ = fetch_cells()
    # Apply physical slope mask (slope >= 15 deg) + rainfall saturation boost
    rain_boost = min(0.28, (r24_mm / 150.0) * 0.22)
    sim_scores = df["hazard_score"].copy()
    steep = df["slope_max"].fillna(0) >= 15
    sim_scores = sim_scores.where(~steep, (sim_scores + rain_boost).clip(0.0, 0.99))
    sim_scores = sim_scores.where(steep, (sim_scores * 0.35).clip(0.0, 0.39))

    n_high = int((sim_scores >= 0.75).sum())
    n_mod = int(((sim_scores >= 0.40) & (sim_scores < 0.75)).sum())
    base_high = int((df["hazard_score"] >= 0.75).sum())
    return {
        "r24_mm": r24_mm,
        "boost": round(rain_boost, 3),
        "n_high": n_high,
        "delta_high": n_high - base_high,
        "n_mod": n_mod,
        "max_score": round(float(sim_scores.max()), 3),
    }


# ── Spatial Helpers ───────────────────────────────────────────

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def find_nearest_and_nearby(lat: float, lon: float, radius_km: float = 15.0) -> dict:
    df, _ = fetch_cells()
    dists = df.apply(lambda row: haversine_km(lat, lon, row["lat"], row["lon"]), axis=1)
    df_d = df.assign(dist_km=dists).sort_values("dist_km")
    nearest = df_d.iloc[0].to_dict()
    within = df_d[df_d["dist_km"] <= radius_km]
    return {
        "nearest": nearest,
        "within_count": len(within),
        "within_high": int((within["risk_level"] == "High").sum()),
        "within_mod": int((within["risk_level"] == "Moderate").sum()),
        "within_max": round(float(within["hazard_score"].max()), 3) if len(within) else None,
        "radius_km": radius_km,
    }


# ── Message Formatters (All 19 Features) ──────────────────────

def fmt_welcome(name: str = "") -> str:
    hi = f"Hi {name}! " if name else ""
    return (
        f"🏔️ <b>Landslide AI Early Warning System</b>\n"
        f"{hi}Uttarakhand, Himachal Pradesh &amp; Sikkim\n\n"
        f"Tap any button below, <b>send a Location Pin 📍</b>, or type a command:\n"
        f"• <code>/check 31.10 77.17</code> — Hazard at coordinates\n"
        f"• <code>/nearby 31.10 77.17 15</code> — Scan 15 km radius\n"
        f"• <code>/simulate 120</code> — Simulate 120 mm storm\n"
        f"• <code>/city shimla</code> — Quick Himalayan city check\n"
        f"• <code>/subscribe 0.75</code> — Daily alerts at custom threshold"
    )


def fmt_help() -> str:
    return (
        "📖 <b>All @AILP_EWSBot Commands</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "<b>Status &amp; Zones</b>\n"
        "• /status — Live DB stats &amp; latest run\n"
        "• /top5 or /top10 — Highest-risk H3 cells\n"
        "• /city &lt;name&gt; — Shimla, Dehradun, Manali, Nainital, Joshimath, Gangtok\n\n"
        "<b>Location &amp; Radius</b>\n"
        "• 📍 <i>Send a Location Pin</i> — Instant cell lookup\n"
        "• /check &lt;lat&gt; &lt;lon&gt; — Nearest cell hazard\n"
        "• /nearby &lt;lat&gt; &lt;lon&gt; [km] — Radius risk scan\n\n"
        "<b>Weather &amp; Simulation</b>\n"
        "• /rain — Live 24h/72h rain &amp; API index\n"
        "• /forecast — 7-day precipitation outlook\n"
        "• /simulate &lt;mm&gt; — Storm impact simulator\n\n"
        "<b>Alerts &amp; Model</b>\n"
        "• /subscribe [score] — Join daily alerts\n"
        "• /unsubscribe — Stop daily alerts\n"
        "• /myalerts — Your alert settings\n"
        "• /history — Last 5 prediction runs\n"
        "• /model — XGBoost AUC &amp; physics mask\n"
        "• /explain — Top SHAP risk drivers\n"
        "• /charts — Benchmark &amp; confusion PNGs\n"
        "• /sos — NDMA/SDRF emergency helplines\n"
        "• /dashboard — Live Streamlit web app"
    )


def fmt_status() -> str:
    df, source = fetch_cells()
    n_total = len(df)
    n_high = int((df["risk_level"] == "High").sum())
    n_mod = int((df["risk_level"] == "Moderate").sum())
    max_sc = float(df["hazard_score"].max())
    logs = fetch_logs(1)
    last_run = logs[0]["run_at"][:16].replace("T", " ") + " UTC" if logs else "N/A"
    return (
        f"📊 <b>System Status</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• <b>Data Source:</b> {source}\n"
        f"• <b>H3 Cells Scored:</b> {n_total:,} (~{n_total*0.73:,.0f} km²)\n"
        f"• 🔴 <b>High-Alert:</b> {n_high:,} ({n_high/n_total*100:.1f}%)\n"
        f"• 🟠 <b>Moderate:</b> {n_mod:,} ({n_mod/n_total*100:.1f}%)\n"
        f"• 🏆 <b>Peak Hazard Score:</b> {max_sc:.3f}\n"
        f"• ⏱️ <b>Latest Run:</b> {last_run}\n"
        f"• 🤖 <b>Peak Model:</b> XGBoost (ROC-AUC 0.875)"
    )


def fmt_top(n: int = 5) -> str:
    df, _ = fetch_cells()
    top = df.sort_values("hazard_score", ascending=False).head(n)
    lines = [f"🏆 <b>Top {n} Highest-Risk H3 Zones</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    for i, (_, r) in enumerate(top.iterrows(), 1):
        maps_url = f"https://maps.google.com/?q={r['lat']:.5f},{r['lon']:.5f}"
        lines.append(
            f"<b>#{i}</b> Score: <b>{r['hazard_score']:.3f}</b> ({r['risk_level']})\n"
            f"   📍 <a href='{maps_url}'>{r['lat']:.4f}°N, {r['lon']:.4f}°E</a> | "
            f"Slope: {r['slope_max']:.0f}° | Elev: {r['elev_mean']:.0f}m"
        )
    return "\n".join(lines)


def fmt_rain(lat: float = 31.1, lon: float = 77.17, label: str = "Shimla / Himachal & Uttarakhand") -> str:
    rain = fetch_rain_realtime(lat, lon)
    if not rain["ok"]:
        return f"⚠️ Weather API temporarily unavailable ({rain.get('error', 'timeout')})."
    r24, r72, api = rain["r24_mm"], rain["r72_mm"], rain["api_index"]
    badge = "🔴 HEAVY" if r24 >= ALERT_RAIN_THRESHOLD else ("🟡 MODERATE" if r24 >= 15 else "🟢 LOW")
    return (
        f"🌧️ <b>Live Rainfall Report</b>\n"
        f"📍 {label}\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• <b>Status:</b> {badge}\n"
        f"• <b>24-hr Rain:</b> {r24} mm (alert ≥ {ALERT_RAIN_THRESHOLD:.0f} mm)\n"
        f"• <b>72-hr Rain:</b> {r72} mm\n"
        f"• <b>Antecedent API Index:</b> {api:.3f}\n"
        f"• <b>Source:</b> Open-Meteo Real-Time API"
    )


def fmt_forecast(lat: float = 31.1, lon: float = 77.17, label: str = "Shimla / Western Himalayas") -> str:
    days = fetch_rain_forecast(lat, lon)
    if not days:
        return "⚠️ 7-day forecast unavailable right now. Please try again shortly."
    lines = [f"📅 <b>7-Day Rainfall Forecast</b>\n📍 {label}\n━━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    for d in days:
        icon = "🔴" if d["mm"] >= 50 else ("🟡" if d["mm"] >= 15 else "🟢")
        lines.append(f"{icon} <b>{d['date']}</b>: {d['mm']} mm (prob {d['prob']}%)")
    return "\n".join(lines)


def fmt_simulate(r24_mm: float) -> str:
    res = simulate_rain_impact(r24_mm)
    sign = "+" if res["delta_high"] >= 0 else ""
    return (
        f"⛈️ <b>Rainfall Trigger Simulation ({res['r24_mm']:.0f} mm / 24h)</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"• <b>Saturation Boost:</b> +{res['boost']:.3f} (Slope ≥ 15° mask active)\n"
        f"• 🔴 <b>Projected High-Alert Cells:</b> {res['n_high']:,} ({sign}{res['delta_high']:,} vs baseline)\n"
        f"• 🟠 <b>Projected Moderate Cells:</b> {res['n_mod']:,}\n"
        f"• 📈 <b>Peak Projected Score:</b> {res['max_score']:.3f}"
    )


def fmt_location_check(lat: float, lon: float, radius_km: float = 15.0, title: str = "") -> str:
    res = find_nearest_and_nearby(lat, lon, radius_km)
    c = res["nearest"]
    maps_url = f"https://maps.google.com/?q={c['lat']:.5f},{c['lon']:.5f}"
    hdr = f"📍 <b>{title}</b>\n" if title else f"📍 <b>Hazard Check ({lat:.4f}°N, {lon:.4f}°E)</b>\n"
    emoji = "🔴" if c["risk_level"] == "High" else ("🟠" if c["risk_level"] == "Moderate" else "🟢")
    within_txt = (
        f"Within {radius_km:.0f} km: <b>{res['within_count']}</b> scored cells "
        f"(🔴 {res['within_high']} High, 🟠 {res['within_mod']} Mod)"
        if res["within_count"] > 0
        else f"Outside the Uttarakhand/HP training grid (nearest scored cell is {c['dist_km']:.1f} km away)."
    )
    return (
        f"{hdr}━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"<b>Nearest H3 Cell:</b> <code>{c['h3_id']}</code> ({c['dist_km']:.1f} km)\n"
        f"• {emoji} <b>Risk Level:</b> {c['risk_level']} (Score: <b>{c['hazard_score']:.3f}</b>)\n"
        f"• ⛰️ <b>Elevation:</b> {c['elev_mean']:.0f} m | <b>Max Slope:</b> {c['slope_max']:.1f}°\n"
        f"• 🪨 <b>Topsoil Clay:</b> {c['clay_pct']:.1f}% | <b>API:</b> {c['api_index']:.3f}\n"
        f"• 🗺️ <a href='{maps_url}'>Open Nearest Cell on Google Maps</a>\n\n"
        f"🔎 <b>Radius Scan:</b> {within_txt}"
    )


def fmt_history() -> str:
    logs = fetch_logs(5)
    if not logs:
        return "📜 No prediction logs found yet in Supabase."
    lines = ["📜 <b>Last 5 Prediction Runs</b>\n━━━━━━━━━━━━━━━━━━━━━━━━━━━"]
    for row in logs:
        ts = str(row.get("run_at", ""))[:16].replace("T", " ")
        trig = row.get("trigger", "cron")
        r24 = row.get("r24_mm")
        r24_s = f"{r24:.1f}mm" if r24 is not None else "—"
        mx = row.get("max_score")
        mx_s = f"{mx:.3f}" if mx is not None else "—"
        al = "🚨 Sent" if row.get("alert_sent") else "✅ Log"
        lines.append(f"• <b>{ts}</b> [{trig}] | Rain: {r24_s} | Max: {mx_s} | {al}")
    return "\n".join(lines)


def fmt_model() -> str:
    return (
        "🤖 <b>ML Benchmarks &amp; Physics Constraints</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "• 🏆 <b>XGBoost Full:</b> ROC-AUC <b>0.875</b> (Spatial Block CV)\n"
        "• 🌲 <b>Random Forest Full:</b> ROC-AUC <b>0.861</b>\n"
        "• 🛣️ <b>No-Road Ablation:</b> ROC-AUC <b>0.851</b> (&gt;97% retention — proves terrain physics drive predictions, not road reporting bias)\n"
        "• ⛰️ <b>Physics Hard Mask:</b> Slope &lt; 15° forced to Low Risk\n"
        "• 🌿 <b>Cross-Region Test:</b> Sikkim 2024 Teesta V validated ✓"
    )


def fmt_explain() -> str:
    return (
        "🧠 <b>Top SHAP Feature Drivers (Random Forest)</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "1. 🛣️ <b>dist_road_km</b> — 0.159 <i>(reporting bias feature)</i>\n"
        "2. 🪨 <b>clay_pct</b> — 0.052 <i>(soil water retention)</i>\n"
        "3. ⛰️ <b>elev_mean</b> — 0.051 <i>(orographic &amp; freeze-thaw)</i>\n"
        "4. 🧱 <b>bdod</b> — 0.027 <i>(soil bulk density)</i>\n"
        "5. 🏖️ <b>sand_pct</b> — 0.022 <i>(permeability)</i>\n"
        "6. ⚡ <b>dist_fault_km</b> — 0.020 <i>(tectonic weakness)</i>\n"
        "7. 📐 <b>tri_mean</b> — 0.018 <i>(terrain ruggedness)</i>\n\n"
        "<i>See Tab 3 of the Dashboard for per-cell waterfall plots.</i>"
    )


def fmt_sos() -> str:
    return (
        "🆘 <b>Emergency Helplines &amp; Safety Checklist</b>\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "• <b>National Emergency:</b> <code>112</code>\n"
        "• <b>NDMA Helpline:</b> <code>1078</code> / <code>011-26701728</code>\n"
        "• <b>Uttarakhand SDMA / SDRF:</b> <code>1070</code> / <code>0135-2710334</code>\n"
        "• <b>Himachal Pradesh SDMA:</b> <code>1070</code> / <code>1077</code>\n"
        "• <b>Sikkim SDMA:</b> <code>1070</code> / <code>03592-202664</code>\n\n"
        "⚠️ <b>If Heavy Rain / Cracks Appear:</b>\n"
        "1. Evacuate steep slopes &amp; valley floors immediately.\n"
        "2. Avoid NH-5, NH-7, and river-cut hill roads.\n"
        "3. Listen for unusual rumbling or tilting trees/poles."
    )
