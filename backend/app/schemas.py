from enum import Enum

from pydantic import BaseModel, Field


class Status(str, Enum):
    aberta = "aberta"
    em_andamento = "em_andamento"
    resolvida = "resolvida"


class OcorrenciaCriar(BaseModel):
    categoria_id: int
    descricao: str = Field(min_length=3, max_length=500)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class StatusAtualizar(BaseModel):
    status: Status
