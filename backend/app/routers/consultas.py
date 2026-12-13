"""Consultas espaciais C5 a C10 e estatísticas (docs/PLANO.md, seção 2).

Convenções (iguais às do professor nos slides de PostGIS):
- dados guardados em SRID 4326 (lat/long);
- distâncias em metros com `::geography` (esferoide);
- buffers e áreas em metros com ST_Transform para 31983 (SIRGAS 2000 / UTM 23S),
  a zona UTM de João Monlevade.
"""
import json

from fastapi import APIRouter, HTTPException, Query

from ..db import fetch_all, fetch_one, feature_collection
from ..schemas import PoligonoConsulta

router = APIRouter(prefix="/api/consultas", tags=["consultas espaciais"])


# ------------------------------------------------------------------ C5
@router.get("/raio", summary="C5 – Ocorrências num raio de X metros (ST_DWithin)")
def ocorrencias_no_raio(
    lat: float = Query(..., ge=-90, le=90, examples=[-19.8126]),
    lon: float = Query(..., ge=-180, le=180, examples=[-43.1735]),
    raio_m: float = Query(500, gt=0, le=10000, description="Raio em metros"),
):
    """Ocorrências a até `raio_m` metros do ponto, ordenadas pela distância.
    Usa geography para medir em metros e o índice idx_ocorrencia_geog."""
    return feature_collection("""
        WITH ponto AS (
            SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) AS g
        )
        SELECT o.id, o.descricao, o.status, o.categoria, o.cor, o.bairro,
               ROUND(ST_Distance(o.geom::geography, p.g::geography)::numeric, 1) AS distancia_m,
               o.geom
          FROM vw_ocorrencia_detalhe o, ponto p
         WHERE ST_DWithin(o.geom::geography, p.g::geography, %(raio)s)
         ORDER BY distancia_m
    """, {"lat": lat, "lon": lon, "raio": raio_m})


# ------------------------------------------------------------------ C6
@router.get("/cobertura", summary="C6 – Área de cobertura das unidades (ST_Buffer)")
def cobertura_unidades(raio_m: float = Query(1000, gt=0, le=10000, description="Raio de atendimento em metros")):
    """Buffer de `raio_m` metros em torno de cada unidade (calculado em UTM 23S
    e devolvido em 4326), com o número de ocorrências pendentes cobertas.
    O campo `resumo` traz a porcentagem do município coberta pela união dos
    buffers e quantas ocorrências pendentes ficam descobertas."""
    fc = feature_collection("""
        SELECT u.id, u.nome, u.tipo,
               (SELECT COUNT(*) FROM ocorrencia o
                 WHERE o.status <> 'resolvida'
                   AND ST_DWithin(o.geom::geography, u.geom::geography, %(raio)s)) AS pendentes_cobertas,
               ST_Transform(ST_Buffer(ST_Transform(u.geom, 31983), %(raio)s), 4326) AS geom
          FROM unidade_atendimento u
    """, {"raio": raio_m})
    fc["resumo"] = fetch_one("""
        WITH buffers AS (
            SELECT ST_Union(ST_Buffer(ST_Transform(geom, 31983), %(raio)s)) AS g
              FROM unidade_atendimento
        ), lim AS (
            SELECT ST_Transform(geom, 31983) AS g FROM limite_municipio LIMIT 1
        )
        SELECT ROUND((100 * ST_Area(ST_Intersection(b.g, l.g)) / ST_Area(l.g))::numeric, 1)
                   AS pct_municipio_coberto,
               (SELECT COUNT(*) FROM ocorrencia o
                 WHERE o.status <> 'resolvida'
                   AND NOT EXISTS (SELECT 1 FROM unidade_atendimento u
                                    WHERE ST_DWithin(o.geom::geography, u.geom::geography, %(raio)s)))
                   AS pendentes_descobertas
          FROM buffers b, lim l
    """, {"raio": raio_m})
    return fc


