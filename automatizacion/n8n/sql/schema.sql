-- Tabla de cada corrida diaria del workflow n8n.
-- El ozono guardado es superficial (µg/m³, CAMS), no la columna total en DU.

CREATE TABLE IF NOT EXISTS corridas_clima_jujuy (
    id                      bigserial PRIMARY KEY,
    ejecutado_en            timestamptz NOT NULL DEFAULT now(),
    fecha_objetivo          date NOT NULL,
    lat                     double precision NOT NULL,
    lon                     double precision NOT NULL,
    tmax_c                  numeric(5, 2),
    tmin_c                  numeric(5, 2),
    lluvia_12h_max_mm       numeric(6, 2),
    lluvia_24h_mm           numeric(6, 2),
    uv_max                  numeric(5, 2),
    ozono_sup_max_ugm3      numeric(7, 2),
    alerta_calor            boolean NOT NULL,
    alerta_lluvia           boolean NOT NULL,
    alerta_uv               boolean NOT NULL,
    alerta_ozono            boolean NOT NULL,
    hay_alerta              boolean NOT NULL,
    motivos                 text,
    fuente_meteo            text NOT NULL,
    fuente_aire             text NOT NULL,
    enviar_alertas          boolean NOT NULL DEFAULT false,
    payload                 jsonb
);

CREATE INDEX IF NOT EXISTS corridas_clima_jujuy_fecha_idx
    ON corridas_clima_jujuy (fecha_objetivo DESC, ejecutado_en DESC);

CREATE INDEX IF NOT EXISTS corridas_clima_jujuy_alerta_idx
    ON corridas_clima_jujuy (hay_alerta, ejecutado_en DESC);

COMMENT ON TABLE corridas_clima_jujuy IS
    'Una fila por ejecución del workflow diario de calor, lluvia, UV y ozono en Jujuy.';
COMMENT ON COLUMN corridas_clima_jujuy.ozono_sup_max_ugm3 IS
    'Ozono a nivel del suelo (CAMS vía Open-Meteo). No es columna total en DU.';
COMMENT ON COLUMN corridas_clima_jujuy.enviar_alertas IS
    'Si era false, la corrida se guardó pero no se intentó Telegram ni email.';

-- En local, n8n entra con el usuario no root creado por init-data.sh.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'n8n_user') THEN
        GRANT SELECT, INSERT ON corridas_clima_jujuy TO n8n_user;
        GRANT USAGE, SELECT ON SEQUENCE corridas_clima_jujuy_id_seq TO n8n_user;
    END IF;
END
$$;
