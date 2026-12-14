# Plano do Projeto – GeoZeladoria

## 1. Escopo

**Objetivo:** permitir que a prefeitura (e cidadãos) registrem problemas urbanos num mapa e
que gestores analisem espacialmente onde estão os problemas, quais são prioritários e quem
deve atendê-los.

**Área de estudo:** João Monlevade/MG (configurável – basta trocar os dados e o `CENTRO` em
`frontend/js/app.js`).

**Requisitos da disciplina × como atendemos**

| Requisito                                              | Atendimento                                     |
|--------------------------------------------------------|-------------------------------------------------|
| SGBD com extensão geográfica                           | PostgreSQL + PostGIS                            |
| Interface própria (não CLI, não a interface do SGBD)   | Aplicação web (FastAPI + Leaflet)               |
| Exibição de dados geográficos em mapa (obrigatório)    | Mapa com 4 camadas, coroplético, popups         |
| Entrada/tratamento de dados (opcional)                 | Cadastro de ocorrências + scripts de ETL        |
| Código no GitHub / entrega no Moodle                   | PDF com o link do repositório no final          |
| Apresentação/vídeo ≤ 10 min                            | Roteiro na seção 5                              |

## 2. Consultas espaciais (o "coração" do SBDG)

| #  | Pergunta                                                   | Recurso PostGIS                          | Status / Responsável |
|----|------------------------------------------------------------|------------------------------------------|----------------------|
| C1 | Em que bairro está a ocorrência?                           | `ST_Covers` (gatilho)                    | ✅ Pronto (I1)       |
| C2 | Área e densidade de ocorrências por bairro                 | `ST_Area` + `ST_Transform` (UTM 23S)     | ✅ Pronto (I1)       |
| C3 | A ocorrência está em área de risco?                        | `ST_Intersects`                          | ✅ Pronto (I1)       |
| C4 | Unidade de atendimento mais próxima                        | KNN `<->` + `ST_Distance` (geography)    | ✅ Pronto (I1)       |
| C5 | Ocorrências num raio de X m                                | `ST_DWithin` (geography)                 | ✅ Modelo (I1)       |
| C6 | Área de cobertura das unidades (ex.: 1 km) e ocorrências descobertas | `ST_Buffer`, `NOT ST_DWithin`  | ✅ Pronto (I3)     |
| C7 | Agrupamentos (hotspots) de ocorrências                     | `ST_ClusterDBSCAN`                       | ✅ Pronto (I3)     |
| C8 | Ranking de bairros por pendências / prazo vencido          | junção espacial + agregação              | ✅ Pronto (I3)     |
| C9 | Ocorrências dentro de um polígono desenhado pelo usuário   | `ST_GeomFromGeoJSON` + `ST_Within`       | ✅ Pronto (I3 + I4)  |
| C10| Distância de cada ocorrência à área de risco mais próxima | KNN `<->` + `ST_Distance`                          | ✅ Pronto (I3)     |

## 3. Divisão de tarefas

### Integrante 1 – Fundação e arquitetura *(parte inicial – ENTREGUE nesta versão)*
- [x] Definição do problema, escopo e requisitos
- [x] Modelagem conceitual, lógica e física (`docs/MODELAGEM.md`, `db/init/01_schema.sql`)
- [x] Índices espaciais GiST e gatilhos espaciais
- [x] Visões com consultas C1–C4
- [x] Dados de exemplo para a equipe desenvolver sem depender dos dados reais
- [x] Ambiente Docker (banco + API) reproduzível
- [x] Esqueleto da API (camadas GeoJSON, cadastro, consulta por raio como modelo)
- [x] Esqueleto do mapa (camadas, legenda, filtros, popups)
- [x] Repositório GitHub, README, regras de colaboração
- [ ] Revisar Pull Requests e integrar as partes
- [ ] No vídeo: problema + arquitetura + modelo de dados

