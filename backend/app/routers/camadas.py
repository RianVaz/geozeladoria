"""Camadas do mapa, devolvidas como GeoJSON (FeatureCollection)."""
from fastapi import APIRouter, Query

from ..db import feature_collection
from ..schemas import Status

router = APIRouter(prefix="/api/camadas", tags=["camadas"])


@router.get("/bairros")
def bairros():
    return feature_collection("""
        SELECT id, nome, populacao, area_km2, total_ocorrencias,
               ocorrencias_pendentes, ocorrencias_por_km2, geom
          FROM vw_bairro_estatisticas
    """)


@router.get("/ocorrencias")
def ocorrencias(
    categoria_id: int | None = Query(None, description="Filtra por categoria"),
    status: Status | None = Query(None, description="Filtra por status"),
    bairro_id: int | None = Query(None, description="Filtra por bairro"),
):
    return feature_collection("""
        SELECT id, descricao, status, data_registro, categoria_id, categoria, cor,
               bairro, em_area_risco, unidade_proxima, distancia_unidade_m, geom
          FROM vw_ocorrencia_detalhe
         WHERE (%(categoria_id)s::int  IS NULL OR categoria_id = %(categoria_id)s)
           AND (%(status)s::text       IS NULL OR status::text = %(status)s)
           AND (%(bairro_id)s::int     IS NULL OR bairro_id = %(bairro_id)s)
    """, {"categoria_id": categoria_id,
          "status": status.value if status else None,
          "bairro_id": bairro_id})


@router.get("/unidades")
def unidades():
    return feature_collection("SELECT id, nome, tipo, geom FROM unidade_atendimento")


@router.get("/areas-risco")
def areas_risco():
    return feature_collection("SELECT id, descricao, tipo, nivel, geom FROM area_risco")


@router.get("/limite")
def limite_municipio():
    """Limite de João Monlevade (união dos setores censitários)."""
    return feature_collection("SELECT id, nome, cod_ibge, geom FROM limite_municipio")
