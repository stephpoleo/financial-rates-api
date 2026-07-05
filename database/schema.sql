-- Financial Rates API - Schema de Base de Datos
-- Ejecutar: psql -U postgres -d financial_rates -f database/schema.sql

-- Tabla para CETES
CREATE TABLE IF NOT EXISTS cetes (
    id SERIAL PRIMARY KEY,
    plazo INTEGER NOT NULL,  -- 28, 91, 182, 364 días
    tasa DECIMAL(5,2) NOT NULL,
    fecha_subasta DATE NOT NULL,
    fecha_vencimiento DATE,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(plazo, fecha_subasta)
);

-- Tabla para SOFIPOs
CREATE TABLE IF NOT EXISTS sofipos (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(200) NOT NULL,
    gat_nominal DECIMAL(5,2),
    gat_real DECIMAL(5,2),
    fecha_actualizacion DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(nombre, fecha_actualizacion)
);

-- Tabla para rendimientos por plazo de SOFIPOs
CREATE TABLE IF NOT EXISTS sofipo_plazos (
    id SERIAL PRIMARY KEY,
    sofipo_id INTEGER REFERENCES sofipos(id) ON DELETE CASCADE,
    plazo INTEGER NOT NULL,  -- días
    tasa DECIMAL(5,2) NOT NULL,
    fecha_actualizacion DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(sofipo_id, plazo, fecha_actualizacion)
);

-- Tabla para tipo de cambio USD/MXN (serie FIX de Banxico)
CREATE TABLE IF NOT EXISTS tipo_cambio (
    id SERIAL PRIMARY KEY,
    valor DECIMAL(10,4) NOT NULL,
    fecha DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(fecha)
);

-- Tabla para inflación (UDI e INPC de Banxico)
CREATE TABLE IF NOT EXISTS inflacion (
    id SERIAL PRIMARY KEY,
    udi DECIMAL(10,6),
    inpc DECIMAL(10,4),
    fecha DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(fecha)
);

-- Tabla para Fondos/ETFs
CREATE TABLE IF NOT EXISTS fondos_etfs (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(20) NOT NULL,
    nombre VARCHAR(200),
    tipo VARCHAR(50),  -- 'ETF', 'MUTUAL_FUND', etc.
    mercado VARCHAR(50),  -- 'US', 'MX', 'EU', etc.
    precio_actual DECIMAL(10,2),
    rendimiento_anual DECIMAL(5,2),
    rendimiento_ytd DECIMAL(5,2),
    fecha_actualizacion DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(ticker, fecha_actualizacion)
);

-- Índices para optimizar consultas
CREATE INDEX IF NOT EXISTS idx_cetes_fecha ON cetes(fecha_subasta DESC);
CREATE INDEX IF NOT EXISTS idx_cetes_plazo ON cetes(plazo);
CREATE INDEX IF NOT EXISTS idx_sofipos_fecha ON sofipos(fecha_actualizacion DESC);
CREATE INDEX IF NOT EXISTS idx_sofipo_plazos_sofipo ON sofipo_plazos(sofipo_id);
CREATE INDEX IF NOT EXISTS idx_fondos_ticker ON fondos_etfs(ticker);
CREATE INDEX IF NOT EXISTS idx_fondos_fecha ON fondos_etfs(fecha_actualizacion DESC);
CREATE INDEX IF NOT EXISTS idx_fondos_tipo ON fondos_etfs(tipo);
CREATE INDEX IF NOT EXISTS idx_fondos_mercado ON fondos_etfs(mercado);
CREATE INDEX IF NOT EXISTS idx_tipo_cambio_fecha ON tipo_cambio(fecha DESC);
CREATE INDEX IF NOT EXISTS idx_inflacion_fecha ON inflacion(fecha DESC);

-- Migración para bases de datos ya existentes (creadas antes de este cambio):
-- 1. Limpiar duplicados en sofipos, dejando solo el registro más reciente por nombre+fecha:
--    DELETE FROM sofipos a USING sofipos b
--      WHERE a.id < b.id AND a.nombre = b.nombre AND a.fecha_actualizacion = b.fecha_actualizacion;
-- 2. Aplicar los constraints nuevos:
--    ALTER TABLE sofipos ADD CONSTRAINT sofipos_nombre_fecha_key UNIQUE (nombre, fecha_actualizacion);
--    ALTER TABLE sofipo_plazos ADD CONSTRAINT sofipo_plazos_sofipo_plazo_fecha_key UNIQUE (sofipo_id, plazo, fecha_actualizacion);
