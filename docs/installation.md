# Instalação e Execução — EcoSmart Monitor

## Pré-requisitos

- Docker e Docker Compose instalados (nenhuma outra dependência local é necessária).

## Passo a passo

1. Copie o arquivo de exemplo de variáveis de ambiente:
   ```bash
   cp .env.example .env
   ```
2. Edite o `.env` e preencha ao menos:
   - `DATABASE_URL` (connection string do Neon — veja a seção "Produção vs.
     desenvolvimento local" abaixo se quiser usar um Postgres local em vez disso)
   - `NASA_FIRMS_MAP_KEY` (opcional, mas necessária para dados reais de queimadas)
   - `GFW_API_KEY` (opcional, necessária para dados de desmatamento)
   - `GEMINI_API_KEY` (opcional, necessária para o chatbot usar IA generativa)
   - `API_ADMIN_TOKEN` (defina um token para os endpoints administrativos)

   O sistema funciona mesmo sem essas chaves — as integrações correspondentes
   aparecerão como "não configuradas" no dashboard, sem dados simulados.

3. Suba os serviços:
   ```bash
   docker compose up --build
   ```
4. Acesse:
   - Frontend: http://localhost:5173
   - API (Swagger): http://localhost:8000/docs
   - Health check: http://localhost:8000/api/v1/health

5. Para encerrar:
   ```bash
   docker compose down
   ```
   No modo local (ver abaixo), os dados do PostgreSQL persistem no volume
   `postgres_data` entre reinicializações; para apagar tudo, incluindo os
   dados: `docker compose down -v`. No modo produção (Neon), não há volume
   local — os dados ficam só na nuvem.

## Produção (Neon) vs. desenvolvimento local

Por padrão o projeto conecta no banco de produção na nuvem (Neon). Para
desenvolver sem encher esse banco compartilhado com dados de teste, existe
um modo local: um Postgres+PostGIS descartável, subido pelo próprio
`docker-compose.yml`.

Os pontos de alternância estão marcados com `>>> MODO LOCAL <<<` em dois
arquivos — comente/descomente os dois lados juntos:

- **`.env`**: a linha de `DATABASE_URL` ativa (comente a do Neon,
  descomente a local, ou vice-versa).
- **`docker-compose.yml`**: o serviço `postgres` inteiro, o `depends_on`
  do `backend`, e o volume `postgres_data` no topo do arquivo.

No modo local, as migrações (Alembic) e o seed inicial de dados de
referência rodam automaticamente no primeiro start do backend — não é
preciso nenhum script manual. As integrações externas (NASA FIRMS, GFW,
Open-Meteo) continuam usando as mesmas chaves de API do `.env`; só o
destino dos dados coletados muda (Postgres local em vez do Neon).

## Verificando a coleta de dados

- Veja o status das integrações: `GET /api/v1/fontes/status`
- Dispare uma coleta manual (requer o header `X-Admin-Token` com o valor de `API_ADMIN_TOKEN`):
  ```bash
  curl -X POST http://localhost:8000/api/v1/admin/coletas/nasa_firms \
       -H "X-Admin-Token: SEU_TOKEN_AQUI"
  ```
- Logs do backend: `docker compose logs -f backend`

## Executando os testes

```bash
cd backend
pip install -r requirements.txt
DATABASE_URL="postgresql+psycopg2://user:pass@localhost:5432/testdb" pytest -v
```
Os testes usam mocks para as chamadas HTTP externas (via `respx`), portanto
não exigem chaves de API reais nem um PostgreSQL em execução para os testes
unitários de integrações e bots.

## Limitações conhecidas

- A integração com o Global Forest Watch exige cadastro e API key própria;
  sem ela, a categoria "Desmatamento" permanece vazia no dashboard.
- Os pontos de monitoramento hidrológico são uma lista inicial ilustrativa
  (ver `docs/api-integrations.md`), não uma cobertura completa das bacias
  brasileiras.
- A validação geográfica usa um polígono oficial do Brasil quando o arquivo
  `backend/app/utils/data/brasil_limites.geojson` está presente; caso
  contrário, degrada para bounding box, sinalizando isso em cada registro.
