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
from .routers import camadas, consultas, ocorrencias


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="GeoZeladoria API",
    description="Mapeamento de ocorrências urbanas - CSI803 Banco de Dados Geográficos",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/api/health", tags=["sistema"])
def health():
    row = fetch_one("SELECT postgis_lib_version() AS postgis, version() AS postgres")
    return {"status": "ok", **row}


app.include_router(camadas.router)
app.include_router(ocorrencias.router)
app.include_router(consultas.router)

# Interface web (mapa). Montada por último para não sobrepor as rotas /api.
FRONTEND_DIR = Path(os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend"))
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
