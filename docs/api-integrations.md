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
  https://data-api.globalforestwatch.org/. A API exige também um header
  `Origin` (`GFW_ORIGIN_HEADER` no `.env`, padrão `http://localhost`)
  correspondente a um dos domínios cadastrados na chave (esquema
  `APIKeyOriginHeader` da GFW) — sem isso, requisições válidas são
  rejeitadas com HTTP 403.
- Dataset usado: `gfw_integrated_alerts` (alertas integrados de perda de
  cobertura florestal), consultado via `POST
  /dataset/{dataset}/{version}/query/json`, com o SQL no corpo JSON e a
  tabela `results` (não `data`) — formato exigido atualmente pela GFW para
  esse dataset (uma requisição GET com o SQL na querystring é rejeitada).
- **Consulta dividida em 5 regiões, em paralelo**: `gfw_integrated_alerts`
  é um dataset raster-tile — consultar o Brasil inteiro numa única
  geometria excede o timeout da GFW (HTTP 504). A coleta é dividida em 5
  requisições concorrentes (`asyncio.gather`), uma por região do Brasil
  (bounding boxes em `app/utils/regioes_brasil.py`), cada uma enviando um
  GeoJSON Polygon no campo `geometry` da requisição (filtro espacial
  exigido para datasets raster-tile, em vez de `WHERE latitude/longitude`
  no SQL). Uma região que falhar isoladamente (timeout, erro de rede) é
  ignorada com um aviso no log — a coleta só é marcada como falha se as 5
  regiões falharem.
- **Sem a chave configurada, esta integração permanece explicitamente
  "não configurada"** — nenhum alerta de desmatamento é inventado ou
  simulado. Este é o comportamento esperado até que o responsável pelo
  projeto cadastre uma chave.
- Implementação: `backend/app/integrations/global_forest_watch.py`

## 3.1 Sensor ESP32 (Nível de Água) — push, não pull

- Ao contrário das três fontes acima (o backend busca os dados por
  scheduler), o sensor de nível de água é o próprio dispositivo que envia
  leituras: `POST /api/v1/sensores/nivel-agua`, autenticado por um token
  de dispositivo (`X-Device-Token`) gerado no cadastro do sensor
  (`PUT /api/v1/sensores/config`, protegido por `X-Admin-Token`).
- O ESP32 envia a distância medida pelo sensor ultrassônico
  (`distancia_cm`); o backend calcula o nível de água a partir da altura
  de instalação cadastrada (`nivel_agua_cm = altura_instalacao_cm -
  distancia_cm`) — o cálculo físico não fica no firmware.
- Implementação: `backend/app/api/v1/sensores.py`,
  `backend/app/models/models.py` (`SensorConfig`, `LeituraNivelAgua`).

## 4. Google AI Studio / Gemini (IA conversacional)

- Autenticação: `GEMINI_API_KEY` (obtida em https://aistudio.google.com/app/apikey)
- Modelo padrão configurável via `GEMINI_MODEL` (ex: `gemini-flash-latest`, alias que acompanha o Flash atual do Google)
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
