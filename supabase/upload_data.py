"""
Phase 4 — Upload high_risk_zones.csv to Supabase
=================================================
Run once to seed the hexagon_cells table.

Usage:
    python supabase/upload_data.py

Requires .env file with:
    SUPABASE_URL=https://xxxx.supabase.co
    SUPABASE_SERVICE_KEY=eyJ...   (Service Role key — NOT anon key)
"""

import os, sys, json
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
    print("❌ Missing SUPABASE_URL or SUPABASE_SERVICE_KEY in .env file")
    sys.exit(1)

try:
    from supabase import create_client, Client
except ImportError:
    print("Installing supabase-py...")
    os.system(f"{sys.executable} -m pip install supabase python-dotenv")
    from supabase import create_client, Client

# ── Connect ──────────────────────────────────────────────────
print(f"🔌 Connecting to {SUPABASE_URL}")
sb: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

# ── Load CSV ─────────────────────────────────────────────────
csv_path = Path(__file__).parent.parent / "outputs" / "streamlit_app" / "high_risk_zones.csv"
df = pd.read_csv(csv_path)
print(f"📂 Loaded {len(df):,} rows from {csv_path.name}")

# ── Normalize risk_level ──────────────────────────────────────
def _clean_risk(val: str) -> str:
    v = str(val).lower()
    if "youden" in v or v.startswith("high"):
        return "High"
    if "elevated" in v or "moderate" in v or "recall" in v:
        return "Moderate"
    return "Low"

df["risk_level"] = df["risk_level"].apply(_clean_risk)

# ── Select & rename columns that match schema ─────────────────
cols = {
    "h3_id": "h3_id",
    "lat": "lat",
    "lon": "lon",
    "hazard_score": "hazard_score",
    "risk_level": "risk_level",
    "elev_mean": "elev_mean",
    "slope_max": "slope_max",
    "clay_pct": "clay_pct",
    "api_index": "api_index",
    "dist_to_train_km": "dist_to_train_km",
}
records = df[[c for c in cols if c in df.columns]].rename(columns=cols)
records = records.where(pd.notnull(records), None)  # NaN → None for JSON
rows = records.to_dict(orient="records")

# ── Upload in batches of 500 ──────────────────────────────────
BATCH = 500
total = len(rows)
uploaded = 0

print(f"📤 Uploading {total:,} rows in batches of {BATCH}...")

for i in range(0, total, BATCH):
    batch = rows[i : i + BATCH]
    try:
        result = sb.table("hexagon_cells").upsert(batch, on_conflict="h3_id").execute()
        uploaded += len(batch)
        pct = uploaded / total * 100
        print(f"   ✅ {uploaded:,}/{total:,} ({pct:.0f}%)")
    except Exception as e:
        print(f"   ❌ Batch {i//BATCH+1} failed: {e}")
        sys.exit(1)

print(f"\n🎉 Upload complete! {uploaded:,} rows in hexagon_cells table.")

# ── Seed prediction_logs with initial run ─────────────────────
high_count = int((df["risk_level"] == "High").sum())
max_score  = float(df["hazard_score"].max())

sb.table("prediction_logs").insert({
    "trigger": "initial_upload",
    "high_alert_count": high_count,
    "max_score": max_score,
    "notes": "Initial data seeded from high_risk_zones.csv",
}).execute()

print(f"📋 Logged initial run: {high_count} High-Alert cells, max score {max_score:.3f}")
print("✅ Phase 4 upload done!")
