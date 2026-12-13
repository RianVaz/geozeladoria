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

## 5. Limite municipal, integridade espacial e consultas C6–C10

Script `db/init/05_limite_consultas.sql` (roda depois da carga dos dados reais).

**Nova classe: `limite_municipio`** (geo-objeto polígono, `geometry(MultiPolygon, 4326)`),
derivada dos 122 setores censitários por **união** (`ST_Union`) – uma operação do diagrama de
transformação. Área resultante: 99,2 km² (a área oficial de João Monlevade é ≈ 99,2 km²).

**Restrições de integridade espaciais** (aula 9) implementadas no banco:

| Restrição | Como |
|---|---|
| Polígonos válidos (anéis fechados, sem auto-interseção) | `CHECK (ST_IsValid(geom))` em `bairro`, `area_risco` e `limite_municipio` |
| Ocorrência **está contida em** Município | gatilho `tg_a_ocorrencia_valida_limite`: `ST_Within(ocorrencia, limite)`, senão erro (cadastro e edição) |
| Unidade de atendimento **está contida em** Município | gatilho `tg_a_unidade_valida_limite` (`ST_Within`) |
| Ocorrência **está contida em** Bairro | gatilho `tg_ocorrencia_define_bairro` (`ST_Covers`) – já existia |
| Tipo e SRID da geometria | colunas tipadas `geometry(Point|MultiPolygon, 4326)` |

As 11 ocorrências **fictícias** do seed que caíram fora do limite real foram removidas antes de
criar o gatilho, para que a restrição valha para toda a tabela.

**Visões e consultas novas**

| Consulta | Onde | Funções PostGIS |
|---|---|---|
| C6 cobertura das unidades e ocorrências descobertas | `/api/consultas/cobertura`, `/descobertas` | `ST_Buffer` em UTM 23S (`ST_Transform(…, 31983)`), `ST_Union`, `ST_Intersection`, `NOT ST_DWithin` (geography) |
| C7 hotspots | `/api/consultas/clusters` | `ST_ClusterDBSCAN` (em metros, UTM 23S), `ST_ConvexHull`, `ST_Collect` |
| C8 ranking de setores | visão `vw_ranking_bairros` | junção espacial `ST_Covers(setor, ocorrência)` + prazo da categoria |
| C9 ocorrências num polígono desenhado | `POST /api/consultas/poligono` | `ST_GeomFromGeoJSON`, `ST_MakeValid`, `ST_Within` |
| C10 distância à área de risco mais próxima | visão `vw_ocorrencia_risco` | KNN `<->`, `ST_Distance` (geography) |

## 6. Conferência com o mapeamento conceitual-físico (aula 10)

| Etapa da aula | Situação no GeoZeladoria |
|---|---|
| 1. Classe → relação com a representação simplificada e chave | Bairro, Área de risco, Limite → `MultiPolygon`; Ocorrência, Unidade → `Point`; Categoria → tabela convencional. Chave artificial `SERIAL` em todas |
| 3. Associação 1:N → chave estrangeira no lado N | `ocorrencia.categoria_id → categoria` |
| Relacionamento espacial topológico → restrição de integridade (e não FK) | "contido em" Bairro e Município resolvidos por geometria (`ST_Covers` / `ST_Within`) em gatilhos; `bairro_id` é só um cache preenchido pelo gatilho |
| Relacionamentos espaciais métricos | "mais próxima de" (KNN) e "a até X m" (`ST_DWithin`) ficam em visões/consultas, sem coluna |
| 8. Atributos com domínio | `ENUM status_ocorrencia` e `nivel_risco`, `CHECK` em população, prazo e datas |
| 9. Restrições de integridade espaciais | ver seção 5 |
| Projeto lógico: lista de métodos (diagrama de transformação) | `ST_Union` (limite), `ST_Buffer` (cobertura), `ST_ClusterDBSCAN` (hotspots), `ST_Area`/densidade (coroplético) |

> Não há diagrama OMT-G desenhado para este projeto (a modelagem OMT-G entregue antes pelo
> grupo é de outro sistema). Se o professor cobrar, as tabelas acima servem de base para
> desenhar as classes (Município, Setor, Área de risco = polígono; Ocorrência, Unidade = ponto;
> Categoria = convencional) e as operações de transformação.
