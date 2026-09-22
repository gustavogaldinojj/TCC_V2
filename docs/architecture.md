# Arquitetura — EcoSmart Monitor

## Visão geral

```
[React/Vite/TS] ──HTTP──> [FastAPI] ──SQLAlchemy──> [PostgreSQL + PostGIS]
                                │
                                ├── Scheduler (APScheduler) → Integrações externas
                                │     (NASA FIRMS, Open-Meteo Flood, Global Forest Watch)
                                │
                                └── Bots especializados → Gemini (Google AI Studio)
```

## Camadas do backend

- **core/**: configuração (variáveis de ambiente), conexão com banco, logging.
- **integrations/**: um módulo por fonte externa, cada um implementando
  `BaseIntegration` (`is_configured()`, `coletar()`), nunca inventando
  dados quando a API está indisponível ou sem credenciais.
- **models/**: entidades SQLAlchemy, com UniqueConstraints para deduplicação
  e timestamps em UTC.
- **repositories/**: acesso a dados reutilizável (ex: upsert em lote
  ignorando duplicados).
- **services/**: orquestração da coleta (`coleta_service.py`), isolando
  falhas por fonte, e o seed de regras de risco.
- **bots/**: um bot por categoria ambiental + bot analítico consolidador +
  bot gerenciador (interface com o chatbot). Todos leem exclusivamente do
  banco — nunca chamam APIs externas diretamente durante uma análise.
- **ai/**: cliente do modelo Gemini, com instrução de sistema que proíbe
  invenção de dados e execução de SQL.
- **tasks/**: scheduler de coleta periódica, desacoplado das requisições
  de usuários.
- **api/v1/**: routers REST, organizados por domínio.

## Fluxo de dados

1. O scheduler dispara a coleta de cada fonte em intervalos independentes
   (configuráveis via `.env`).
2. Cada integração valida geograficamente os pontos (`utils/brazil_boundary.py`)
   antes de retornar os registros.
3. O `coleta_service` persiste os registros com `INSERT ... ON CONFLICT DO NOTHING`,
   evitando duplicidade, e registra o histórico em `coleta_execucoes`.
4. Os bots especializados leem os dados persistidos sob demanda (endpoints
   `/estatisticas`) ou quando o chatbot precisa de contexto.
5. O bot gerenciador identifica quais categorias a pergunta do usuário
   envolve, monta um contexto textual a partir de consultas fixas ao banco,
   e só então chama o Gemini — que nunca recebe acesso direto ao PostgreSQL.

## Frontend

SPA em React Router com 8 páginas (Sobre, Dashboard, Queimadas, Hidrologia,
Desmatamento, Chat, Relatórios, Configurações), consumindo a API via Axios,
com mapa Leaflet (camadas por categoria) e gráficos Recharts.

## Por que essa separação

- Cada bot/integração é testável isoladamente com mocks, sem depender de
  chaves pagas (ver `backend/app/tests/`).
- Uma falha em uma API externa nunca derruba as demais (isolamento por
  try/except em `coleta_service.executar_coleta`).
- A camada de IA nunca tem acesso de escrita nem consulta livre ao banco,
  reduzindo o risco de respostas fabricadas ou SQL injection via prompt.
