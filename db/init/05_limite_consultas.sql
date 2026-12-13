-- =====================================================================
-- GeoZeladoria - Limite municipal, restrições de integridade espaciais
-- e visões das consultas C6 a C10 (Integrante 3)
-- Executado depois de 04_dados_reais.sql (ordem alfabética do initdb).
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- LIMITE_MUNICIPIO: geo-objeto polígono derivado dos setores censitários
-- Operação espacial de transformação (OMT-G): união (ST_Union) dos
-- 122 setores do IBGE 2022, que juntos cobrem todo o município.
-- ---------------------------------------------------------------------
CREATE TABLE limite_municipio (
    id        SERIAL PRIMARY KEY,
    nome      VARCHAR(100) NOT NULL,
    cod_ibge  CHAR(7)      NOT NULL UNIQUE,
    geom      geometry(MultiPolygon, 4326) NOT NULL,
    CONSTRAINT ck_limite_valido CHECK (ST_IsValid(geom))
);
CREATE INDEX idx_limite_geom ON limite_municipio USING GIST (geom);

INSERT INTO limite_municipio (nome, cod_ibge, geom)
SELECT 'João Monlevade', '3136207', ST_Multi(ST_Union(geom))
  FROM bairro;

-- ---------------------------------------------------------------------
-- Restrições de integridade espaciais (aula 9):
-- polígonos válidos (sem auto-interseção, anéis fechados)
-- ---------------------------------------------------------------------
ALTER TABLE bairro     ADD CONSTRAINT ck_bairro_valido     CHECK (ST_IsValid(geom));
ALTER TABLE area_risco ADD CONSTRAINT ck_area_risco_valida CHECK (ST_IsValid(geom));

-- Os dados de exemplo (fictícios) do 03_seed.sql foram gerados antes da
-- carga dos setores reais; os pontos que caíram fora do município são
-- removidos para que a restrição abaixo valha para toda a tabela.
DELETE FROM ocorrencia o
 WHERE NOT EXISTS (SELECT 1 FROM limite_municipio l WHERE ST_Within(o.geom, l.geom));

-- Ocorrência "está contida em" Município: toda ocorrência deve estar
-- DENTRO do limite municipal (ST_Within). Vale para cadastro e edição.
CREATE OR REPLACE FUNCTION fn_ocorrencia_valida_limite()
RETURNS TRIGGER AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM limite_municipio l WHERE ST_Within(NEW.geom, l.geom)) THEN
        RAISE EXCEPTION 'Ocorrência fora do limite do município (ST_Within falso)'
              USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- O nome começa com "tg_a" para disparar antes dos outros gatilhos.
CREATE TRIGGER tg_a_ocorrencia_valida_limite
BEFORE INSERT OR UPDATE OF geom ON ocorrencia
FOR EACH ROW EXECUTE FUNCTION fn_ocorrencia_valida_limite();

-- Unidade de atendimento também precisa estar dentro do município.
CREATE OR REPLACE FUNCTION fn_unidade_valida_limite()
RETURNS TRIGGER AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM limite_municipio l WHERE ST_Within(NEW.geom, l.geom)) THEN
        RAISE EXCEPTION 'Unidade fora do limite do município (ST_Within falso)'
              USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_a_unidade_valida_limite
BEFORE INSERT OR UPDATE OF geom ON unidade_atendimento
FOR EACH ROW EXECUTE FUNCTION fn_unidade_valida_limite();

-- ---------------------------------------------------------------------
-- C8 - Ranking de bairros (setores) por pendências e prazo vencido.
-- Relacionamento resolvido pela geometria (ST_Covers), sem usar bairro_id.
-- Uma ocorrência está vencida quando não foi resolvida e já passou
-- o prazo da sua categoria (categoria.prazo_dias).
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_ranking_bairros AS
SELECT b.id,
       b.nome,
       COUNT(o.id) FILTER (WHERE o.status <> 'resolvida')                          AS pendentes,
       COUNT(o.id) FILTER (WHERE o.status <> 'resolvida'
                             AND o.data_registro + c.prazo_dias * INTERVAL '1 day' < now()) AS vencidas,
       COUNT(o.id)                                                                  AS total,
       ROUND((ST_Area(ST_Transform(b.geom, 31983)) / 1e6)::numeric, 3)              AS area_km2,
       b.geom
  FROM bairro b
  LEFT JOIN ocorrencia o ON ST_Covers(b.geom, o.geom)
  LEFT JOIN categoria  c ON c.id = o.categoria_id
 GROUP BY b.id;

-- ---------------------------------------------------------------------
-- C10 - Distância de cada ocorrência até a área de risco mais próxima.
-- KNN (<->) escolhe a área; ST_Distance em geography mede em metros.
-- Distância 0 = a ocorrência está dentro da área de risco.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_ocorrencia_risco AS
SELECT o.id,
       o.descricao,
       o.status,
       c.nome AS categoria,
       c.cor,
       r.id        AS area_risco_id,
       r.descricao AS area_risco,
       r.nivel,
       ROUND(ST_Distance(o.geom::geography, r.geom::geography)::numeric, 1) AS distancia_m,
       o.geom
  FROM ocorrencia o
  JOIN categoria c ON c.id = o.categoria_id
  CROSS JOIN LATERAL (
        SELECT ar.id, ar.descricao, ar.nivel, ar.geom
          FROM area_risco ar
         ORDER BY ar.geom <-> o.geom
         LIMIT 1
  ) r;

COMMIT;
