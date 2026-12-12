# Modelagem do Banco de Dados Geográfico

## 1. Modelo conceitual

Entidades com componente espacial (geo-objetos) e alfanuméricas:

| Entidade              | Geometria      | Descrição                                       |
|-----------------------|----------------|-------------------------------------------------|
| Bairro                | MultiPolygon   | Divisão territorial do município                |
| Área de risco         | MultiPolygon   | Região sujeita a alagamento ou deslizamento     |
| Unidade de atendimento| Point          | Órgão/base que atende ocorrências               |
| Ocorrência            | Point          | Problema urbano registrado                      |
| Categoria             | –              | Tipo de problema (cor no mapa, prazo de atendimento) |

### Relacionamentos

| Relacionamento                          | Tipo        | Como é obtido                                   |
|-----------------------------------------|-------------|-------------------------------------------------|
| Ocorrência **pertence a** Categoria     | convencional (N:1) | chave estrangeira `categoria_id`         |
| Ocorrência **está contida em** Bairro   | espacial topológico (N:1) | `ST_Covers(bairro.geom, ocorrencia.geom)` – materializado em `bairro_id` por gatilho |
| Ocorrência **intersecta** Área de risco | espacial topológico (N:M) | `ST_Intersects` – calculado na visão     |
| Ocorrência **mais próxima de** Unidade  | espacial métrico (N:1)    | KNN `ORDER BY geom <-> geom LIMIT 1`     |
| Área de risco **sobrepõe** Bairro       | espacial topológico (N:M) | `ST_Intersects` / `ST_Intersection`      |

## 2. Diagrama (lógico)

```mermaid
erDiagram
    CATEGORIA ||--o{ OCORRENCIA : classifica
    BAIRRO    ||--o{ OCORRENCIA : "contém (ST_Covers)"
    AREA_RISCO }o--o{ OCORRENCIA : "intersecta (ST_Intersects)"
    UNIDADE_ATENDIMENTO ||--o{ OCORRENCIA : "mais próxima (KNN)"

    BAIRRO {
        int id PK
        varchar nome
        int populacao
        geometry geom "MultiPolygon, 4326"
    }
    CATEGORIA {
        int id PK
        varchar nome
        char cor
        int prazo_dias
    }
    OCORRENCIA {
        int id PK
        int categoria_id FK
        int bairro_id FK "preenchido por gatilho"
        text descricao
        enum status "aberta | em_andamento | resolvida"
        timestamptz data_registro
        timestamptz data_resolucao
        geometry geom "Point, 4326"
    }
    UNIDADE_ATENDIMENTO {
        int id PK
        varchar nome
        varchar tipo
        geometry geom "Point, 4326"
    }
    AREA_RISCO {
        int id PK
        varchar descricao
        varchar tipo "alagamento | deslizamento"
        enum nivel "baixo | medio | alto"
        geometry geom "MultiPolygon, 4326"
    }
```

## 3. Decisões de projeto

**Sistemas de referência (SRID)**
- **4326 (WGS 84)** para armazenamento: é o que o Leaflet/GeoJSON usa, sem conversões na exibição.
- **31983 (SIRGAS 2000 / UTM zona 23S)** para medir **áreas** em m²/km² (`ST_Transform`) –
  João Monlevade está na zona 23S.
- **geography** para **distâncias e raios** em metros (`geom::geography`), com índice GiST próprio.
- Dados oficiais brasileiros costumam vir em **SIRGAS 2000 (4674)**; devem ser reprojetados para 4326 na carga.

**Índices:** GiST (R-Tree) em todas as colunas geométricas, além de índice em
`(geom::geography)` para `ST_DWithin` em metros.

**Integridade espacial**
- Tipos geométricos restritos (`geometry(Point,4326)`, `geometry(MultiPolygon,4326)`) –
  o banco rejeita geometria de outro tipo/SRID.
- Gatilho `tg_ocorrencia_define_bairro`: associa automaticamente o bairro ao inserir/mover um ponto.
- Gatilho `tg_ocorrencia_data_resolucao`: preenche a data de resolução ao mudar o status.

**Visões**
- `vw_bairro_estatisticas` – área, total, pendentes e densidade por bairro (coroplético do mapa).
- `vw_ocorrencia_detalhe` – categoria, bairro, flag de área de risco, unidade mais próxima e distância.

## 4. Exemplos de consultas

```sql
-- Ocorrências pendentes dentro de áreas de risco alto
SELECT o.id, o.categoria, o.bairro, r.descricao
  FROM vw_ocorrencia_detalhe o
  JOIN area_risco r ON ST_Intersects(r.geom, o.geom)
 WHERE r.nivel = 'alto' AND o.status <> 'resolvida';

-- Porcentagem da área de cada bairro em área de risco
SELECT b.nome,
       ROUND((100 * SUM(ST_Area(ST_Transform(ST_Intersection(b.geom, r.geom), 31983)))
              / ST_Area(ST_Transform(b.geom, 31983)))::numeric, 1) AS pct_risco
  FROM bairro b JOIN area_risco r ON ST_Intersects(b.geom, r.geom)
 GROUP BY b.id ORDER BY pct_risco DESC;

-- Ocorrências a até 500 m de um ponto
SELECT id, categoria
  FROM vw_ocorrencia_detalhe
 WHERE ST_DWithin(geom::geography, ST_SetSRID(ST_MakePoint(-43.1735, -19.8126), 4326)::geography, 500);
```