@router.get("/descobertas", summary="C6 – Ocorrências pendentes fora da cobertura (NOT ST_DWithin)")
def ocorrencias_descobertas(raio_m: float = Query(1000, gt=0, le=10000)):
    """Ocorrências não resolvidas que estão a mais de `raio_m` metros de
    qualquer unidade de atendimento."""
    return feature_collection("""
        SELECT o.id, o.descricao, o.status, o.categoria, o.cor, o.bairro,
               o.unidade_proxima, o.distancia_unidade_m, o.geom
          FROM vw_ocorrencia_detalhe o
         WHERE o.status <> 'resolvida'
           AND NOT EXISTS (SELECT 1 FROM unidade_atendimento u
                            WHERE ST_DWithin(o.geom::geography, u.geom::geography, %(raio)s))
         ORDER BY o.distancia_unidade_m DESC
    """, {"raio": raio_m})


# ------------------------------------------------------------------ C7
@router.get("/clusters", summary="C7 – Agrupamentos (hotspots) de ocorrências (ST_ClusterDBSCAN)")
def clusters(
    eps_m: float = Query(400, gt=0, le=5000, description="Distância máxima entre vizinhos (m)"),
    min_pontos: int = Query(4, ge=2, le=100, description="Mínimo de ocorrências por grupo"),
    so_pendentes: bool = Query(True, description="Considerar só ocorrências não resolvidas"),
):
    """DBSCAN sobre as coordenadas em UTM 23S (metros). Cada grupo vira um
    polígono (envoltória convexa + 30 m) com o total de ocorrências e a
    categoria mais frequente."""
    return feature_collection("""
        WITH pts AS (
            SELECT o.id, c.nome AS categoria, o.geom,
                   ST_ClusterDBSCAN(ST_Transform(o.geom, 31983), eps := %(eps)s, minpoints := %(minp)s)
                       OVER () AS cluster_id
              FROM ocorrencia o
              JOIN categoria c ON c.id = o.categoria_id
             WHERE NOT %(pend)s OR o.status <> 'resolvida'
        )
        SELECT cluster_id + 1 AS grupo,
               COUNT(*)       AS ocorrencias,
               mode() WITHIN GROUP (ORDER BY categoria) AS categoria_predominante,
               ROUND((ST_Area(ST_ConvexHull(ST_Collect(ST_Transform(geom, 31983)))) / 1e4)::numeric, 2)
                              AS area_ha,
               ST_Transform(ST_Buffer(ST_ConvexHull(ST_Collect(ST_Transform(geom, 31983))), 30), 4326)
                              AS geom
          FROM pts
         WHERE cluster_id IS NOT NULL
         GROUP BY cluster_id
         ORDER BY ocorrencias DESC
    """, {"eps": eps_m, "minp": min_pontos, "pend": so_pendentes})


@router.get("/calor", summary="Pontos para o mapa de calor (lat, lon, peso)")
def pontos_calor(so_pendentes: bool = True):
    """Lista leve para o Leaflet.heat. Ocorrências em área de risco pesam mais."""
    return fetch_all("""
        SELECT ST_Y(geom) AS lat, ST_X(geom) AS lon,
               CASE WHEN em_area_risco THEN 1.0 ELSE 0.6 END AS peso
          FROM vw_ocorrencia_detalhe
         WHERE NOT %(pend)s OR status <> 'resolvida'
    """, {"pend": so_pendentes})


# ------------------------------------------------------------------ C8
@router.get("/ranking-bairros", summary="C8 – Ranking de setores por pendências e prazo vencido")
def ranking_bairros(limite: int = Query(10, ge=1, le=200)):
    """Usa a visão vw_ranking_bairros: junção espacial setor × ocorrência
    por ST_Covers, contando pendentes e vencidas (prazo da categoria)."""
    return fetch_all("""
        SELECT id, nome, pendentes, vencidas, total, area_km2
          FROM vw_ranking_bairros
         WHERE total > 0
         ORDER BY vencidas DESC, pendentes DESC, total DESC
         LIMIT %(lim)s
    """, {"lim": limite})


