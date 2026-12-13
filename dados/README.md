# Dados Reais – GeoZeladoria (João Monlevade/MG)

Esta pasta reúne os dados geográficos reais utilizados no sistema e os scripts de aquisição, tratamento e geração do arquivo de carga `db/init/04_dados_reais.sql`.

## Fontes utilizadas

| Camada | Tabela no PostGIS | Origem | Feições | SRID original → destino |
| :--- | :--- | :--- | :---: | :--- |
| Divisão territorial (Setores Censitários) | `bairro` | IBGE – Malha de Setores Censitários do Censo 2022 (`MG_setores_CD2022`, filtro `CD_MUN = '3136207'`) | 122 | `EPSG:4674` (SIRGAS 2000) → `EPSG:4326` |
| Áreas de risco geológico | `area_risco` | Serviço Geológico do Brasil (SGB/CPRM) – Setorização de risco alto e muito alto de João Monlevade (`MG_JOMON_SR_PRM_atualizado.shp`) | 22 | `EPSG:4674` / UTM 23S → `EPSG:4326` |
| Unidades de atendimento | `unidade_atendimento` | OpenStreetMap (Overpass API – órgãos públicos, saúde, segurança e defesa civil em João Monlevade) | 11 | `EPSG:4326` → `EPSG:4326` |

> **Observação sobre a camada de bairros:** João Monlevade (`3136207`) não consta na malha oficial de bairros do IBGE (Censo 2022) e possui o campo `NM_BAIRRO` nulo nos setores censitários. Por isso, foram utilizados os 122 setores censitários oficiais do município, identificados por código do setor e situação (`Urbana` / `Rural`).

## Tratamento aplicado

1. **Filtragem e reprojeção (QGIS):** recorte para o município de João Monlevade (`CD_MUN = '3136207'`) e reprojeção de `EPSG:4674` (SIRGAS 2000) para `EPSG:4326` (WGS 84), compatível com o banco e com o Leaflet. As medidas de área e distância no PostGIS utilizam `EPSG:31983` (SIRGAS 2000 / UTM 23S).
2. **Padronização de atributos (`dados/gerar_sql.py`):**
   - Mapeamento dos graus de risco do SGB (`Alto` e `Muito Alto`) para o `ENUM nivel_risco` do banco (`alto`).
   - Classificação da tipologia em `alagamento` ou `deslizamento`.
   - Remoção de duplicatas por nome/identificador.
3. **Validação geométrica no PostGIS:** uso de `ST_Force2D`, `ST_MakeValid`, `ST_CollectionExtract(..., 3)` e `ST_Multi` para garantir geometrias 2D válidas no tipo `MultiPolygon`.
4. **Reassociação espacial:** após substituir os dados fictícios do `03_seed.sql`, o script executa `UPDATE ocorrencia SET geom = geom;` para disparar o gatilho `tg_ocorrencia_define_bairro` e vincular as ocorrências existentes aos polígonos reais.

## Como reproduzir a carga

A partir da raiz do repositório:

```bash
# 1. Coletar unidades de atendimento do OpenStreetMap
python dados/coletar_osm.py

# 2. Gerar o script SQL de carga (lê os GeoJSONs de dados/raw/)
python dados/gerar_sql.py

# 3. Recriar o volume do banco no Docker para aplicar o 04_dados_reais.sql
docker compose down -v
docker compose up --build