import json
from pathlib import Path

RAW_DIR = Path("dados/raw")
SQL_OUT = Path("db/init/04_dados_reais.sql")


def esc(texto: str) -> str:
    return texto.replace("'", "''").replace("\n", " ").strip()


def normalizar_nivel(valor: str) -> str:
    v = (valor or "").strip().lower()
    if "alto" in v or v in ("r3", "r4"):
        return "alto"
    if "med" in v or "méd" in v or v == "r2":
        return "medio"
    return "baixo"


def normalizar_tipo_risco(valor: str) -> str:
    v = (valor or "").strip().lower()
    if any(p in v for p in ("alag", "inund", "enxurr", "enchente")):
        return "alagamento"
    return "deslizamento"


def carregar_features(nome_arquivo: str) -> list[dict]:
    caminho = RAW_DIR / nome_arquivo
    if not caminho.exists():
        print(f"[AVISO] Arquivo não encontrado: {caminho}")
        return []
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return dados.get("features", [])


def gerar_sql():
    linhas = [
        "-- =====================================================================",
        "-- GeoZeladoria - Carga de dados reais de João Monlevade/MG",
        "-- Fontes: IBGE (Setores Censitários 2022), SGB/CPRM (Risco) e OSM",
        "-- Gerado automaticamente por dados/gerar_sql.py",
        "-- =====================================================================",
        "",
        "BEGIN;",
        "",
        "-- Desvincula ocorrências do seed antes de substituir os dados fictícios",
        "UPDATE ocorrencia SET bairro_id = NULL;",
        "DELETE FROM bairro;",
        "DELETE FROM unidade_atendimento;",
        "DELETE FROM area_risco;",
        "ALTER SEQUENCE bairro_id_seq RESTART WITH 1;",
        "ALTER SEQUENCE unidade_atendimento_id_seq RESTART WITH 1;",
        "ALTER SEQUENCE area_risco_id_seq RESTART WITH 1;",
        "",
    ]

    # 1. BAIRROS / SETORES CENSITÁRIOS (IBGE 2022)
    bairros_vistos = set()
    linhas.append("-- 1. BAIRROS / SETORES CENSITÁRIOS (IBGE 2022)")
    for feat in carregar_features("bairros_jm.geojson"):
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        if not geom or geom.get("type") not in ("Polygon", "MultiPolygon"):
            continue

        nm_bairro = (props.get("NM_BAIRRO") or props.get("nome") or "").strip()
        cd_setor = str(props.get("CD_SETOR") or "").strip()
        situacao = (props.get("SITUACAO") or "").strip()

        if nm_bairro:
            nome = nm_bairro
        elif cd_setor:
            sufixo = cd_setor[-4:]
            nome = f"Setor {sufixo} ({situacao})" if situacao else f"Setor {sufixo}"
            if nome.lower() in bairros_vistos:
                nome = f"Setor {cd_setor}"
        else:
            continue

        if nome.lower() in bairros_vistos:
            continue
        bairros_vistos.add(nome.lower())

        geom_json = esc(json.dumps(geom, ensure_ascii=False))
        linhas.append(
            f"INSERT INTO bairro (nome, populacao, geom) VALUES ("
            f"'{esc(nome[:100])}', NULL, "
            f"ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Force2D(ST_SetSRID(ST_GeomFromGeoJSON('{geom_json}'), 4326))), 3))"
            f");"
        )

    # 2. UNIDADES DE ATENDIMENTO (OpenStreetMap)
    unidades_vistas = set()
    linhas.append("\n-- 2. UNIDADES DE ATENDIMENTO (OpenStreetMap)")
    for feat in carregar_features("unidades_jm.geojson"):
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        nome = (props.get("nome") or props.get("name") or "").strip()
        tipo = (props.get("tipo") or "Órgão Municipal").strip()
        if not nome or not geom or geom.get("type") != "Point":
            continue
        if nome.lower() in unidades_vistas:
            continue
        unidades_vistas.add(nome.lower())

        geom_json = esc(json.dumps(geom, ensure_ascii=False))
        linhas.append(
            f"INSERT INTO unidade_atendimento (nome, tipo, geom) VALUES ("
            f"'{esc(nome[:120])}', '{esc(tipo[:40])}', "
            f"ST_Force2D(ST_SetSRID(ST_GeomFromGeoJSON('{geom_json}'), 4326))"
            f");"
        )

    # 3. ÁREAS DE RISCO (SGB / CPRM)
    riscos_vistos = set()
    linhas.append("\n-- 3. ÁREAS DE RISCO (SGB / CPRM)")
    for i, feat in enumerate(carregar_features("areas_risco_jm.geojson"), start=1):
        props = feat.get("properties") or {}
        geom = feat.get("geometry")
        if not geom or geom.get("type") not in ("Polygon", "MultiPolygon"):
            continue

        local = (props.get("LOCAL") or "").strip()
        descricao_orig = (props.get("DESCRICAO") or "").strip()
        num_setor = (props.get("NUM_SETOR") or f"SR_{i:02d}").strip()

        if local and descricao_orig:
            desc = f"{local} - {descricao_orig}"
        elif local:
            desc = f"{num_setor} - {local}"
        else:
            desc = f"Área de risco {num_setor}"

        tipo = normalizar_tipo_risco(props.get("TIPOLOGIA") or props.get("tipo"))
        nivel = normalizar_nivel(props.get("GRAU_RISCO") or props.get("nivel"))

        chave = (num_setor.lower(), desc.lower())
        if chave in riscos_vistos:
            continue
        riscos_vistos.add(chave)

        geom_json = esc(json.dumps(geom, ensure_ascii=False))
        linhas.append(
            f"INSERT INTO area_risco (descricao, tipo, nivel, geom) VALUES ("
            f"'{esc(desc[:120])}', '{esc(tipo[:40])}', '{nivel}', "
            f"ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Force2D(ST_SetSRID(ST_GeomFromGeoJSON('{geom_json}'), 4326))), 3))"
            f");"
        )

    linhas.extend(
        [
            "",
            "-- Reassocia as ocorrências do seed aos polígonos reais pelo gatilho espacial",
            "UPDATE ocorrencia SET geom = geom;",
            "",
            "COMMIT;",
            "",
        ]
    )

    SQL_OUT.parent.mkdir(parents=True, exist_ok=True)
    SQL_OUT.write_text("\n".join(linhas), encoding="utf-8")
    print(
        f"Gerado {SQL_OUT} com {len(bairros_vistos)} setores/bairros, "
        f"{len(unidades_vistas)} unidades e {len(riscos_vistos)} áreas de risco."
    )


if __name__ == "__main__":
    gerar_sql()