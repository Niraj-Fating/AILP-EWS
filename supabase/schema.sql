-- ============================================================
-- Landslide AI Early Warning System — Supabase Schema
-- Run this in Supabase SQL Editor (Dashboard → SQL Editor)
-- ============================================================

-- Enable PostGIS extension for spatial queries
CREATE EXTENSION IF NOT EXISTS postgis;

-- ────────────────────────────────────────────────────────────
-- TABLE 1: hexagon_cells
-- Stores all 6,131 scored H3 hexagonal cells
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS hexagon_cells (
    id              BIGSERIAL PRIMARY KEY,
    h3_id           TEXT NOT NULL UNIQUE,
    lat             DOUBLE PRECISION NOT NULL,
    lon             DOUBLE PRECISION NOT NULL,
    geom            GEOMETRY(Point, 4326),          -- PostGIS point for spatial queries
    hazard_score    DOUBLE PRECISION NOT NULL,
    risk_level      TEXT NOT NULL,                  -- 'High' | 'Moderate' | 'Low'
    elev_mean       DOUBLE PRECISION,
    slope_max       DOUBLE PRECISION,
    clay_pct        DOUBLE PRECISION,
    api_index       DOUBLE PRECISION,
    dist_to_train_km DOUBLE PRECISION,
    scored_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- Index for fast spatial queries
CREATE INDEX IF NOT EXISTS idx_hexcells_geom ON hexagon_cells USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_hexcells_risk ON hexagon_cells (risk_level);
CREATE INDEX IF NOT EXISTS idx_hexcells_score ON hexagon_cells (hazard_score DESC);

-- Auto-populate geom from lat/lon on insert
CREATE OR REPLACE FUNCTION set_hexcell_geom()
RETURNS TRIGGER AS $$
BEGIN
    NEW.geom = ST_SetSRID(ST_MakePoint(NEW.lon, NEW.lat), 4326);
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_hexcell_geom
    BEFORE INSERT OR UPDATE ON hexagon_cells
    FOR EACH ROW EXECUTE FUNCTION set_hexcell_geom();

-- ────────────────────────────────────────────────────────────
-- TABLE 2: alert_subscriptions
-- Users who subscribe to landslide alerts for a region
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS alert_subscriptions (
    id              BIGSERIAL PRIMARY KEY,
    telegram_chat_id TEXT NOT NULL,
    name            TEXT,
    min_score       DOUBLE PRECISION DEFAULT 0.75,  -- alert threshold
    bbox_north      DOUBLE PRECISION,               -- optional region filter
    bbox_south      DOUBLE PRECISION,
    bbox_east       DOUBLE PRECISION,
    bbox_west       DOUBLE PRECISION,
    is_active       BOOLEAN DEFAULT TRUE,
    subscribed_at   TIMESTAMPTZ DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_subscriptions_chat ON alert_subscriptions (telegram_chat_id);

-- ────────────────────────────────────────────────────────────
-- TABLE 3: prediction_logs
-- Daily/event-triggered prediction run history
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS prediction_logs (
    id              BIGSERIAL PRIMARY KEY,
    run_at          TIMESTAMPTZ DEFAULT NOW(),
    trigger         TEXT DEFAULT 'cron',            -- 'cron' | 'manual' | 'rain_event'
    r24_mm          DOUBLE PRECISION,               -- rainfall at run time
    api_value       DOUBLE PRECISION,               -- antecedent precip index
    high_alert_count INTEGER,                       -- cells above youden threshold
    max_score       DOUBLE PRECISION,
    alert_sent      BOOLEAN DEFAULT FALSE,
    alert_sent_at   TIMESTAMPTZ,
    notes           TEXT
);

-- ────────────────────────────────────────────────────────────
-- TABLE 4: rainfall_cache
-- Caches Open-Meteo API rainfall readings
-- ────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS rainfall_cache (
    id              BIGSERIAL PRIMARY KEY,
    fetched_at      TIMESTAMPTZ DEFAULT NOW(),
    station_lat     DOUBLE PRECISION,
    station_lon     DOUBLE PRECISION,
    r24_mm          DOUBLE PRECISION,
    r72_mm          DOUBLE PRECISION,
    api_index       DOUBLE PRECISION,
    source          TEXT DEFAULT 'open-meteo'
);

-- ────────────────────────────────────────────────────────────
-- ROW LEVEL SECURITY (RLS)
-- Public read for hexagon_cells; write only via service role
-- ────────────────────────────────────────────────────────────
ALTER TABLE hexagon_cells ENABLE ROW LEVEL SECURITY;
ALTER TABLE prediction_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE alert_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE rainfall_cache ENABLE ROW LEVEL SECURITY;

-- Allow public (anon) to read hexagon cells and logs
CREATE POLICY "Public read hexagon_cells"
    ON hexagon_cells FOR SELECT USING (TRUE);

CREATE POLICY "Public read prediction_logs"
    ON prediction_logs FOR SELECT USING (TRUE);

-- Service role (backend) can do everything
CREATE POLICY "Service full access hexagon_cells"
    ON hexagon_cells FOR ALL USING (auth.role() = 'service_role');

CREATE POLICY "Service full access prediction_logs"
    ON prediction_logs FOR ALL USING (auth.role() = 'service_role');

CREATE POLICY "Service full access subscriptions"
    ON alert_subscriptions FOR ALL USING (auth.role() = 'service_role');

CREATE POLICY "Service full access rainfall_cache"
    ON rainfall_cache FOR ALL USING (auth.role() = 'service_role');

-- ────────────────────────────────────────────────────────────
-- HELPER VIEW: high_risk_live
-- Quick view of all High-Alert cells
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW high_risk_live AS
SELECT
    h3_id, lat, lon, hazard_score, risk_level,
    elev_mean, slope_max, clay_pct, api_index,
    updated_at
FROM hexagon_cells
WHERE risk_level = 'High'
ORDER BY hazard_score DESC;
