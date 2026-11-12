# Arquitetura — EcoSmart Monitor

## Visão geral

```
[React/Vite/TS] ──HTTP──> [FastAPI] ──SQLAlchemy──> [PostgreSQL + PostGIS]
                                │
                                ├── Scheduler (APScheduler) → Integrações externas
                                │     (NASA FIRMS, Open-Meteo Flood, Global Forest Watch)
                                │
                                ├── Endpoint de ingestão (push) → Sensor ESP32 próprio
                                │     (nível de água via ultrassônico, token por dispositivo)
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
   (configuráveis via `.env`). A coleta da Global Forest Watch é dividida
   em **5 consultas paralelas**, uma por região do Brasil (Norte, Nordeste,
   Centro-Oeste, Sudeste, Sul — `app/utils/regioes_brasil.py`), disparadas
   com `asyncio.gather`: uma região que falhar isoladamente não derruba as
   demais, porque o dataset raster-tile da GFW excede o timeout da API
   quando consultado para o país inteiro de uma vez.
2. Cada integração valida geograficamente os pontos (`utils/brazil_boundary.py`)
   antes de retornar os registros.
3. O `coleta_service` persiste os registros com `INSERT ... ON CONFLICT DO NOTHING`,
   evitando duplicidade, e registra o histórico em `coleta_execucoes`.
4. O sensor ESP32 de nível de água segue um fluxo diferente (push, não
   scheduler): ele mesmo envia leituras via `POST /api/v1/sensores/nivel-agua`,
   autenticado por um token de dispositivo gerado no cadastro
   (`SensorConfig`) — não depende do agendador periódico. Cada usuário
   logado cadastra os próprios sensores (vários por conta); o token
   identifica de qual sensor é cada leitura (`leituras_nivel_agua.sensor_id`).
5. Os bots especializados leem os dados persistidos sob demanda (endpoints
   `/estatisticas`) ou quando o chatbot precisa de contexto. Esses mesmos
   endpoints (e `/dashboard/summary`, `/mapa/ocorrencias`, e as listagens
   `/queimadas`, `/hidrologia`, `/desmatamento`) aceitam um parâmetro
   opcional `regiao`, filtrando por `latitude`/`longitude` dentro da bbox
   da região (mesmas bboxes usadas na coleta da GFW).
6. O bot gerenciador identifica quais categorias a pergunta do usuário
   envolve, monta um contexto textual a partir de consultas fixas ao banco,
   e só então chama o Gemini — que nunca recebe acesso direto ao PostgreSQL.

## Frontend

SPA em React Router com 10 páginas (Sobre, Escolher Região, Dashboard,
Queimadas, Hidrologia, Desmatamento, Sensor, Chat, Relatórios,
Configurações), consumindo a API via Axios, com mapa Leaflet (camadas por
categoria) e gráficos Recharts.

A página **Sobre** é uma landing page própria, sem a barra lateral do
sistema — apresenta o objetivo do projeto, as fontes de dados e a stack
tecnológica, com um botão que leva a **Escolher Região**. Essa escolha
(Norte/Nordeste/Centro-Oeste/Sudeste/Sul/Brasil todo) é salva no
`localStorage` do navegador (`hooks/useRegiao.ts`, sem conta de usuário
nem backend) e passa a ser exigida antes de acessar Dashboard/Queimadas/
Hidrologia/Desmatamento (`components/RegiaoGuard.tsx`) — as páginas
seguintes, o mapa e o dashboard filtram os dados automaticamente por essa
região, reaproveitando o parâmetro `regiao` já descrito no fluxo de dados
acima.

## Por que essa separação

- Cada bot/integração é testável isoladamente com mocks, sem depender de
  chaves pagas (ver `backend/app/tests/`).
- Uma falha em uma API externa nunca derruba as demais (isolamento por
  try/except em `coleta_service.executar_coleta`).
- A camada de IA nunca tem acesso de escrita nem consulta livre ao banco,
  reduzindo o risco de respostas fabricadas ou SQL injection via prompt.
