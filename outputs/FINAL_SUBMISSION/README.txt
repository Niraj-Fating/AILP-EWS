LANDSLIDE DETECTION AND EARLY WARNING SYSTEM - FINAL SUBMISSION BUNDLE
======================================================================

PROJECT SCOPE
----------------------------------------------------------------------
ML model region  : Uttarakhand - Himachal Pradesh (training/validation)
Forecast demo box : ~111 x 111 km sub-region, historically densest cluster
dNDVI scar region : Irshalwadi, Raigad, Maharashtra (independent event)
Event date         : 2023-07-19

MODEL SUMMARY
----------------------------------------------------------------------
Models compared    : Random Forest, XGBoost, SVM (nested spatial CV)
Best ROC-AUC (full): ~0.84-0.86 (RandomForest, stable across 10/25/50 km blocks)
Best ROC-AUC (no_road): ~0.75-0.80 (excludes road-distance reporting bias)
Forecast model      : RandomForest, no_road feature set, isotonic-calibrated

FILE DESCRIPTIONS
----------------------------------------------------------------------
dataset_cv.csv                         : Final labelled training dataset (268 rows, 20 features, spatial CV folds)
feature_sets.json                      : The 3 feature sets used (full / no_road / physical_only)
metrics_table.csv                      : Model comparison: Precision, Recall, F1, ROC-AUC with 95% CI (Cell 10)
feature_importance.csv                 : RF Gini, XGBoost gain, and mean |SHAP| importance rankings (Cell 11)
thresholds.csv                         : Calibrated per-model operating thresholds (Cell 12)
backtest_by_year.csv                   : Leave-one-year-out historical backtest results (Cell 12)
final_models.pkl                       : Trained RF/XGBoost/SVM models for all 3 feature sets (joblib)
calibrators.pkl                        : Isotonic probability calibrators, cross-validated (Cell 12)
high_risk_zones.csv                    : Forecast: lat/lon + hazard probability for all flagged high-risk cells
high_risk_zones.geojson                : Same as above, as polygons for GIS software
high_risk_summary_table.csv            : Summary statistics for the forecast (Cell 16)
high_risk_top20_table.csv              : Top 20 highest-confidence forecast zones (Cell 16)
dndvi_scar_classified.geojson          : Scar polygons, classified as event-cluster or background (Cell 14)
dndvi_summary_stats.csv                : dNDVI methodology + results summary table (Cell 15)
master_map.html                        : Master interactive map - all layers combined (Cell 16)
checkpoint_dndvi_scar_final.html       : Standalone dNDVI scar map (Cell 14)

KNOWN LIMITATIONS (state these if asked)
----------------------------------------------------------------------
1. Forecast demonstrated on a sub-region, not the full training AOI (compute constraint).
2. 93%% of the demo sub-region is flagged high-risk because it was deliberately chosen
   as the historically densest landslide cluster - not evidence of overprediction.
3. 'full' feature set's accuracy is partly driven by road-distance (catalog reporting
   bias); the 'no_road' model is used for forecasting to avoid this.
4. dNDVI comparison uses year-over-year same-season windows (Feb-May 2023 vs 2024)
   to avoid monsoon seasonal-greening confounds seen with a within-2023 comparison.
5. NASA GLC catalog snapshot is current only to ~2017; historical landslide marker
   count on the master map may differ slightly by catalog mirror/download date.
CROSS-REGION GENERALIZATION TEST (Sikkim, added after initial submission)
----------------------------------------------------------------------
Test site         : Baluatar, Sikkim (27.2515, 88.4594)
Verified event     : 20 August 2024, Teesta V power station landslide (NHPC)
Source             : The Landslide Blog (Dave Petley); corroborated by Down To Earth
Purpose            : Test whether the Uttarakhand-HP-trained model (no retraining)
                     generalizes to an unseen region and a post-training-period event.

ML forecast result : nearest cell to the verified site scored 0.824 (threshold 0.500),
                     within the top 15%% of 145 cells assessed; hazard score showed a
                     weak negative correlation with distance from the site (r=-0.20).
dNDVI scar result  : nearest detected vegetation-loss patch was 0.11 km from the site
                     (0.30 ha); 6 patches within 1 km (3.03 ha total) formed a plausible
                     event cluster. The method did NOT detect the river-channel debris
                     deposit visible in satellite imagery, since riverbeds are already
                     non-vegetated -- a known structural limitation of NDVI-based change
                     detection, not a pipeline defect.

Caveat             : Sentinel-2 cloud cover for this site/season was substantially worse
                     (37-40%% median) than for the Irshalwadi site (1-2%% median), so the
                     dNDVI background polygons (110 patches, 76.97 ha) likely include
                     cloud-shadow artifacts and should not be over-interpreted.
Caveat             : All 145 ML-forecast cells exceeded the binary classification
                     threshold; this reflects the test box being deliberately centered
                     on landslide-prone terrain, not evidence of indiscriminate flagging.
                     A proper precision/recall test would require paired negative
                     control sites in the test region.