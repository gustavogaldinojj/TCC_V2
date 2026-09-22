# Instalação e Execução — EcoSmart Monitor

## Pré-requisitos

- Docker e Docker Compose instalados (nenhuma outra dependência local é necessária).

## Passo a passo

1. Copie o arquivo de exemplo de variáveis de ambiente:
   ```bash
   cp .env.example .env
   ```
2. Edite o `.env` e preencha ao menos:
   - `POSTGRES_PASSWORD` (defina uma senha)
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
   Os dados do PostgreSQL persistem no volume `postgres_data` entre reinicializações.
   Para apagar tudo, incluindo os dados: `docker compose down -v`.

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
