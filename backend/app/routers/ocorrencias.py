"""Entrada de dados: CRUD de ocorrências e lista de categorias.

Regras de integridade ficam no banco (db/init/05_limite_consultas.sql):
a ocorrência precisa estar DENTRO do limite do município (gatilho com
ST_Within) e o bairro é atribuído por outro gatilho (ST_Covers).
"""
from fastapi import APIRouter, HTTPException, Query

from ..db import fetch_all, fetch_one
from ..schemas import OcorrenciaCriar, OcorrenciaEditar, StatusAtualizar

router = APIRouter(prefix="/api", tags=["ocorrências"])

DETALHE = """
    SELECT id, descricao, categoria_id, categoria, cor, status, data_registro,
           data_resolucao, bairro, em_area_risco, unidade_proxima, distancia_unidade_m,
           ST_Y(geom) AS latitude, ST_X(geom) AS longitude
      FROM vw_ocorrencia_detalhe WHERE id = %(id)s
"""


def _categoria_existe(categoria_id: int):
    if not fetch_one("SELECT 1 FROM categoria WHERE id = %(id)s", {"id": categoria_id}):
        raise HTTPException(422, "Categoria inexistente")


@router.get("/categorias", summary="Lista as categorias de problema")
def listar_categorias():
    return fetch_all("SELECT id, nome, cor, prazo_dias FROM categoria ORDER BY nome")


@router.get("/validar-ponto", summary="Verifica se um ponto está dentro do município (ST_Within)")
def validar_ponto(lat: float = Query(..., ge=-90, le=90), lon: float = Query(..., ge=-180, le=180)):
    """Usado pelo mapa antes de abrir o formulário de cadastro.
    Devolve também o bairro (setor) que contém o ponto."""
    return fetch_one("""
        WITH p AS (SELECT ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326) AS g)
        SELECT EXISTS (SELECT 1 FROM limite_municipio l, p WHERE ST_Within(p.g, l.geom)) AS dentro,
               (SELECT b.nome FROM bairro b, p WHERE ST_Covers(b.geom, p.g) LIMIT 1) AS bairro
    """, {"lat": lat, "lon": lon})


@router.get("/ocorrencias/{ocorrencia_id}", summary="Detalhe de uma ocorrência")
def obter_ocorrencia(ocorrencia_id: int):
    row = fetch_one(DETALHE, {"id": ocorrencia_id})
    if not row:
        raise HTTPException(404, "Ocorrência não encontrada")
    return row


@router.post("/ocorrencias", status_code=201, summary="Cadastra uma ocorrência",
             responses={422: {"description": "Categoria inexistente ou ponto fora do município"}})
def criar_ocorrencia(dados: OcorrenciaCriar):
    """O ponto é gravado em SRID 4326. O banco recusa pontos fora do
    limite municipal (gatilho `tg_a_ocorrencia_valida_limite`) e define o
    bairro pelo gatilho `tg_ocorrencia_define_bairro`."""
    _categoria_existe(dados.categoria_id)
    row = fetch_one("""
        INSERT INTO ocorrencia (categoria_id, descricao, geom)
        VALUES (%(categoria_id)s, %(descricao)s,
                ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326))
        RETURNING id
    """, dados.model_dump())
    return fetch_one(DETALHE, {"id": row["id"]})


@router.put("/ocorrencias/{ocorrencia_id}", summary="Edita uma ocorrência",
            responses={404: {"description": "Não encontrada"},
                       422: {"description": "Dados inválidos ou ponto fora do município"}})
def editar_ocorrencia(ocorrencia_id: int, dados: OcorrenciaEditar):
    """Altera só os campos enviados. Para mover o ponto, envie latitude e
    longitude juntas (o bairro é recalculado pelo gatilho)."""
    d = dados.model_dump(exclude_unset=True)
    if ("latitude" in d) != ("longitude" in d):
        raise HTTPException(422, "Envie latitude e longitude juntas")
    if "categoria_id" in d:
        _categoria_existe(d["categoria_id"])
    sets = [f"{c} = %({c})s" for c in ("categoria_id", "descricao") if c in d]
    if "status" in d:
        d["status"] = d["status"].value
        sets.append("status = %(status)s::status_ocorrencia")
    if "latitude" in d:
        sets.append("geom = ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326)")
    if not sets:
        raise HTTPException(422, "Nenhum campo para alterar")
    d["id"] = ocorrencia_id
    row = fetch_one(f"UPDATE ocorrencia SET {', '.join(sets)} WHERE id = %(id)s RETURNING id", d)
    if not row:
        raise HTTPException(404, "Ocorrência não encontrada")
    return fetch_one(DETALHE, {"id": ocorrencia_id})


@router.patch("/ocorrencias/{ocorrencia_id}/status", summary="Altera só o status")
def atualizar_status(ocorrencia_id: int, dados: StatusAtualizar):
    """Ao mudar para `resolvida`, o gatilho preenche `data_resolucao`."""
    row = fetch_one("""
        UPDATE ocorrencia SET status = %(status)s
         WHERE id = %(id)s
     RETURNING id, status, data_resolucao
    """, {"id": ocorrencia_id, "status": dados.status.value})
    if not row:
        raise HTTPException(404, "Ocorrência não encontrada")
    return row


@router.delete("/ocorrencias/{ocorrencia_id}", status_code=204, summary="Exclui uma ocorrência")
def excluir_ocorrencia(ocorrencia_id: int):
    if not fetch_one("DELETE FROM ocorrencia WHERE id = %(id)s RETURNING id", {"id": ocorrencia_id}):
        raise HTTPException(404, "Ocorrência não encontrada")
