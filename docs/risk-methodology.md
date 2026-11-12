# Metodologia de Classificação de Risco — EcoSmart Monitor

## 1. Princípios gerais

O EcoSmart Monitor **não define limiares universais de risco ambiental**.
Cada regra de classificação é armazenada na tabela `regras_risco` com:

- Nome do indicador, categoria ambiental e unidade de medida
- Valor de referência ou condição de avaliação
- Região/contexto de aplicabilidade
- Fonte científica/institucional e URL
- Justificativa técnica e limitações conhecidas
- Método de classificação e versão

Toda regra sem fonte documentada e revisada por um especialista de
domínio é marcada como `experimental=True` e **não deve ser tratada como
limite cientificamente validado**.

## 2. Escala de classificação

Cinco níveis, configuráveis e não oficiais:
`normal` → `atencao` → `moderado` → `alto` → `critico`.
Quando os dados forem insuficientes, o nível retornado é `indeterminado`.
Dados desatualizados (sem coleta recente) devem ser sinalizados como
defasados na interface, não silenciosamente tratados como atuais.

## 3. Regras implementadas na versão atual (todas experimentais)

### 3.1 Queimadas

| Regra | Critério | Fonte |
|---|---|---|
| `queimadas_confianca_deteccao` | Descarta focos com confiança baixa antes de qualquer análise | NASA FIRMS FAQ |
| `queimadas_concentracao_espacial` | Concentração espaço-temporal de focos (não contagem absoluta) | Metodologia própria, inspirada em práticas do INPE |

Um foco de calor isolado **nunca** é tratado como confirmação de incêndio
de grandes proporções.

### 3.2 Hidrologia

| Regra | Critério | Fonte |
|---|---|---|
| `hidrologia_variacao_vazao` | Variação percentual da vazão frente à média histórica **do próprio ponto** | Open-Meteo Flood API docs |

Não existe limiar absoluto de vazão aplicável a todos os rios brasileiros
— cada ponto de monitoramento é comparado apenas com sua própria série
histórica, exigindo um mínimo de observações antes de classificar.

**Previsão de cheia:** a maior vazão **prevista** para os próximos 7 dias
é comparada com a mesma média histórica observada do ponto, com os mesmos
limiares (≥ 50% atenção, ≥ 100% alto). O nível final do ponto é o pior
entre observado e previsto, o que permite alertar antes da cheia.

### 3.3 Desmatamento

| Regra | Critério | Fonte |
|---|---|---|
| `desmatamento_area_concentrada` | Concentração espaço-temporal de alertas integrados | Global Forest Watch — guia de alertas integrados |

Um alerta de perda de cobertura **não** equivale a desmatamento ilegal
confirmado — pode incluir manejo florestal legal, eventos climáticos ou
ruído do sensor.

### 3.4 Clima (eventos meteorológicos extremos)

Avaliado por capital (um ponto por UF), sobre o último dia observado e os
próximos 3 dias previstos (Open-Meteo Forecast API). Faixas inspiradas nos
três graus de severidade dos avisos do INMET (perigo potencial, perigo,
grande perigo):

| Regra | Atenção | Alto | Crítico |
|---|---|---|---|
| `clima_chuva_acumulada` (mm/dia) | ≥ 30 | ≥ 50 | ≥ 100 |
| `clima_rajada_vento` (km/h) | ≥ 40 | ≥ 60 | ≥ 100 |
| `clima_onda_calor` (dias seguidos com máx. ≥ média + 5 °C) | 2 | 3 a 5 | > 5 |
| `clima_declinio_temperatura` (dias com mín. ≤ média − 5 °C) | 1 | ≥ 2 | — |

A "média" de temperatura é a dos últimos 30 dias **observados** no próprio
ponto, e não a normal climatológica oficial. Sem pelo menos 7 dias de
linha de base, calor e frio não são classificados. O resumo de cada
evento diz se ele foi **observado** ou é **previsto**, e em qual data.

### 3.5 Sensor de nível de água

Leitura acima do `limiar_alerta_cm` definido pelo usuário na aba Sensor =
ALTO, com alerta imediato por e-mail. O limiar não tem validação técnica
(regra `sensor_nivel_agua_limiar_manual`).

### 3.6 Alertas por e-mail

Só os níveis **ALTO** e **CRÍTICO** disparam e-mail aos responsáveis pelo
estado. ATENÇÃO aparece no dashboard, mas não gera e-mail, para evitar
fadiga de alertas. O mesmo alerta não se repete dentro de
`ALERTA_COOLDOWN_HORAS`, a menos que o nível piore.

## 4. Limitações conhecidas do sistema como um todo

- As três fontes têm resoluções espaciais e temporais diferentes; seus
  indicadores **nunca são somados** em um único índice.
- A ausência de detecções pode refletir cobertura de nuvens, indisponibilidade
  momentânea da fonte, ou ausência real do fenômeno — o sistema não
  distingue automaticamente essas causas sem informação adicional.
- Este sistema é uma ferramenta de apoio acadêmico e **não substitui**
  alertas oficiais de órgãos como Defesa Civil, INPE ou ANA.

## 5. Governança das regras

- Toda alteração de regra gera uma nova versão (`versao`), preservando o
  histórico. A IA (Gemini) **não tem permissão** para alterar regras.
- Toda classificação de risco gerada referencia a regra e versão usadas
  (`classificacoes_risco.regra_id`), garantindo rastreabilidade completa.
