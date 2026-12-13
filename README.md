# GeoZeladoria 🗺️

**Sistema de Banco de Dados Geográfico para mapeamento de ocorrências urbanas**
Projeto Prático – CSI803 Banco de Dados Geográficos

---

## O problema

Prefeituras recebem diariamente reclamações sobre problemas urbanos – buracos, iluminação
apagada, lixo acumulado, alagamentos, árvores caídas. Normalmente esses registros chegam por
telefone ou planilhas, **sem localização estruturada**, o que impede responder perguntas
simples como:

- Quais bairros concentram mais problemas (por km²)?
- Quais ocorrências estão dentro de **áreas de risco** (alagamento / deslizamento) e devem ter prioridade?
- Qual **unidade de atendimento** está mais perto de cada ocorrência?
- O que foi registrado num raio de *X* metros de um ponto?

O **GeoZeladoria** armazena as ocorrências como **pontos georreferenciados** num banco
PostgreSQL + PostGIS, relaciona-as espacialmente com bairros, áreas de risco e unidades de
atendimento, e exibe tudo num **mapa web interativo**.

## Stack

| Camada     | Tecnologia                                   |
|------------|----------------------------------------------|
| SGBD       | PostgreSQL 16 + **PostGIS 3.4**              |
| Backend    | Python 3.12 + FastAPI + psycopg 3            |
| Frontend   | HTML/CSS/JavaScript + **Leaflet** (mapas)    |
| Ambiente   | Docker + Docker Compose                      |

## Como executar

### Opção 1 – Docker (recomendado)