### Integrante 2 – Dados reais (aquisição, tratamento e carga)
- [x] Limites dos bairros: Prefeitura ou IBGE (malha de setores censitários / bairros do Censo 2022)
- [x] Unidades de atendimento e pontos de interesse: OpenStreetMap (Overpass / Geofabrik) ou levantamento próprio
- [x] Áreas de risco: Serviço Geológico do Brasil (setorização de áreas de risco) ou Defesa Civil municipal
- [x] Scripts de importação em `dados/` (ogr2ogr / shp2pgsql / Python) – ver `dados/README.md`
- [x] Tratamento: reprojeção (SIRGAS 2000 → WGS 84), `ST_MakeValid`, remoção de duplicatas, `ST_Multi`
- [x] Gerar `db/init/04_dados_reais.sql` (ou script) substituindo o seed fictício
- [ ] No vídeo: origem e tratamento dos dados

### Integrante 3 – Backend e consultas espaciais
- [x] Implementar consultas C6–C10 em `backend/app/routers/consultas.py`
- [x] CRUD completo de ocorrências (editar, excluir) e de unidades/áreas de risco
- [x] Validar que a ocorrência está dentro do município (`ST_Within` no limite)
- [x] Endpoint de estatísticas (totais por categoria, status, mês)
- [x] Documentar endpoints no Swagger (descrições, exemplos)
- [ ] No vídeo: explicar 2–3 consultas espaciais com o SQL

### Integrante 4 – Frontend e visualização
- [x] Cadastro de ocorrência clicando no mapa (formulário → `POST /api/ocorrencias`)
- [x] Consulta por raio: clicar, desenhar círculo e listar resultados (`/api/consultas/raio`)
- [x] Mapa de calor (Leaflet.heat) e visualização de clusters (C7)
- [x] Desenhar polígono para consulta – C9 (ferramenta própria: o Leaflet.draw 1.0.4 não registra cliques com o Leaflet 1.9)
- [x] Painel de estatísticas com gráficos (Chart.js)
- [x] Alterar status de uma ocorrência pelo popup
- [ ] Edição final do vídeo
- [ ] No vídeo: demonstração do sistema

## 4. Cronograma sugerido

| Semana | Entregas                                                                 |
|--------|--------------------------------------------------------------------------|
| 1      | ✅ Base do projeto no GitHub (I1). Todos rodam o projeto localmente.      |
| 2      | Dados reais carregados (I2); consultas C6–C8 (I3); cadastro e raio no mapa (I4) |
| 3      | Consultas C9–C10, heatmap, gráficos; integração e correções              |
| 4      | Congelamento do código, testes, gravação e edição do vídeo, entrega no Moodle |

## 5. Roteiro do vídeo (máx. 10 min)

| Tempo        | Conteúdo                                                        | Quem |
|--------------|-----------------------------------------------------------------|------|
| 0:00 – 1:30  | Problema e motivação; perguntas que o sistema responde          | I1   |
| 1:30 – 3:00  | Arquitetura (PostGIS ↔ API ↔ Leaflet) e modelo de dados         | I1   |
| 3:00 – 4:30  | Dados: origem, tratamento, SRIDs                                | I2   |
| 4:30 – 6:30  | Consultas espaciais (mostrar SQL e resultado no mapa)           | I3   |
| 6:30 – 9:15  | Demonstração: navegar camadas, cadastrar, filtrar, raio, heatmap| I4   |
| 9:15 – 10:00 | Conclusão, limitações e trabalhos futuros                       | I1   |

## 6. Checklist de entrega
- [ ] `docker compose up --build` funciona num clone limpo
- [x] README com nomes da equipe e instruções atualizadas (conferir os papéis na tabela Equipe)
- [x] Dados reais carregados e fontes citadas
- [ ] PDF no Moodle com o link do GitHub **no final** (exigência do professor); um integrante envia, sem deixar como rascunho
- [ ] Vídeo ≤ 10 min (link no README)
