-- Paraguay Import-Kostenkalkulator v3.0
-- Klare Trennung: SQL-Schema, Backend (FastAPI), Frontend (Streamlit)
-- Fachbegriffe nach paraguayischem Steuerrecht (Ley 6380/19, IAS 2)

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

----------------------------------------------------------------------
-- 1. PERSISTENTE BERECHNUNGS-SESSIONS
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS calculations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_name    TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
    language        TEXT NOT NULL DEFAULT 'de',          -- de, en, es
    status          TEXT NOT NULL DEFAULT 'draft'         -- draft, archived
);

----------------------------------------------------------------------
-- 2. TOP-LEVEL EINGABEFELDER (eine pro Calculation)
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS calc_inputs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    calculation_id      INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,

    -- Währung + Wechselkurs (FOB)
    currency_fob        TEXT NOT NULL DEFAULT 'USD',
    exchange_rate_fob   REAL NOT NULL DEFAULT 7000.0,    -- Währung → PYG

    -- Einkaufsmaßeinheit
    purchase_unit       TEXT NOT NULL DEFAULT 'kg',       -- m2, kg, tonnen, litros, unidades

    -- Seguro (Versicherung)
    seguro_percent      REAL NOT NULL DEFAULT 2.0,        -- Prozent auf FOB

    -- Währung + Wechselkurs (Flete)
    currency_flete      TEXT NOT NULL DEFAULT 'USD',
    exchange_rate_flete REAL NOT NULL DEFAULT 7000.0,

    -- Berechnete Werte (werden vom Backend gesetzt)
    fob_currency        REAL NOT NULL DEFAULT 0.0,        -- Summe FOB in Fremdwährung
    fob_gs              REAL NOT NULL DEFAULT 0.0,        -- Summe FOB in Guaraníes
    seguro_currency     REAL NOT NULL DEFAULT 0.0,
    seguro_gs           REAL NOT NULL DEFAULT 0.0,
    cif_currency        REAL NOT NULL DEFAULT 0.0,        -- CIF = FOB + Flete + Seguro
    cif_gs              REAL NOT NULL DEFAULT 0.0,
    total_importacion   REAL NOT NULL DEFAULT 0.0,        -- Summe aller Importkosten
    total_nacional      REAL NOT NULL DEFAULT 0.0,        -- Summe aller nationalen Kosten
    gran_total          REAL NOT NULL DEFAULT 0.0,        -- CIF + Importación + Costo Nacional
    gran_total_per_unit REAL NOT NULL DEFAULT 0.0         -- gran_total / total_units
);

----------------------------------------------------------------------
-- 3. PROVEEDOR (Lieferant) — Einkaufskosten
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS proveedor_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    calculation_id  INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    sort_order      INTEGER NOT NULL DEFAULT 0,

    descripcion     TEXT NOT NULL DEFAULT '',             -- "Produkt 1", "Produkt 2"
    betrag          REAL NOT NULL DEFAULT 0.0,            -- Betrag in Fremdwährung
    aufteilung      TEXT NOT NULL DEFAULT 'wert',         -- wert | maseinheit | cantidad
    impuesto        TEXT NOT NULL DEFAULT 'Exento',       -- Exento | IVA CF | Anticipo IRE | 10%
    cantidad        REAL NOT NULL DEFAULT 1.0,            -- Stückzahl/Menge
    peso_volumen    REAL NOT NULL DEFAULT 0.0,            -- Gewicht (kg) oder Volumen (m3)

    -- Berechnete Felder (Backend)
    betrag_sin_iva  REAL NOT NULL DEFAULT 0.0,            -- Betrag ohne IVA
    costo_gs        REAL NOT NULL DEFAULT 0.0,            -- Kosten in PYG
    iva_gs          REAL NOT NULL DEFAULT 0.0             -- IVA-Anteil in PYG
);

----------------------------------------------------------------------
-- 4. FLETE INTERNACIONAL — Internationale Fracht
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS flete_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    calculation_id  INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    sort_order      INTEGER NOT NULL DEFAULT 0,

    descripcion     TEXT NOT NULL DEFAULT '',             -- "Flete internacional", "Seguro"
    betrag          REAL NOT NULL DEFAULT 0.0,            -- Betrag
    aufteilung      TEXT NOT NULL DEFAULT 'maseinheit',   -- wert | maseinheit | cantidad
    impuesto        TEXT NOT NULL DEFAULT 'Exento',
    cantidad        REAL NOT NULL DEFAULT 1.0,
    peso_volumen    REAL NOT NULL DEFAULT 0.0,

    betrag_sin_iva  REAL NOT NULL DEFAULT 0.0,
    costo_gs        REAL NOT NULL DEFAULT 0.0,
    iva_gs          REAL NOT NULL DEFAULT 0.0
);