# ------------------------------------------------------------------ C9
@router.post("/poligono", summary="C9 – Ocorrências dentro de um polígono desenhado (ST_Within)")
def ocorrencias_no_poligono(dados: PoligonoConsulta):
    """Recebe um Polygon GeoJSON (lon, lat), converte com ST_GeomFromGeoJSON
    e devolve as ocorrências com ST_Within(ocorrência, polígono). O campo
    `resumo` traz a área desenhada e a contagem por categoria."""
    if dados.geometry.type not in ("Polygon", "MultiPolygon"):
        raise HTTPException(422, "Envie um Polygon ou MultiPolygon")
    params = {"gj": json.dumps(dados.geometry.model_dump())}
    poligono = "ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(%(gj)s), 4326))"
    fc = feature_collection(f"""
        SELECT o.id, o.descricao, o.status, o.categoria, o.cor, o.bairro, o.geom
          FROM vw_ocorrencia_detalhe o
         WHERE ST_Within(o.geom, {poligono})
    """, params)
    fc["resumo"] = fetch_one(f"""
        WITH p AS (SELECT {poligono} AS g)
        SELECT ROUND((ST_Area(ST_Transform(p.g, 31983)) / 1e6)::numeric, 3) AS area_km2,
               (SELECT COALESCE(json_agg(t ORDER BY t.total DESC), '[]')
                  FROM (SELECT c.nome AS categoria, COUNT(*) AS total
                          FROM ocorrencia o JOIN categoria c ON c.id = o.categoria_id
                         WHERE ST_Within(o.geom, p.g)
                         GROUP BY c.nome) t) AS por_categoria
          FROM p
    """, params)
    return fc


# ----------------------------------------------------------------- C10
@router.get("/distancia-risco", summary="C10 – Distância de cada ocorrência à área de risco mais próxima")
def distancia_risco(
    max_m: float | None = Query(None, ge=0, description="Só ocorrências até esta distância (m)"),
    so_pendentes: bool = True,
    limite: int = Query(500, ge=1, le=5000),
):
    """Visão vw_ocorrencia_risco: área mais próxima por KNN (`<->`) e
    distância em metros com ST_Distance(geography). 0 m = dentro da área."""
    return feature_collection("""
        SELECT id, descricao, status, categoria, cor, area_risco, nivel, distancia_m, geom
          FROM vw_ocorrencia_risco
         WHERE (%(max)s::float IS NULL OR distancia_m <= %(max)s)
           AND (NOT %(pend)s OR status <> 'resolvida')
         ORDER BY distancia_m
         LIMIT %(lim)s
    """, {"max": max_m, "pend": so_pendentes, "lim": limite})


# ---------------------------------------------------------- estatísticas
@router.get("/estatisticas", tags=["estatísticas"],
            summary="Totais por categoria, status e mês (painel de gráficos)")
def estatisticas():
    totais = fetch_one("""
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE o.status = 'aberta')       AS abertas,
               COUNT(*) FILTER (WHERE o.status = 'em_andamento') AS em_andamento,
               COUNT(*) FILTER (WHERE o.status = 'resolvida')    AS resolvidas,
               COUNT(*) FILTER (WHERE o.status <> 'resolvida'
                                  AND o.data_registro + c.prazo_dias * INTERVAL '1 day' < now()) AS vencidas,
               COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM area_risco r
                                               WHERE ST_Intersects(r.geom, o.geom))) AS em_area_risco,
               ROUND(AVG(EXTRACT(EPOCH FROM o.data_resolucao - o.data_registro) / 86400)::numeric, 1)
                   AS tempo_medio_resolucao_dias
          FROM ocorrencia o JOIN categoria c ON c.id = o.categoria_id
    """)
    por_categoria = fetch_all("""
        SELECT c.nome AS categoria, c.cor,
               COUNT(o.id) AS total,
               COUNT(o.id) FILTER (WHERE o.status <> 'resolvida') AS pendentes
          FROM categoria c LEFT JOIN ocorrencia o ON o.categoria_id = c.id
         GROUP BY c.id ORDER BY total DESC
    """)
    por_status = fetch_all("""
        SELECT status, COUNT(*) AS total FROM ocorrencia GROUP BY status ORDER BY status
    """)
    por_mes = fetch_all("""
        SELECT to_char(date_trunc('month', data_registro), 'YYYY-MM') AS mes,
               COUNT(*) AS registradas,
               COUNT(*) FILTER (WHERE status = 'resolvida') AS resolvidas
          FROM ocorrencia GROUP BY 1 ORDER BY 1
    """)
    return {"totais": totais, "por_categoria": por_categoria,
            "por_status": por_status, "por_mes": por_mes}
