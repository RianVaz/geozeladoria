"""Conexão com o PostgreSQL/PostGIS e utilitários para gerar GeoJSON."""
import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://geo:geo@localhost:5432/geozeladoria",
)

pool = ConnectionPool(DATABASE_URL, min_size=1, max_size=10, open=False,
                      kwargs={"row_factory": dict_row})


def fetch_all(sql: str, params: dict | None = None) -> list[dict]:
    with pool.connection() as conn:
        return conn.execute(sql, params or {}).fetchall()


def fetch_one(sql: str, params: dict | None = None) -> dict | None:
    with pool.connection() as conn:
        return conn.execute(sql, params or {}).fetchone()


def feature_collection(subquery: str, params: dict | None = None) -> dict:
    """Executa `subquery` (que deve ter uma coluna `geom`) e devolve um
    GeoJSON FeatureCollection montado pelo próprio PostGIS.
    Todas as demais colunas viram `properties` de cada Feature."""
    sql = f"""
        SELECT json_build_object(
                 'type', 'FeatureCollection',
                 'features', COALESCE(json_agg(ST_AsGeoJSON(t.*, 'geom', 6)::json), '[]'::json)
               ) AS fc
          FROM ({subquery}) AS t
    """
    row = fetch_one(sql, params)
    return row["fc"]
