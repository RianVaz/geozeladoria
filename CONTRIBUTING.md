# Como colaborar

## Fluxo de trabalho (GitHub Flow)

1. Atualize sua `main`: `git checkout main && git pull`
2. Crie uma branch para a tarefa:
   `git checkout -b feature/<integrante>-<tarefa>` (ex.: `feature/i3-consulta-cobertura`)
3. Faça commits pequenos e descritivos (padrão *Conventional Commits*):
   - `feat: consulta de cobertura das unidades`
   - `fix: corrige SRID na importação de bairros`
   - `docs: atualiza README`
4. Envie: `git push -u origin feature/...`
5. Abra um **Pull Request** para `main` e peça revisão de pelo menos 1 colega.
6. Após aprovação, faça *merge* e apague a branch.

**Ninguém faz push direto na `main`** (ative a proteção de branch em
*Settings → Branches → Add rule*).

## Onde cada um mexe (evita conflitos)

| Integrante | Pastas principais                                     |
|------------|-------------------------------------------------------|
| I1         | `db/init/01_schema.sql`, `02_views.sql`, `docs/`, Docker |
| I2         | `dados/`, `db/init/04_*.sql`                           |
| I3         | `backend/app/routers/`, `backend/app/schemas.py`       |
| I4         | `frontend/`                                           |

Mudanças no esquema do banco (tabelas/colunas) devem ser combinadas com o I1 antes,
pois afetam todos.

## Antes de abrir o PR
- [ ] `docker compose down -v && docker compose up --build` sobe sem erro
- [ ] O mapa abre em http://localhost:8000 sem erros no console do navegador
- [ ] Endpoints novos aparecem em http://localhost:8000/docs
