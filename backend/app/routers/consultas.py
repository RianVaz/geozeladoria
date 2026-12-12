"""Consultas espaciais.

Este módulo traz UMA consulta pronta como modelo (busca por raio).
TODO (Integrante 3): implementar as demais consultas listadas em docs/PLANO.md
(unidade mais próxima de um ponto, ocorrências em áreas de risco,
ranking de bairros, mapa de calor, etc.).
"""
from fastapi import APIRouter, Query

from ..db import feature_collection

router = APIRouter(prefix="/api/consultas", tags=["consultas espaciais"])


@router.get("/raio")
def ocorrencias_no_raio(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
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
