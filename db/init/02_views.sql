-- =====================================================================
-- Visões com consultas espaciais reutilizadas pela API
-- =====================================================================

-- Estatísticas por bairro: área (km²), total de ocorrências e densidade
CREATE OR REPLACE VIEW vw_bairro_estatisticas AS
SELECT b.id,
       b.nome,
       b.populacao,
       ROUND((ST_Area(ST_Transform(b.geom, 31983)) / 1e6)::numeric, 3)          AS area_km2,
       COUNT(o.id)                                                              AS total_ocorrencias,
       COUNT(o.id) FILTER (WHERE o.status <> 'resolvida')                      AS ocorrencias_pendentes,
       ROUND((COUNT(o.id) / NULLIF(ST_Area(ST_Transform(b.geom, 31983)) / 1e6, 0))::numeric, 2)
                                                                                AS ocorrencias_por_km2,
       b.geom
  FROM bairro b
  LEFT JOIN ocorrencia o ON o.bairro_id = b.id
 GROUP BY b.id;

-- Ocorrência detalhada: categoria, bairro, se está em área de risco
-- e a unidade de atendimento mais próxima (busca KNN com operador <->)
CREATE OR REPLACE VIEW vw_ocorrencia_detalhe AS
SELECT o.id,
       o.descricao,
       o.status,
       o.data_registro,
       o.data_resolucao,
       c.id   AS categoria_id,
       c.nome AS categoria,
       c.cor,
       b.id   AS bairro_id,
       b.nome AS bairro,
       EXISTS (SELECT 1 FROM area_risco r WHERE ST_Intersects(r.geom, o.geom)) AS em_area_risco,
       u.nome AS unidade_proxima,
       ROUND(ST_Distance(o.geom::geography, u.geom::geography)::numeric, 0)    AS distancia_unidade_m,
       o.geom
  FROM ocorrencia o
  JOIN categoria c ON c.id = o.categoria_id
  LEFT JOIN bairro b ON b.id = o.bairro_id
  LEFT JOIN LATERAL (
        SELECT un.nome, un.geom
          FROM unidade_atendimento un
         ORDER BY un.geom <-> o.geom
         LIMIT 1
  ) u ON TRUE;