Pré-requisito: [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
git clone https://github.com/<usuario>/geozeladoria.git
cd geozeladoria
cp .env.example .env          # opcional: ajuste portas/senhas
docker compose up --build
```

- Mapa: <http://localhost:8000>
- Documentação da API (Swagger): <http://localhost:8000/docs>

Os scripts de `db/init/` (esquema, visões e dados de exemplo) rodam **apenas na primeira
criação** do banco. Para recriar o banco do zero:

```bash
docker compose down -v && docker compose up --build
```

### Opção 2 – Sem Docker

1. Instale PostgreSQL 16 com PostGIS e crie o banco:
   ```bash
   createdb geozeladoria
   for f in db/init/*.sql; do psql -d geozeladoria -f "$f"; done
   ```
2. Rode a API:
   ```bash
   cd backend
   python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   export DATABASE_URL=postgresql://usuario:senha@localhost:5432/geozeladoria
   uvicorn app.main:app --reload
   ```

## Estrutura do repositório

```
geozeladoria/
├── db/init/              # SQL executado na criação do banco
│   ├── 01_schema.sql     # tabelas, tipos, índices GiST, gatilhos espaciais
│   ├── 02_views.sql      # visões com consultas espaciais (estatísticas, KNN)
│   ├── 03_seed.sql       # ocorrências de exemplo FICTÍCIAS
│   ├── 04_dados_reais.sql# setores (IBGE), áreas de risco (SGB) e unidades (OSM)
│   └── 05_limite_consultas.sql # limite municipal, restrições espaciais, visões C8/C10
├── backend/app/
│   ├── main.py           # aplicação FastAPI (serve API + frontend)
│   ├── db.py             # pool de conexões e geração de GeoJSON
│   ├── schemas.py        # modelos de entrada (Pydantic)
│   └── routers/
│       ├── camadas.py    # camadas do mapa em GeoJSON
│       ├── ocorrencias.py# CRUD de ocorrências + validação no município
│       ├── cadastros.py  # CRUD de unidades e áreas de risco
│       └── consultas.py  # consultas espaciais C5–C10 e estatísticas
├── frontend/             # interface web com Leaflet
├── dados/                # scripts de importação de dados reais
├── docs/
│   ├── PLANO.md          # divisão de tarefas, cronograma, roteiro do vídeo
│   └── MODELAGEM.md      # modelo conceitual/lógico e relações espaciais
└── docker-compose.yml
```

## Funcionalidades do mapa

- Camadas: limite municipal, setores censitários (coroplético por ocorrências/km²), áreas de
  risco, unidades de atendimento e ocorrências, com filtros por categoria e status.
- **Nova ocorrência:** clicar no mapa abre o formulário; o banco recusa pontos fora do município.
- **Busca por raio (C5):** clicar no mapa e listar as ocorrências a até X m.
- **Desenhar área (C9):** marcar os vértices de um polígono e listar as ocorrências dentro dele.
- **Mapa de calor** das pendências e **hotspots** por DBSCAN (C7).
- **Cobertura das unidades (C6):** buffers de atendimento e ocorrências descobertas.
- **Perto de área de risco (C10):** ocorrências a até 100 m de uma área de risco.
- **Popup da ocorrência:** alterar status, editar descrição e excluir.
- **Painel de estatísticas** (Chart.js) com o ranking de setores por pendências (C8).

## API (v1.0)

Documentação completa e testável em <http://localhost:8000/docs> (Swagger).

| Método | Rota | Descrição |
|--------|------|-----------|
| GET | `/api/health` | Status da API e versão do PostGIS |
| GET | `/api/categorias` | Categorias de ocorrência |
| GET | `/api/camadas/{limite,bairros,ocorrencias,unidades,areas-risco}` | Camadas em GeoJSON |
| GET | `/api/validar-ponto?lat=&lon=` | O ponto está dentro do município? (`ST_Within`) |
| GET/POST | `/api/ocorrencias` · `/api/ocorrencias/{id}` | Detalhe e cadastro |
| PUT/DELETE | `/api/ocorrencias/{id}` | Edição (inclusive mover o ponto) e exclusão |
| PATCH | `/api/ocorrencias/{id}/status` | Atualiza o status |
| GET/POST/PUT/DELETE | `/api/unidades` · `/api/areas-risco` | CRUD de unidades (ponto) e áreas de risco (polígono GeoJSON) |
| GET | `/api/consultas/raio` | C5 – ocorrências num raio (`ST_DWithin` com geography) |
| GET | `/api/consultas/cobertura` · `/descobertas` | C6 – buffers das unidades e ocorrências descobertas |
| GET | `/api/consultas/clusters` · `/calor` | C7 – hotspots (`ST_ClusterDBSCAN`) e pontos do mapa de calor |
| GET | `/api/consultas/ranking-bairros` | C8 – setores por pendências e prazo vencido |
| POST | `/api/consultas/poligono` | C9 – ocorrências dentro de um polígono (`ST_GeomFromGeoJSON` + `ST_Within`) |
| GET | `/api/consultas/distancia-risco` | C10 – distância até a área de risco mais próxima |
| GET | `/api/consultas/estatisticas` | Totais por categoria, status e mês |

## Equipe

| Integrante | Responsabilidade                                   |
|------------|----------------------------------------------------|
| Rian Vaz Mauricio   | Fundação: problema, modelagem, banco, arquitetura  |
| Vitor de Souza Leite   | Dados reais: aquisição, tratamento e carga         |
| Vitor Gomes Ferreira | Backend: consultas espaciais C6–C10, CRUD, validação e estatísticas |
| Vitor Gomes Ferreira / Gustavo Dias Miranda | Frontend: interações no mapa e visualizações; vídeo |

Detalhes em [docs/PLANO.md](docs/PLANO.md). Regras de colaboração em [CONTRIBUTING.md](CONTRIBUTING.md).

> ⚠️ Os setores, as áreas de risco e as unidades são **dados reais** (IBGE 2022, SGB/CPRM e
> OpenStreetMap, ver `dados/README.md`). As **ocorrências** de `03_seed.sql` são **fictícias**
> (pontos aleatórios para demonstração); as que caíram fora do limite municipal são removidas
> pelo `05_limite_consultas.sql`.
