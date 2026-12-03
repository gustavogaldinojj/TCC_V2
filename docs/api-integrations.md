# Fontes de Dados e Integrações — EcoSmart Monitor

## 1. NASA FIRMS (Focos de Calor)

- Documentação: https://firms.modaps.eosdis.nasa.gov/api/
- Autenticação: `NASA_FIRMS_MAP_KEY` (obtida em
  https://firms.modaps.eosdis.nasa.gov/api/map_key/)
- Endpoint usado: `GET /api/area/csv/{MAP_KEY}/{PRODUCT}/{AREA}/{DAY_RANGE}`
- Produto padrão: `VIIRS_NOAA21_NRT` (outros produtos válidos documentados:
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
- Persistência: em conflito (mesmo ponto/data/tipo), a vazão é
  **atualizada** (`ON CONFLICT DO UPDATE`), para a previsão de um dia não
  ficar congelada no valor da primeira coleta.

## 2.1 Open-Meteo Forecast API (Clima)

- Documentação: https://open-meteo.com/en/docs
- Autenticação: não exigida no uso não comercial.
- Endpoint usado: `GET https://api.open-meteo.com/v1/forecast` com
  `daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max`,
  `past_days=30`, `forecast_days=7`, `timezone=America/Sao_Paulo`. Várias
  coordenadas vão na mesma requisição (lotes de 10).
- Pontos: uma capital por UF (tabela `pontos_monitoramento_clima`, seed em
  `pontos_clima_seed.py`).
- Os 30 dias passados formam a linha de base de temperatura do ponto; os 7
  dias futuros permitem alertar **antes** do evento. Registros de previsão
  são atualizados a cada coleta (upsert) e passam a `observado` quando a
  data fica no passado.
- Intervalo de coleta: `COLETA_INTERVALO_CLIMA_MIN` (padrão 180 min).
- Implementação: `backend/app/integrations/open_meteo_clima.py`,
  bot `backend/app/bots/bot_clima.py`.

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
  de dispositivo (`X-Device-Token`) gerado no cadastro do sensor.
- **Cadastro por conta de usuário (sem token administrativo):** qualquer
  pessoa logada cadastra os próprios sensores na aba **Meus sensores**
  (vários por conta). O token do dispositivo fica visível ali a qualquer
  momento, com botão de copiar e opção de gerar um novo.

  | Rota | Acesso | Uso |
  |---|---|---|
  | `GET /api/v1/sensores` | público | resumo de todos os sensores (mapa) — sem token nem dono |
  | `GET /api/v1/sensores/meus` | logado | sensores da conta (admin vê todos), com o token |
  | `POST /api/v1/sensores` | logado | cadastra um sensor |
  | `PUT` / `DELETE /api/v1/sensores/{id}` | dono ou admin | edita / exclui (com as leituras) |
  | `POST /api/v1/sensores/{id}/novo-token` | dono ou admin | troca o token do dispositivo |
  | `GET /api/v1/sensores/{id}/leituras` e `/estatisticas` | dono ou admin | dados do gráfico |
  | `POST /api/v1/sensores/nivel-agua` | dispositivo (`X-Device-Token`) | envio de leitura pelo ESP32 |
- Alerta: leitura acima do limiar do sensor dispara e-mail imediato para o
  **dono** e para os **responsáveis pelo estado** (hidrologia ou todas);
  cooldown de `ALERTA_COOLDOWN_HORAS` por sensor.
- O ESP32 envia a distância medida pelo sensor ultrassônico
  (`distancia_cm`); o backend calcula o nível de água a partir da altura
  de instalação cadastrada (`nivel_agua_cm = altura_instalacao_cm -
  distancia_cm`) — o cálculo físico não fica no firmware.
- Implementação: `backend/app/api/v1/sensores.py`,
  `backend/app/models/models.py` (`SensorConfig`, `LeituraNivelAgua`).
- Quando uma leitura fica acima de `limiar_alerta_cm`, um e-mail de alerta
  sai na hora, em background (ver seção 3.2).

## 3.2 E-mail de alertas (SMTP ou Resend)

- Provedor escolhido por `EMAIL_PROVEDOR` (`auto` | `smtp` | `resend`).
  No modo `auto`, usa SMTP se `SMTP_HOST` estiver definido, senão Resend.
- **SMTP** (`smtplib` da biblioteca padrão): `SMTP_HOST`, `SMTP_PORT`
  (587 = STARTTLS, 465 = SSL), `SMTP_USUARIO`, `SMTP_SENHA`. Com Gmail, use
  uma senha de app. Envia para qualquer destinatário.
- **Resend** (API HTTP): `RESEND_API_KEY`. Sem domínio verificado, só
  entrega para o e-mail dono da conta.
- Quem recebe: usuários com responsabilidade pelo estado (aba Gerenciar
  Usuários), por categoria ou "todas". Para o sensor, se ninguém for
  responsável pelo estado dele, os admins recebem.
- Quando: o job `avaliacao_alertas_estado` (a cada
  `COLETA_INTERVALO_ALERTAS_MIN`) roda os bots de queimada, hidrologia
  (com previsão de cheia), desmatamento e clima por estado e envia quando
  o nível é ALTO ou CRÍTICO. O sensor alerta imediatamente ao receber a
  leitura.
- Deduplicação: não reenvia o mesmo (usuário, estado, categoria) dentro de
  `ALERTA_COOLDOWN_HORAS`, **exceto** se o nível piorou.
- Endpoints (conta admin, `Authorization: Bearer`):
  `GET /api/v1/alertas/status-email`, `POST /api/v1/alertas/teste`
  (envia um alerta de exemplo para o próprio admin) e
  `GET /api/v1/alertas/historico` (usuário comum vê só os próprios).
- Implementação: `backend/app/services/email_service.py`,
  `backend/app/services/alerta_service.py`, `backend/app/api/v1/alertas.py`.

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
