# Fontes de Dados e Integrações — EcoSmart Monitor

## 1. NASA FIRMS (Focos de Calor)

- Documentação: https://firms.modaps.eosdis.nasa.gov/api/
- Autenticação: `NASA_FIRMS_MAP_KEY` (obtida em
  https://firms.modaps.eosdis.nasa.gov/api/map_key/)
- Endpoint usado: `GET /api/area/csv/{MAP_KEY}/{PRODUCT}/{AREA}/{DAY_RANGE}`
- Produto padrão: `VIIRS_SNPP_NRT` (outros produtos válidos documentados:
  `MODIS_NRT`, `VIIRS_NOAA20_NRT`, `VIIRS_NOAA21_NRT`)
- Status sem chave: a integração retorna `sucesso=False` com instruções —
  nenhum dado é simulado.
- Implementação: `backend/app/integrations/nasa_firms.py`

## 2. Open-Meteo Flood API (Hidrologia)

- Documentação: https://open-meteo.com/en/docs/flood-api
- Autenticação: não exigida no uso não comercial. `OPEN_METEO_FLOOD_API_KEY`
  é suportada para planos comerciais, mas opcional.
- Endpoint usado: `GET https://flood-api.open-meteo.com/v1/flood`
  com `daily=river_discharge`.
- Pontos de monitoramento: lista inicial fixa de 5 pontos em grandes bacias
  brasileiras (ver `PONTOS_MONITORAMENTO` em `open_meteo_flood.py`).
  **Estes pontos são ilustrativos para fins acadêmicos** e devem ser
  substituídos por estações oficiais da ANA (Agência Nacional de Águas)
  antes de qualquer uso além de demonstração de TCC.
- Implementação: `backend/app/integrations/open_meteo_flood.py`

## 3. Global Forest Watch (Desmatamento)

- Documentação: https://data.globalforestwatch.org/api/search/definition/
- Autenticação: `GFW_API_KEY`, obtida via cadastro em
  https://data-api.globalforestwatch.org/
- Dataset usado: `gfw_integrated_alerts` (alertas integrados de perda de
  cobertura florestal), consultado via sintaxe SQL sobre o endpoint
  `/dataset/{dataset}/{version}/query`, exatamente como documentado
  publicamente pela GFW.
- **Sem a chave configurada, esta integração permanece explicitamente
  "não configurada"** — nenhum alerta de desmatamento é inventado ou
  simulado. Este é o comportamento esperado até que o responsável pelo
  projeto cadastre uma chave.
- Implementação: `backend/app/integrations/global_forest_watch.py`

## 4. Google AI Studio / Gemini (IA conversacional)

- Autenticação: `GEMINI_API_KEY` (obtida em https://aistudio.google.com/app/apikey)
- Modelo padrão configurável via `GEMINI_MODEL` (ex: `gemini-2.0-flash`)
- O modelo **nunca** recebe acesso direto ao banco de dados. Todo contexto
  é montado por funções Python fixas (`bot_gerenciador.montar_contexto`),
  que consultam o PostgreSQL através dos bots especializados.
- Instrução de sistema (`ai/gemini_client.py`) proíbe explicitamente
  invenção de números, execução de SQL e afirmações de "desastre confirmado".

## 5. Referência de planejamento dos bots

O responsável pelo projeto forneceu uma referência de planejamento em
`https://share.google/Am8qxJMALzmBLaGGn`. Esse link não pôde ser acessado
programaticamente durante a geração deste projeto (links do Google Share
geralmente exigem autenticação/sessão de usuário) e **não foi presumido
conter um modelo treinado ou credenciais utilizáveis** — os bots foram
implementados com base nos requisitos textuais do escopo, usando o Gemini
por API (nunca "treinado com dados ambientais").
