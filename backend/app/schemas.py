from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Status(str, Enum):
    aberta = "aberta"
    em_andamento = "em_andamento"
    resolvida = "resolvida"


class NivelRisco(str, Enum):
    baixo = "baixo"
    medio = "medio"
    alto = "alto"


class OcorrenciaCriar(BaseModel):
    categoria_id: int = Field(description="id da categoria (GET /api/categorias)")
    descricao: str = Field(min_length=3, max_length=500)
    latitude: float = Field(ge=-90, le=90, description="WGS 84 (EPSG:4326)")
    longitude: float = Field(ge=-180, le=180, description="WGS 84 (EPSG:4326)")

    model_config = {"json_schema_extra": {"examples": [{
        "categoria_id": 1,
        "descricao": "Buraco grande na pista, perto do ponto de ônibus",
        "latitude": -19.8126,
        "longitude": -43.1735,
    }]}}


class OcorrenciaEditar(BaseModel):
    """Todos os campos são opcionais: só o que for enviado é alterado."""
    categoria_id: int | None = None
    descricao: str | None = Field(None, min_length=3, max_length=500)
    status: Status | None = None
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    model_config = {"json_schema_extra": {"examples": [{
        "descricao": "Buraco tapado parcialmente",
        "status": "em_andamento",
    }]}}


class StatusAtualizar(BaseModel):
    status: Status


class GeometriaGeoJSON(BaseModel):
    """Geometria GeoJSON em WGS 84 (lon, lat)."""
    type: str
    coordinates: Any


class PoligonoConsulta(BaseModel):
    geometry: GeometriaGeoJSON = Field(description="Polygon ou MultiPolygon GeoJSON (lon, lat)")

    model_config = {"json_schema_extra": {"examples": [{
        "geometry": {"type": "Polygon", "coordinates": [[
            [-43.180, -19.805], [-43.165, -19.805], [-43.165, -19.820],
            [-43.180, -19.820], [-43.180, -19.805]]]},
    }]}}


class UnidadeDados(BaseModel):
    nome: str = Field(min_length=2, max_length=120)
    tipo: str = Field(min_length=2, max_length=40)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)

    model_config = {"json_schema_extra": {"examples": [{
        "nome": "Base de Obras - Carneirinhos", "tipo": "Obras",
        "latitude": -19.8126, "longitude": -43.1735,
    }]}}


class AreaRiscoDados(BaseModel):
    descricao: str = Field(min_length=2, max_length=120)
    tipo: Literal["alagamento", "deslizamento"]
    nivel: NivelRisco
    geometry: GeometriaGeoJSON = Field(description="Polygon ou MultiPolygon GeoJSON (lon, lat)")
