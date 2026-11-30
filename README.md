# 🏔️ Landslide AI Early Warning System

**Physics-Informed ML for Landslide Hazard Mapping in Uttarakhand & Himachal Pradesh, India**

[![Daily Alert](https://github.com/Niraj-Fating/AILP-EWS/actions/workflows/daily_alert.yml/badge.svg)](https://github.com/Niraj-Fating/AILP-EWS/actions/workflows/daily_alert.yml)
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://YOUR_APP.streamlit.app)

---

## 🌐 Live Dashboard
👉 **[Open Streamlit App](https://YOUR_APP.streamlit.app)**

---

## 📊 Key Results

| Metric | Value |
|--------|-------|
| Best Model | XGBoost Full Feature Set |
| Spatial CV ROC-AUC | **0.875** |
| H3 Cells Scored | 6,131 (~4,476 km²) |
| High-Alert Zones | 1,327 cells |
| Physics Hard Mask | Slope ≥ 15° |
| Cross-Region Test | Sikkim 2024 ✅ |

**Top SHAP Feature:** `dist_road_km` (0.159) → Reporting bias addressed by No-Road ablation (retains >85% AUC)

---

## 🗂️ Project Structure

```
landslide-ai/
├── app.py                          # Streamlit dashboard (6 tabs)
├── LandSlide_Fianal.ipynb          # Full ML notebook (111 cells)
├── requirements.txt
├── .env.example                    # Credentials template
├── supabase/
│   ├── schema.sql                  # PostgreSQL + PostGIS schema
│   └── upload_data.py              # Seed hexagon_cells table
├── alerts/
│   └── telegram_bot.py             # Telegram alert bot
├── .github/workflows/
│   └── daily_alert.yml             # GitHub Actions cron (06:00 UTC)
├── .streamlit/
│   └── config.toml                 # Dark theme config
└── outputs/
    ├── streamlit_app/              # CSV files for the dashboard
    ├── FINAL_SUBMISSION/           # Final deliverables ZIP
    └── *.png                       # Pre-rendered charts
```

---

## 🚀 Quick Start (Local)

```bash
# 1. Clone
git clone https://github.com/Niraj-Fating/AILP-EWS.git
cd AILP-EWS

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure credentials (optional — app works without Supabase)
cp .env.example .env
# Edit .env with your Supabase URL, keys, Telegram token

# 4. Run dashboard
streamlit run app.py
```

---

## ⚙️ Phase 4 — Supabase Setup

```bash
# 1. Run schema in Supabase SQL Editor
# (copy-paste contents of supabase/schema.sql)

# 2. Upload data
python supabase/upload_data.py
```

## 📱 Phase 5 — Telegram Alerts

```bash
# Test the bot locally
python alerts/telegram_bot.py
```

**GitHub Secrets required** (Settings → Secrets → Actions):
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`

---

## 📚 Data Sources

| Dataset | Source | Resolution |
|---------|--------|-----------|
| Landslide events | NASA GLC (2007–2017) | Point |
| Elevation / Slope | SRTM 30m | 30m |
| Rainfall | ERA5 / Open-Meteo | 0.25° |
| SAR Backscatter | Sentinel-1 VV | 10m |
| Soil properties | SoilGrids 250m | 250m |
| Faults | GEM Active Faults | Vector |
| Land cover (dNDVI) | Sentinel-2 | 10m |

---

## 👨‍🎓 Academic Context

University final-year project. The reporting-bias ablation (No-Road feature set) is the key academic contribution — proving terrain physics (slope, elevation, soil) drive prediction even without road-proximity signals.

**Citation:** NASA GLC Catalog | SRTM | ERA5-Land | SoilGrids v2 | GEM Active Faults DB
