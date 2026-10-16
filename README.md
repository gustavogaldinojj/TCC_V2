# EcoSmart Monitor

Plataforma inteligente de monitoramento ambiental com foco exclusivo no
território brasileiro — queimadas, hidrologia e desmatamento — desenvolvida
como Trabalho de Conclusão de Curso em Ciência da Computação.

## Objetivos

Coletar dados ambientais reais de APIs públicas, processá-los por bots
especializados com IA, classificar situações de risco com critérios
documentados e configuráveis, apresentar tudo em um dashboard interativo, e
permitir consultas em linguagem natural a um chatbot que usa exclusivamente
dados reais armazenados no banco.

## Tecnologias

- **Backend**: Python 3.12, FastAPI, SQLAlchemy, Alembic, PostgreSQL/PostGIS,
  Pandas, HTTPX, APScheduler, Pytest.
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Recharts, Leaflet,
  Axios, React Router, Lucide.
- **IA**: Google AI Studio / Gemini API.
- **Infraestrutura**: Docker, Docker Compose.

## Arquitetura

Ver [`docs/architecture.md`](docs/architecture.md).

## Estrutura de diretórios

```
ecosmart-monitor/
├── backend/            # API FastAPI, integrações, bots, IA
├── frontend/           # SPA React/Vite/TS
├── database/init/      # Scripts de inicialização do PostgreSQL
├── docs/               # Documentação técnica
├── docker-compose.yml
└── .env.example
```

## Fontes de dados

| Categoria | Fonte | Chave necessária |
|---|---|---|
| Queimadas | [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/api/) | `NASA_FIRMS_MAP_KEY` |
| Hidrologia | [Open-Meteo Flood API](https://open-meteo.com/en/docs/flood-api) | não obrigatória |
| Desmatamento | [Global Forest Watch](https://data.globalforestwatch.org/api/search/definition/) | `GFW_API_KEY` |

Detalhes completos em [`docs/api-integrations.md`](docs/api-integrations.md).

## Como executar

```bash
cp .env.example .env
# edite o .env com suas chaves
docker compose up --build
```

- Frontend: http://localhost:5173
- Documentação da API (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

Encerrar: `docker compose down`

### Produção (Neon) vs. desenvolvimento local

O projeto conecta por padrão no banco de produção na nuvem (Neon). Para
desenvolver sem acumular dados de teste lá, há um modo local com um
Postgres descartável subido pelo próprio `docker-compose.yml`. Os pontos
de alternância estão marcados com `>>> MODO LOCAL <<<` no `.env` e no
`docker-compose.yml` (comente/descomente os dois lados juntos: a linha de
`DATABASE_URL` no `.env`, e o serviço `postgres` + `depends_on` + volume
no `docker-compose.yml`).

Instruções detalhadas em [`docs/installation.md`](docs/installation.md).

## Metodologia de classificação de risco

O sistema **não usa limiares universais inventados**. Toda regra é
documentada, versionada e referencia uma fonte científica/institucional.
Ver [`docs/risk-methodology.md`](docs/risk-methodology.md).

## Testes

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

Os testes cobrem: filtro geográfico do Brasil, parsing/normalização da
integração NASA FIRMS, comportamento de "não configurada" da integração GFW,
e lógica de análise do bot de queimadas — todos com mocks, sem exigir chaves
pagas.

## Segurança

- Nenhuma chave de API é exposta no frontend ou nos logs.
- O modelo Gemini nunca executa SQL arbitrário nem acessa o banco diretamente.
- Endpoints administrativos (`/api/v1/admin/*`) exigem o header `X-Admin-Token`.
- `.env` nunca deve ser versionado (já incluído no `.gitignore`).

## Limitações conhecidas

- A integração com o Global Forest Watch exige API key própria (cadastro
  gratuito); sem ela, a categoria de desmatamento permanece vazia, e isso é
  sinalizado explicitamente na interface — nenhum dado é simulado.
- Os pontos de monitoramento hidrológico atuais são uma lista inicial
  ilustrativa (5 pontos em grandes bacias), não uma cobertura completa da
  hidrografia brasileira.
- As regras de classificação de risco são marcadas como **experimentais**
  até validação por um especialista de domínio — ver
  `docs/risk-methodology.md`.
- Validação geográfica usa bounding box como pré-filtro sempre, e polígono
  oficial do Brasil (shapely) quando o GeoJSON correspondente está presente;
  caso contrário, o método usado é registrado em cada registro
  (`geo_validation_method`).

## O que foi efetivamente verificado nesta entrega

- ✅ Backend: 9 testes automatizados executados com `pytest`, todos passando.
- ✅ Frontend: `tsc -b` (checagem de tipos) e `vite build` (build de produção)
  executados com sucesso, sem erros.
- ⚠️ Não foi possível, neste ambiente de geração, executar
  `docker compose up --build` de ponta a ponta (sem acesso a um daemon
  Docker completo com rede externa liberada para todos os registries).
  Recomenda-se rodá-lo no seu ambiente antes da apresentação do TCC e
  reportar quaisquer ajustes necessários.
