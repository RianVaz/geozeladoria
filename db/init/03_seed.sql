-- =====================================================================
-- DADOS DE EXEMPLO (FICTÍCIOS) - apenas para desenvolvimento e testes.
-- Os bairros são gerados por Diagrama de Voronoi em torno do centro de
-- João Monlevade/MG e NÃO correspondem aos limites oficiais.
-- A carga de dados reais (IBGE/OSM/Prefeitura) é feita pelos scripts
-- da pasta dados/ (responsabilidade do Integrante 2).
-- =====================================================================

-- Função auxiliar: ponto a (dx, dy) metros do centro da cidade
CREATE OR REPLACE FUNCTION pg_temp.pt(dx double precision, dy double precision)
RETURNS geometry AS $$
    SELECT ST_Transform(
             ST_Translate(
               ST_Transform(ST_SetSRID(ST_MakePoint(-43.1735, -19.8126), 4326), 31983),
               dx, dy),
             4326);
$$ LANGUAGE sql IMMUTABLE;

-- ---------------------------------------------------------------------
-- Categorias
-- ---------------------------------------------------------------------
INSERT INTO categoria (nome, cor, prazo_dias) VALUES
 ('Buraco na via',        '#d62728', 10),
 ('Iluminação pública',   '#ff9f1c',  7),
 ('Lixo / entulho',       '#8c564b',  5),
 ('Alagamento',           '#1f77b4',  3),
 ('Árvore / poda',        '#2ca02c', 20),
 ('Calçada danificada',   '#9467bd', 30),
 ('Esgoto a céu aberto',  '#555555', 10);

-- ---------------------------------------------------------------------
-- Bairros (Voronoi recortado por um limite municipal fictício)
-- ---------------------------------------------------------------------
WITH sementes(nome, populacao, dx, dy) AS (
    VALUES ('Centro',            9800,     0,     0),
           ('Vila Nova',         6200,  1500,   700),
           ('Jardim das Flores', 5400,  -1400,  900),
           ('Alto da Serra',     3100,  -300,  2300),
           ('Bela Vista',        4700,  1700, -1100),
           ('Santa Luzia',       5900, -1600, -1000),
           ('São José',          4300,   200, -2200),
           ('Distrito Industrial', 800, 2700,  1900),
           ('Primavera',         3600, -2800,   -50),
           ('Vale Verde',        2900,  1100,  2400),
           ('Recanto',           2500, -2300,  2200),
           ('Esplanada',         3800,  2900,  -200)
),
pontos AS (
    SELECT nome, populacao, pg_temp.pt(dx, dy) AS geom FROM sementes
),
limite AS (
    -- "município" fictício: elipse de ~3,6 x 3,0 km em torno do centro
    SELECT ST_Transform(
             ST_Translate(
               ST_Scale(ST_Buffer(ST_SetSRID(ST_MakePoint(0, 0), 31983), 1, 'quad_segs=32'), 3600, 3000),
               ST_X(ST_Transform(pg_temp.pt(0, 0), 31983)),
               ST_Y(ST_Transform(pg_temp.pt(0, 0), 31983))),
             4326) AS geom
),
celulas AS (
    SELECT (ST_Dump(ST_VoronoiPolygons(ST_Collect(p.geom), 0, (SELECT geom FROM limite)))).geom AS geom
      FROM pontos p
)
INSERT INTO bairro (nome, populacao, geom)
SELECT p.nome,
       p.populacao,
       ST_Multi(ST_Intersection(c.geom, l.geom))
  FROM celulas c
  JOIN pontos p ON ST_Contains(c.geom, p.geom)
 CROSS JOIN limite l;

