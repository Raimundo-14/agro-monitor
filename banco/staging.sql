ssh root@187.77.61.48 "docker exec -i agro-postgres psql -U postgres -d agro << 'SQL'
CREATE TABLE IF NOT EXISTS staging_clima (
    id          SERIAL PRIMARY KEY,
    ponto_id    TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS staging_defensivos (
    id          SERIAL PRIMARY KEY,
    cultura     TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS staging_solo (
    id          SERIAL PRIMARY KEY,
    ponto_id    TEXT NOT NULL,
    coletado_em TIMESTAMP DEFAULT NOW(),
    raw_data    JSONB NOT NULL,
    processado  BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_staging_clima_proc   ON staging_clima       (processado) WHERE processado = FALSE;
CREATE INDEX IF NOT EXISTS idx_staging_def_proc     ON staging_defensivos  (processado) WHERE processado = FALSE;
CREATE INDEX IF NOT EXISTS idx_staging_solo_proc    ON staging_solo        (processado) WHERE processado = FALSE;

GRANT SELECT, INSERT, UPDATE, DELETE ON staging_clima, staging_defensivos, staging_solo TO agro_app;
GRANT USAGE, SELECT ON SEQUENCE staging_clima_id_seq, staging_defensivos_id_seq, staging_solo_id_seq TO agro_app;

CREATE OR REPLACE FUNCTION limpar_staging() RETURNS void AS \$\$
BEGIN
    DELETE FROM staging_clima        WHERE coletado_em < NOW() - INTERVAL '2 days';
    DELETE FROM staging_defensivos   WHERE coletado_em < NOW() - INTERVAL '2 days';
    DELETE FROM staging_solo         WHERE coletado_em < NOW() - INTERVAL '2 days';
END;
\$\$ LANGUAGE plpgsql;

GRANT EXECUTE ON FUNCTION limpar_staging() TO agro_app;
SQL"
