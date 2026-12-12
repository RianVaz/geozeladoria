-- =====================================================================
-- GeoZeladoria - Esquema físico do banco de dados geográfico
-- SGBD: PostgreSQL 16 + PostGIS 3.4
-- SRID de armazenamento: 4326 (WGS 84, lat/lon - padrão de mapas web)
-- SRID para medidas (área/distância em metros): 31983 (SIRGAS 2000 / UTM 23S)
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;

-- ---------------------------------------------------------------------
-- Tipos enumerados
-- ---------------------------------------------------------------------
CREATE TYPE status_ocorrencia AS ENUM ('aberta', 'em_andamento', 'resolvida');
CREATE TYPE nivel_risco       AS ENUM ('baixo', 'medio', 'alto');

-- ---------------------------------------------------------------------
-- BAIRRO: divisão territorial do município (polígonos)
-- ---------------------------------------------------------------------
CREATE TABLE bairro (
    id         SERIAL PRIMARY KEY,
    nome       VARCHAR(100) NOT NULL UNIQUE,
    populacao  INTEGER CHECK (populacao IS NULL OR populacao >= 0),
    geom       geometry(MultiPolygon, 4326) NOT NULL
);

-- ---------------------------------------------------------------------
-- CATEGORIA: tipo de problema urbano (dado alfanumérico)
-- ---------------------------------------------------------------------
CREATE TABLE categoria (
    id          SERIAL PRIMARY KEY,
    nome        VARCHAR(60) NOT NULL UNIQUE,
    cor         CHAR(7)     NOT NULL DEFAULT '#3388ff',  -- cor usada no mapa
    prazo_dias  INTEGER     NOT NULL DEFAULT 15 CHECK (prazo_dias > 0)
);

-- ---------------------------------------------------------------------
-- UNIDADE_ATENDIMENTO: órgãos/bases que atendem as ocorrências (pontos)
-- ---------------------------------------------------------------------
CREATE TABLE unidade_atendimento (
    id     SERIAL PRIMARY KEY,
    nome   VARCHAR(120) NOT NULL,
    tipo   VARCHAR(40)  NOT NULL,   -- ex.: Obras, Defesa Civil, Limpeza Urbana
    geom   geometry(Point, 4326) NOT NULL
);

-- ---------------------------------------------------------------------
-- AREA_RISCO: áreas sujeitas a alagamento/deslizamento (polígonos)
-- ---------------------------------------------------------------------
CREATE TABLE area_risco (
    id         SERIAL PRIMARY KEY,
    descricao  VARCHAR(120) NOT NULL,
    tipo       VARCHAR(40)  NOT NULL,   -- alagamento | deslizamento
    nivel      nivel_risco  NOT NULL,
    geom       geometry(MultiPolygon, 4326) NOT NULL
);

-- ---------------------------------------------------------------------
-- OCORRENCIA: problema urbano registrado por um cidadão (pontos)
-- bairro_id é preenchido automaticamente por gatilho espacial
-- ---------------------------------------------------------------------
CREATE TABLE ocorrencia (
    id              SERIAL PRIMARY KEY,
    categoria_id    INTEGER NOT NULL REFERENCES categoria(id),
    bairro_id       INTEGER REFERENCES bairro(id),
    descricao       TEXT    NOT NULL,
    status          status_ocorrencia NOT NULL DEFAULT 'aberta',
    data_registro   TIMESTAMPTZ NOT NULL DEFAULT now(),
    data_resolucao  TIMESTAMPTZ,
    geom            geometry(Point, 4326) NOT NULL,
    CONSTRAINT ck_resolucao CHECK (data_resolucao IS NULL OR data_resolucao >= data_registro)
);

-- ---------------------------------------------------------------------
-- Índices espaciais (R-Tree via GiST) e alfanuméricos
-- ---------------------------------------------------------------------
CREATE INDEX idx_bairro_geom      ON bairro              USING GIST (geom);
CREATE INDEX idx_unidade_geom     ON unidade_atendimento USING GIST (geom);
CREATE INDEX idx_area_risco_geom  ON area_risco          USING GIST (geom);
CREATE INDEX idx_ocorrencia_geom  ON ocorrencia          USING GIST (geom);
-- índice em geography para consultas de raio em metros (ST_DWithin)
CREATE INDEX idx_ocorrencia_geog  ON ocorrencia          USING GIST ((geom::geography));
CREATE INDEX idx_ocorrencia_status    ON ocorrencia (status);
CREATE INDEX idx_ocorrencia_categoria ON ocorrencia (categoria_id);
CREATE INDEX idx_ocorrencia_bairro    ON ocorrencia (bairro_id);

-- ---------------------------------------------------------------------
-- Gatilho: associa a ocorrência ao bairro que a contém (point-in-polygon)
-- ---------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_ocorrencia_define_bairro()
RETURNS TRIGGER AS $$
BEGIN
    SELECT b.id INTO NEW.bairro_id
      FROM bairro b
     WHERE ST_Covers(b.geom, NEW.geom)
     LIMIT 1;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_ocorrencia_define_bairro
BEFORE INSERT OR UPDATE OF geom ON ocorrencia
FOR EACH ROW EXECUTE FUNCTION fn_ocorrencia_define_bairro();

-- Gatilho: registra data de resolução quando o status muda para 'resolvida'
CREATE OR REPLACE FUNCTION fn_ocorrencia_data_resolucao()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'resolvida' AND NEW.data_resolucao IS NULL THEN
        NEW.data_resolucao := now();
    ELSIF NEW.status <> 'resolvida' THEN
        NEW.data_resolucao := NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_ocorrencia_data_resolucao
BEFORE UPDATE OF status ON ocorrencia
FOR EACH ROW EXECUTE FUNCTION fn_ocorrencia_data_resolucao();