-- ---------------------------------------------------------------------
-- Unidades de atendimento
-- ---------------------------------------------------------------------
INSERT INTO unidade_atendimento (nome, tipo, geom) VALUES
 ('Secretaria Municipal de Obras',      'Obras',          pg_temp.pt(  150,   100)),
 ('Base da Defesa Civil',               'Defesa Civil',   pg_temp.pt(-1300,  -800)),
 ('Garagem da Limpeza Urbana',          'Limpeza Urbana', pg_temp.pt( 2400,  1500)),
 ('Posto de Manutenção Elétrica',       'Iluminação',     pg_temp.pt( 1400, -1300)),
 ('Viveiro Municipal / Meio Ambiente',  'Meio Ambiente',  pg_temp.pt(-2000,  1900));

-- ---------------------------------------------------------------------
-- Áreas de risco
-- ---------------------------------------------------------------------
-- Faixa de alagamento ao longo de um curso d'água fictício (buffer de linha)
INSERT INTO area_risco (descricao, tipo, nivel, geom)
SELECT 'Várzea do córrego (faixa de inundação)', 'alagamento', 'alto',
       ST_Multi(ST_Transform(ST_Buffer(ST_Transform(ST_MakeLine(ARRAY[
            pg_temp.pt(-3300, -600), pg_temp.pt(-1800, -300), pg_temp.pt(-600, 150),
            pg_temp.pt(  500,  -50), pg_temp.pt( 1700,  400), pg_temp.pt( 3300, 300)]),
         31983), 140, 'endcap=round join=round'), 4326));

INSERT INTO area_risco (descricao, tipo, nivel, geom)
SELECT d, t, n::nivel_risco,
       ST_Multi(ST_Transform(ST_Buffer(ST_Transform(pg_temp.pt(dx, dy), 31983), r, 'quad_segs=16'), 4326))
  FROM (VALUES
        ('Encosta do Alto da Serra',  'deslizamento', 'alto',   -200, 2500, 420),
        ('Talude da Vila Nova',       'deslizamento', 'medio',  1700, 1100, 300),
        ('Encosta do Recanto',        'deslizamento', 'medio', -2300, 2000, 350),
        ('Baixada de Santa Luzia',    'alagamento',   'baixo', -1500,-1300, 280)
       ) AS v(d, t, n, dx, dy, r);

-- ---------------------------------------------------------------------
-- Ocorrências (pontos aleatórios reprodutíveis dentro dos bairros)
-- ---------------------------------------------------------------------
SELECT setseed(0.42);

INSERT INTO ocorrencia (categoria_id, descricao, status, data_registro, geom)
SELECT cat.id,
       cat.nome || ' - registro de exemplo #' || row_number() OVER (),
       (ARRAY['aberta','aberta','em_andamento','resolvida']::status_ocorrencia[])[1 + floor(random() * 4)::int],
       now() - (random() * interval '180 days'),
       g.geom
  FROM bairro b
 CROSS JOIN LATERAL (
        -- mais ocorrências em bairros mais populosos
        SELECT (ST_Dump(ST_GeneratePoints(b.geom, GREATEST(6, b.populacao / 450), b.id))).geom
 ) g
 CROSS JOIN LATERAL (
        SELECT id, nome FROM categoria
         ORDER BY random() + 0 * ST_X(g.geom)   -- força reavaliação por linha
         LIMIT 1
 ) cat;

-- Concentração extra de alagamentos dentro das áreas de risco de inundação
INSERT INTO ocorrencia (categoria_id, descricao, status, data_registro, geom)
SELECT (SELECT id FROM categoria WHERE nome = 'Alagamento'),
       'Alagamento em área de risco - exemplo',
       'aberta',
       now() - (random() * interval '30 days'),
       (ST_Dump(ST_GeneratePoints(r.geom, 8, r.id))).geom
  FROM area_risco r
 WHERE r.tipo = 'alagamento';

-- Ocorrências resolvidas recebem data de resolução coerente
UPDATE ocorrencia
   SET data_resolucao = LEAST(now(), data_registro + (random() * interval '20 days'))
 WHERE status = 'resolvida';
