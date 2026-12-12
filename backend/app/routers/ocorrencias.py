"""Entrada de dados: cadastro e atualização de ocorrências e lista de categorias.

TODO (Integrante 3): editar/excluir ocorrência, validar se o ponto está
dentro do município, paginação, etc.
"""
from fastapi import APIRouter, HTTPException

from ..db import fetch_all, fetch_one
from ..schemas import OcorrenciaCriar, StatusAtualizar

router = APIRouter(prefix="/api", tags=["ocorrências"])


@router.get("/categorias")
def listar_categorias():
    return fetch_all("SELECT id, nome, cor, prazo_dias FROM categoria ORDER BY nome")


@router.post("/ocorrencias", status_code=201)
def criar_ocorrencia(dados: OcorrenciaCriar):
    if not fetch_one("SELECT 1 FROM categoria WHERE id = %(id)s", {"id": dados.categoria_id}):
        raise HTTPException(422, "Categoria inexistente")
    # O bairro é definido pelo gatilho tg_ocorrencia_define_bairro (ST_Covers)
    row = fetch_one("""
        INSERT INTO ocorrencia (categoria_id, descricao, geom)
        VALUES (%(categoria_id)s, %(descricao)s,
                ST_SetSRID(ST_MakePoint(%(longitude)s, %(latitude)s), 4326))
        RETURNING id
    """, dados.model_dump())
    return fetch_one("""
        SELECT id, categoria, bairro, status, em_area_risco,
               unidade_proxima, distancia_unidade_m
          FROM vw_ocorrencia_detalhe WHERE id = %(id)s
    """, {"id": row["id"]})


@router.patch("/ocorrencias/{ocorrencia_id}/status")
def atualizar_status(ocorrencia_id: int, dados: StatusAtualizar):
    row = fetch_one("""
        UPDATE ocorrencia SET status = %(status)s
         WHERE id = %(id)s
     RETURNING id, status, data_resolucao
    """, {"id": ocorrencia_id, "status": dados.status.value})
    if not row:
        raise HTTPException(404, "Ocorrência não encontrada")
    return row
