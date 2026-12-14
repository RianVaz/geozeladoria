"""CRUD das unidades de atendimento (pontos) e das áreas de risco (polígonos).

Geometrias chegam em GeoJSON (WGS 84). As áreas de risco passam por
ST_MakeValid + ST_Multi para respeitar o tipo geometry(MultiPolygon, 4326)
e a restrição ck_area_risco_valida (ST_IsValid).
"""
import json

from fastapi import APIRouter, HTTPException

from ..db import fetch_all, fetch_one
from ..schemas import AreaRiscoDados, UnidadeDados

router = APIRouter(prefix="/api", tags=["unidades e áreas de risco"])

GEOM_AREA = """
    ST_Multi(ST_CollectionExtract(ST_MakeValid(
        ST_SetSRID(ST_GeomFromGeoJSON(%(geojson)s), 4326)), 3))
"""


def _poligono(dados: AreaRiscoDados) -> dict:
    if dados.geometry.type not in ("Polygon", "MultiPolygon"):
        raise HTTPException(422, "A área de risco precisa ser Polygon ou MultiPolygon")
    d = dados.model_dump()
    d["nivel"] = dados.nivel.value
    d["geojson"] = json.dumps(d.pop("geometry"))
    return d


# ------------------------------------------------------------ unidades
@router.get("/unidades", summary="Lista as unidades de atendimento")
def listar_unidades():
    return fetch_all("""
        SELECT id, nome, tipo, ST_Y(geom) AS latitude, ST_X(geom) AS longitude
          FROM unidade_atendimento ORDER BY nome
    """)


@router.post("/unidades", status_code=201, summary="Cadastra uma unidade (ponto)",
             responses={422: {"description": "Ponto fora do município"}})
def criar_unidade(dados: UnidadeDados):
    return fetch_one("""
        INSERT INTO unidade_atendimento (nome, tipo, geom)
        VALUES (%(nome)s, %(tipo)s, ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326))
        RETURNING id, nome, tipo
    """, dados.model_dump())


@router.put("/unidades/{unidade_id}", summary="Edita uma unidade")
def editar_unidade(unidade_id: int, dados: UnidadeDados):
    row = fetch_one("""
        UPDATE unidade_atendimento
           SET nome = %(nome)s, tipo = %(tipo)s,
               geom = ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326)
         WHERE id = %(id)s
     RETURNING id, nome, tipo
    """, {**dados.model_dump(), "id": unidade_id})
    if not row:
        raise HTTPException(404, "Unidade não encontrada")
    return row


@router.delete("/unidades/{unidade_id}", status_code=204, summary="Exclui uma unidade")
def excluir_unidade(unidade_id: int):
    if not fetch_one("DELETE FROM unidade_atendimento WHERE id = %(id)s RETURNING id", {"id": unidade_id}):
        raise HTTPException(404, "Unidade não encontrada")


# ------------------------------------------------------ áreas de risco
@router.get("/areas-risco", summary="Lista as áreas de risco (sem geometria)")
def listar_areas():
    return fetch_all("""
        SELECT id, descricao, tipo, nivel,
               ROUND((ST_Area(ST_Transform(geom, 31983)) / 1e4)::numeric, 2) AS area_ha
          FROM area_risco ORDER BY id
    """)


@router.post("/areas-risco", status_code=201, summary="Cadastra uma área de risco (polígono)")
def criar_area(dados: AreaRiscoDados):
    return fetch_one(f"""
        INSERT INTO area_risco (descricao, tipo, nivel, geom)
        VALUES (%(descricao)s, %(tipo)s, %(nivel)s::nivel_risco, {GEOM_AREA})
        RETURNING id, descricao, tipo, nivel
    """, _poligono(dados))


@router.put("/areas-risco/{area_id}", summary="Edita uma área de risco")
def editar_area(area_id: int, dados: AreaRiscoDados):
    row = fetch_one(f"""
        UPDATE area_risco
           SET descricao = %(descricao)s, tipo = %(tipo)s, nivel = %(nivel)s::nivel_risco,
               geom = {GEOM_AREA}
         WHERE id = %(id)s
     RETURNING id, descricao, tipo, nivel
    """, {**_poligono(dados), "id": area_id})
    if not row:
        raise HTTPException(404, "Área de risco não encontrada")
    return row


@router.delete("/areas-risco/{area_id}", status_code=204, summary="Exclui uma área de risco")
def excluir_area(area_id: int):
    if not fetch_one("DELETE FROM area_risco WHERE id = %(id)s RETURNING id", {"id": area_id}):
        raise HTTPException(404, "Área de risco não encontrada")