----------------------------------------------------------------------
-- 5. IMPORTACIÓN — Zoll- und Einfuhrabgaben
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS importacion_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    calculation_id  INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    sort_order      INTEGER NOT NULL DEFAULT 0,

    descripcion     TEXT NOT NULL DEFAULT '',             -- "Derecho Aduanero", "INDI", etc.
    betrag          REAL NOT NULL DEFAULT 0.0,
    aufteilung      TEXT NOT NULL DEFAULT 'wert',
    impuesto        TEXT NOT NULL DEFAULT 'Exento',       -- Exento | IVA CF | Anticipo IRE | 10%
    cantidad        REAL NOT NULL DEFAULT 1.0,
    peso_volumen    REAL NOT NULL DEFAULT 0.0,

    betrag_sin_iva  REAL NOT NULL DEFAULT 0.0,
    costo_gs        REAL NOT NULL DEFAULT 0.0,
    iva_gs          REAL NOT NULL DEFAULT 0.0
);

----------------------------------------------------------------------
-- 6. COSTO NACIONAL — Nationale Kosten (Flete, Logistik)
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS costo_nacional_items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    calculation_id  INTEGER NOT NULL REFERENCES calculations(id) ON DELETE CASCADE,
    sort_order      INTEGER NOT NULL DEFAULT 0,

    descripcion     TEXT NOT NULL DEFAULT '',             -- "Flete", etc.
    betrag          REAL NOT NULL DEFAULT 0.0,
    aufteilung      TEXT NOT NULL DEFAULT 'masseinheit',
    impuesto        TEXT NOT NULL DEFAULT '10%',
    cantidad        REAL NOT NULL DEFAULT 1.0,
    peso_volumen    REAL NOT NULL DEFAULT 0.0,

    betrag_sin_iva  REAL NOT NULL DEFAULT 0.0,
    costo_gs        REAL NOT NULL DEFAULT 0.0,
    iva_gs          REAL NOT NULL DEFAULT 0.0
);

----------------------------------------------------------------------
-- 7. SETTINGS / KONFIGURATION (Admin-Panel)
----------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS settings (
    key             TEXT PRIMARY KEY,
    value           TEXT NOT NULL,
    updated_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Default-Werte für Importsteuern (paraguayische Sätze)
INSERT OR IGNORE INTO settings (key, value) VALUES
    ('dai_rate_default', '14.0'),              -- Derecho Aduanero in %
    ('indi_rate', '0.5'),                      -- INDI in % (Impuesto Nacional de Importación)
    ('iva_rate', '10.0'),                      -- IVA (Standard 10%)
    ('isc_rate', '1.0'),                       -- Impuesto Selectivo al Consumo
    ('ire_percepcion_rate', '0.4'),            -- Percepción IRE (0.4% Standard)
    ('tasa_portuaria_rate', '0.5'),            -- ca. 0.5% vom CIF
    ('honorarios_despachante_fijo', '150000'), -- Honorarios Despachante fix in PYG
    ('canon_sofia_fijo', '50000'),             -- Canon Informático Sofía fix
    ('visacion_consular_fijo', '30000'),       -- Visación Consular
    ('gastos_estiba_m3', '25000'),             -- Estiba/Desestiba pro m3
    ('fotocopias_fijo', '5000'),               -- Fotocopias
    ('servicio_valoracion_rate', '0.15'),      -- Servicio de Valoración Aduanera (0.15%)
    ('seguro_default_pct', '2.0'),             -- Seguro default
    ('flete_internacional_kg', '3500'),        -- Flete Internac. pro kg (Schätzwert)
    ('flete_nacional_kg', '500');              -- Flete Nacional pro kg (Schätzwert)

----------------------------------------------------------------------
-- 8. INDIZES
----------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_proveedor_calc ON proveedor_items(calculation_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_flete_calc ON flete_items(calculation_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_importacion_calc ON importacion_items(calculation_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_nacional_calc ON costo_nacional_items(calculation_id, sort_order);
CREATE INDEX IF NOT EXISTS idx_calc_updated ON calculations(updated_at DESC);
