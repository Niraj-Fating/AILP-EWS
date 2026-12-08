# 🏔️ AI-Based Landslide Prediction and Early Warning System (AILP-EWS)

**Physics-Informed ML for Landslide Hazard Mapping in Uttarakhand & Himachal Pradesh, India**

[![Daily Alert](https://github.com/Niraj-Fating/AILP-EWS/actions/workflows/daily_alert.yml/badge.svg)](https://github.com/Niraj-Fating/AILP-EWS/actions/workflows/daily_alert.yml)
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://YOUR_APP.streamlit.app)

**Author(s):** Niraj J. Fating, Aryan K. Bighane, Levin D. Raut, Neha J. Satao
**Guide:** Dr. Sachin U. Balvir (Assistant Professor) | **Co-Guide:** Sanjay M. Apturkar (Associate Scientist, MRSAC, Nagpur)
**Affiliation:** Department of Computer Science and Business Systems, St. Vincent Pallotti College of Engineering and Technology, Nagpur
**Date:** December 2026

---

## 🌐 Live Dashboard

👉 **[Open Streamlit App](https://YOUR_APP.streamlit.app)**

---

## 📊 Key Results

| Metric | Value |
|--------|-------|
| Selected Model | XGBoost (physics-informed) |
| Validation | 10 km spatial-block cross-validation |
| ROC-AUC | **0.802** |
| F1-Score / Precision / Recall | 0.680 / 0.704 / 0.657 |
| H3 Cells (Resolution 8) | 161,366 |
| Labelled Samples | 268 (134 landslide + 134 non-landslide) |
| Physics Hard Mask | Max slope < 15° → hazard = 0 |
| Mask Effect | Removed all 59 flat-terrain false positives, retained 94.8% of true positives |
| Alert Threshold | Hazard score ≥ 0.80 |

---

## Abstract

Rainfall-induced landslides are among the most destructive geological hazards and demand fast, locally relevant warnings. Conventional monitoring relies on costly physical sensor networks, and geospatial data is often scattered across ad hoc local databases. AILP-EWS is a zero-cost, geo-anchored early warning framework built entirely on remote sensing and open data instead of ground instrumentation.

The pipeline standardises Sentinel-1 SAR, SoilGrids soil properties and SRTM elevation data from Google Earth Engine onto a uniform H3 (Resolution 8) grid of 161,366 hexagonal cells over the Uttarakhand–Himachal Pradesh Himalaya. To avoid spatial leakage, models are validated with spatial-block cross-validation. An XGBoost model estimates a static susceptibility baseline, which is dynamically scaled by the Antecedent Precipitation Index (API) and bounded by a physics-informed slope mask that removes physically implausible flat-terrain predictions.

On a class-balanced set of 268 historical landslide cells, XGBoost achieved a ROC-AUC of 0.802, F1-score of 0.680, precision of 0.704 and recall of 0.657. The 15° slope mask removed all 59 flat-terrain false positives while retaining 94.8% of true positives. Predictions are explained with SHAP and delivered through a Streamlit dashboard and a Telegram bot, giving a transparent, reproducible, near-real-time warning system accessible to non-expert users.

---

## Introduction

Landslides are a persistent hazard in hilly regions, and in monsoon-dominated areas like the Indian Himalaya, intense or prolonged rainfall saturates soil, raises pore-water pressure and triggers shallow failures. A useful warning system must answer two questions: **where** is a landslide likely, and **when** do current conditions become dangerous?

Traditional early warning needs field surveys, dense rain-gauge networks and in-situ geotechnical sensors, which are expensive and hard to deploy across rugged terrain. Data-driven susceptibility maps are cheap but static, ignoring the rainfall trigger. For the Uttarakhand–Himachal region, there was no fine-grained (below 1 km²), explainable and reproducible pipeline turning a susceptibility model into a live, thresholded monitoring system at zero infrastructure cost.

**Objectives**
1. Build a leakage-free, class-balanced dataset of 134 landslide and 134 non-landslide cells.
2. Engineer terrain, soil, radar and rainfall features, and compare SVM, Random Forest and XGBoost under 10 km spatial-block cross-validation.
3. Deliver explainable, low-cost warnings using SHAP, a 15° slope rule, an API rainfall trigger and automated Telegram alerts on free-tier services only.

---

## Literature Review

- **Physically based models** (e.g., TRIGRS, SINMAP) convert rainfall into pore pressure and factor-of-safety grids. They are geotechnically sound but need costly field data and dense gauges.
- **Statistical models** (Statistical Index, Information Value) are simple and data-light but static, with weak handling of non-linear interactions.
- **Machine-learning and hybrid models** (RF, SVM, ensembles) capture non-linear relationships and often reach high AUC, but many are opaque and rely on random cross-validation that can inflate results.
- **Explainable and physics-informed approaches** (SHAP, InSAR constraints, probabilistic physical models) improve trust but are rarely coupled with a live rainfall trigger.
- **Rainfall-based and low-cost monitoring** works well with dense gauge networks and LiDAR, which are hard to replicate in developing regions. Sentinel-1 radar and Google Earth Engine make low-cost, cloud-independent monitoring practical.

**Research gap:** the absence of a zero-cost, spatially validated and SHAP-explainable pipeline that combines static susceptibility with a dynamic rainfall trigger for the Himalayan region.

---

## Methodology

Terrain (SRTM), soil (SoilGrids) and radar (Sentinel-1) layers are pulled from Google Earth Engine and resampled onto H3 resolution-8 hexagons. A leakage-free dataset is built from the NASA Global Landslide Catalog with a 500 m exclusion buffer for negatives. Models are trained with 10 km spatial-block cross-validation, and XGBoost produces a static susceptibility score. Daily rainfall (24/48/72 h) from Open-Meteo gives the Antecedent Precipitation Index: `API = R0 + 0.85·R1 + 0.85²·R2`. The hazard score is `Susceptibility × (API / Regional Threshold)`, forced to zero where maximum slope is below 15°. Cells scoring ≥ 0.80 get SHAP explanations and Telegram alerts.

---

## Implementation

| Component | Technology |
|---|---|
| Language | Python 3.13 |
| Geospatial data access | Google Earth Engine Python API |
| Spatial indexing | H3 (`h3-py` 4.5.0), resolution 8 |
| Machine learning | XGBoost 3.4.1, scikit-learn (SVM, Random Forest, spatial CV) |
| Explainability | SHAP TreeExplainer |
| Database | Supabase PostgreSQL with PostGIS |
| Automation | GitHub Actions (daily cron, 06:00 UTC) |
| Dashboard | Streamlit |
| Alert delivery | python-telegram-bot (webhook) |

### 📚 Data Sources

| Dataset | Source | Resolution |
|---------|--------|-----------|
| Landslide events | NASA Global Landslide Catalog (2007–2017) | Point |
| Elevation / Slope / Aspect / TRI | SRTM DEM | 30 m |
| Rainfall | ERA5 / GPM via Open-Meteo | Gridded, daily |
| SAR Backscatter | Sentinel-1 VV/VH | 10 m |
| Soil properties | ISRIC SoilGrids (clay, bulk density, depth to bedrock) | 250 m |

**Study area:** approx. 29.5°–32.5° N, 77.0°–81.0° E (Uttarakhand–Himachal Pradesh Himalaya).

### 🗂️ Project Structure

```
AILP-EWS/
├── app.py                          # Streamlit dashboard (6 tabs)
├── LandSlide_Fianal.ipynb          # Full ML notebook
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
    ├── FINAL_SUBMISSION/           # Final deliverables
    └── *.png                       # Pre-rendered charts
```

### 🚀 Quick Start (Local)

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

### ⚙️ Supabase Setup

```bash
# 1. Run schema in Supabase SQL Editor
# (copy-paste contents of supabase/schema.sql)

# 2. Upload data
python supabase/upload_data.py
```

### 📱 Telegram Alerts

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

## Results and Discussion

**Model comparison (10 km spatial-block cross-validation, 268 labelled cells)**

| Model | Precision | Recall | F1-Score | ROC-AUC |
|---|---|---|---|---|
| SVM (Baseline) | 0.752 | 0.612 | 0.675 | 0.787 |
| Random Forest | 0.787 | 0.634 | 0.702 | 0.816 |
| **XGBoost (selected)** | 0.704 | **0.657** | 0.680 | 0.802 |

- XGBoost was selected for the best recall (a missed landslide costs more than a false alarm) and for exact tree-based SHAP values. Random Forest is marginally better on three of four metrics; with only 268 samples, differences of a few hundredths are within expected variability.
- Scores are lower than many published studies because strict spatial-block validation removes the optimistic bias of random cross-validation, so they reflect true geographic generalisation.
- **Physics-informed slope mask (15°):** removed all 59 flat-terrain false positives and retained 94.8% of true positives.
- **Explainability:** every flagged cell carries its top SHAP driver (e.g., steep slope, low clay content) in both the dashboard and the Telegram alert.
- **Operational efficiency:** because everything is indexed to H3 cells, the daily job needs only vector updates on pre-computed susceptibility, which fits within free-tier limits.

### Screenshots

<!-- Replace the paths below with your own images (e.g., put them in an images/ folder) -->

![Streamlit Hazard Map](images/dashboard.png)
![SHAP Explanation](images/shap.png)
![Telegram Alert](images/telegram.png)

---

## Limitations

- Sentinel-1 climatology is a static wetness proxy and cannot capture sub-surface saturation decoupled from rainfall.
- The mask uses maximum cell slope, so a flat hexagon containing a single micro-cliff can pass through (a deliberate safety-first trade-off).
- Static soil attributes are assumed constant over the study period.
- The labelled set is small (268 cells) because of the strict 500 m leakage buffer.
- Validated only for the Uttarakhand–Himachal AOI and rainfall-triggered shallow landslides; transferability to other regions is untested.
- The dynamic (API) component has not yet been validated against operational events with warning lead-time analysis.
- Depends on internet access, third-party services and free-tier quotas.

---

## Future Scope

- Graph Neural Networks to model relationships between neighbouring slopes and drainage.
- Federated learning so municipalities can train collaboratively without pooling inventories.
- IoT soil-moisture sensors or time-series InSAR for live saturation information.
- LiDAR or drone-based terrain models for a finer slope mask.
- CMIP6 climate projections for long-term planning.
- Real-time operational validation (false-alarm ratio, missed-event rate, lead time) and uncertainty communication.
- Multi-level warnings (low, moderate, high, critical) and more channels (SMS, e-mail, mobile app, local languages).
- Larger inventories, exposure and vulnerability layers to move from hazard to risk.

---

## Conclusion

AILP-EWS shows that a regional landslide warning workflow can be built and run with no hardware or data costs. The project contributes (1) a leakage-free spatial discretisation and validation framework using H3 indexing and spatial-block cross-validation, (2) a physics-informed explainable fusion of an XGBoost susceptibility model, an API rainfall trigger, a slope mask and SHAP explanations, and (3) a serverless operational pipeline delivering alerts through a dashboard and Telegram bot. It is intended as a reproducible regional screening template, not a replacement for site-specific geotechnical investigation.

---

## 👨‍🎓 Academic Context

Final-year B.Tech (Computer Science and Business Systems) major project, St. Vincent Pallotti College of Engineering and Technology, Nagpur, Academic Year 2026–27. Presented at the National Conference IFGSCET-2026.

---

## References

[1] C. Ye, H. Wu, T. Oguchi, Y. Tang, X. Pei, and Y. Wu, "Physically based and data-driven models for landslide susceptibility assessment: Principles, applications, and challenges," *Remote Sensing*, vol. 17, no. 13, 2280, 2025.

[2] NASA, "NASA Global Landslide Catalog." [Online]. Available: https://landslides.nasa.gov

[3] H. W. M. Li, F. L. C. Lo, T. K. C. Wong, and R. W. M. Cheung, "Machine learning-powered rainfall-based landslide predictions in Hong Kong: An exploratory study," *Applied Sciences*, vol. 12, no. 12, 6017, 2022.

[4] M. Ciurleo, S. Ferlisi, V. Foresta, M. C. Mandaglio, and N. Moraci, "Landslide susceptibility analysis by applying TRIGRS to a reliable geotechnical slope model," *Geosciences*, vol. 12, no. 1, 18, 2021.

[5] L. Feng et al., "Comparative analysis of machine learning methods and a physical model for shallow landslide risk modeling," *Sustainability*, vol. 15, no. 1, 6, 2023.

[6] Z. Tang, S. Qiu, H. Xia, D. Lin, and M. Bai, "Comparative performance of machine learning models for landslide susceptibility assessment: Impact of sampling strategies in highway buffer zone," *Applied Sciences*, vol. 15, no. 15, 8416, 2025.

[7] S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 30, pp. 4765–4774, 2017.

[8] T. Chen and C. Guestrin, "XGBoost: A scalable tree boosting system," in *Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining*, pp. 785–794, 2016.

[9] N. Gorelick et al., "Google Earth Engine: Planetary-scale geospatial analysis for everyone," *Remote Sensing of Environment*, vol. 202, pp. 18–27, 2017.

[10] F. Pedregosa et al., "Scikit-learn: Machine learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011.

[11] ISRIC – World Soil Information, "SoilGrids." [Online]. Available: https://soilgrids.org

[12] Open-Meteo, "Historical Weather API." [Online]. Available: https://open-meteo.com
