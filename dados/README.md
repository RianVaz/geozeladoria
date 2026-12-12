# Dados reais (Integrante 2)

Coloque os arquivos brutos (shapefile, GeoPackage, GeoJSON) em `dados/brutos/`
(pasta ignorada pelo Git) e os **scripts** de importação nesta pasta.

## Fontes sugeridas

| Camada                  | Fonte                                                                 |
|-------------------------|-----------------------------------------------------------------------|
| Bairros                 | Prefeitura municipal; IBGE – malhas do Censo 2022 (setores/bairros)   |
| Unidades de atendimento | OpenStreetMap (Overpass Turbo / Geofabrik) ou levantamento manual     |
| Áreas de risco          | Serviço Geológico do Brasil (SGB/CPRM) – setorização de risco; Defesa Civil |

Sempre registre no README principal a fonte e a data de cada dado.

## Exemplo de importação com ogr2ogr (GDAL)

```bash
# Importa um shapefile de bairros para uma tabela de staging, reprojetando para 4326
ogr2ogr -f PostgreSQL "PG:host=localhost dbname=geozeladoria user=geo password=geo" \
  dados/brutos/bairros.shp -nln stg_bairro -t_srs EPSG:4326 \
  -nlt PROMOTE_TO_MULTI -lco GEOMETRY_NAME=geom -overwrite
```

Depois, transfira para a tabela definitiva tratando a geometria:

```sql
TRUNCATE ocorrencia, bairro RESTART IDENTITY CASCADE;   -- remove dados fictícios

INSERT INTO bairro (nome, geom)
SELECT nome_bairro,                                     -- ajuste ao nome da coluna real
       ST_Multi(ST_CollectionExtract(ST_MakeValid(geom), 3))
  FROM stg_bairro;
```

> Com Docker, o `ogr2ogr` pode ser executado sem instalar o GDAL:
> `docker run --rm --network host -v "$PWD/dados:/dados" ghcr.io/osgeo/gdal:alpine-small-latest ogr2ogr ...`
