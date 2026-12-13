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
│   └── 03_seed.sql       # dados de exemplo FICTÍCIOS
├── backend/app/
│   ├── main.py           # aplicação FastAPI (serve API + frontend)
│   ├── db.py             # pool de conexões e geração de GeoJSON
│   ├── schemas.py        # modelos de entrada (Pydantic)
│   └── routers/
│       ├── camadas.py    # camadas do mapa em GeoJSON
│       ├── ocorrencias.py# cadastro/atualização de ocorrências
│       └── consultas.py  # consultas espaciais
├── frontend/             # interface web com Leaflet
├── dados/                # scripts de importação de dados reais
├── docs/
│   ├── PLANO.md          # divisão de tarefas, cronograma, roteiro do vídeo
│   └── MODELAGEM.md      # modelo conceitual/lógico e relações espaciais
└── docker-compose.yml
```

## API (v0.1)

| Método | Rota                                   | Descrição                                       |
|--------|----------------------------------------|-------------------------------------------------|
| GET    | `/api/health`                          | Status da API e versão do PostGIS               |
| GET    | `/api/categorias`                      | Categorias de ocorrência                        |
| GET    | `/api/camadas/bairros`                 | Bairros + estatísticas (GeoJSON)                |
| GET    | `/api/camadas/ocorrencias`             | Ocorrências (filtros: `categoria_id`, `status`, `bairro_id`) |
| GET    | `/api/camadas/unidades`                | Unidades de atendimento                         |
| GET    | `/api/camadas/areas-risco`             | Áreas de risco                                  |
| POST   | `/api/ocorrencias`                     | Cadastra ocorrência (`latitude`, `longitude`, `categoria_id`, `descricao`) |
| PATCH  | `/api/ocorrencias/{id}/status`         | Atualiza status                                 |
| GET    | `/api/consultas/raio?lat=&lon=&raio_m=`| Ocorrências num raio (metros)                   |

## Equipe

| Integrante | Responsabilidade                                   |
|------------|----------------------------------------------------|
| Rian Vaz Mauricio   | Fundação: problema, modelagem, banco, arquitetura  |
| Vitor de Souza Leite   | Dados reais: aquisição, tratamento e carga         |
| _Nome 3_   | Backend: consultas espaciais e regras de negócio   |
| _Nome 4_   | Frontend: interações no mapa e visualizações       |

Detalhes em [docs/PLANO.md](docs/PLANO.md). Regras de colaboração em [CONTRIBUTING.md](CONTRIBUTING.md).

> ⚠️ Os dados de `03_seed.sql` são **fictícios** (bairros gerados por Diagrama de Voronoi)
> e servem só para desenvolvimento. Os dados reais são carregados pelos scripts de `dados/`.
