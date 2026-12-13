"""GeoZeladoria - API do Sistema de Banco de Dados Geográfico.

Executar localmente:
    uvicorn app.main:app --reload
Documentação interativa: http://localhost:8000/docs
"""
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .db import fetch_one, pool
from .routers import cadastros, camadas, consultas, ocorrencias


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="GeoZeladoria API",
    description=(
        "Mapeamento de ocorrências urbanas em João Monlevade/MG – CSI803 Banco de Dados "
        "Geográficos (UFOP).\n\n"
        "Todas as geometrias usam **SRID 4326** (WGS 84). Distâncias em metros são calculadas "
        "com `geography`; buffers e áreas com `ST_Transform(geom, 31983)` (SIRGAS 2000 / UTM 23S). "
        "As camadas e várias consultas devolvem **GeoJSON** (FeatureCollection)."
    ),
    version="1.0.0",
    openapi_tags=[
        {"name": "camadas", "description": "Camadas do mapa em GeoJSON"},
        {"name": "ocorrências", "description": "Cadastro, edição e exclusão de ocorrências"},
        {"name": "unidades e áreas de risco", "description": "CRUD das unidades (pontos) e áreas de risco (polígonos)"},
        {"name": "consultas espaciais", "description": "Consultas C5 a C10 (ver docs/PLANO.md)"},
        {"name": "estatísticas", "description": "Totais para o painel de gráficos"},
        {"name": "sistema", "description": "Saúde da API e versões"},
    ],
    lifespan=lifespan,
)


@app.get("/api/health", tags=["sistema"])
def health():
    row = fetch_one("SELECT postgis_lib_version() AS postgis, version() AS postgres")
    return {"status": "ok", **row}


app.include_router(camadas.router)
app.include_router(ocorrencias.router)
app.include_router(consultas.router)
app.include_router(cadastros.router)

# Interface web (mapa). Montada por último para não sobrepor as rotas /api.
FRONTEND_DIR = Path(os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
