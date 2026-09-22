"""
Seed inicial das regras de classificação de risco (seção 8).

IMPORTANTE: estas regras são propositalmente marcadas como
`experimental=True` até que sejam revisadas por um especialista de
domínio (engenharia ambiental / hidrologia / sensoriamento remoto),
pois combinam critérios documentados na literatura pública com
simplificações necessárias para um TCC. Cada regra registra sua fonte
e limitações — não devem ser apresentadas como limiares oficiais.

Este arquivo é executado uma única vez (idempotente) para popular a
tabela `regras_risco`.
"""

REGRAS_SEED = [
    {
        "codigo": "queimadas_confianca_deteccao",
        "versao": "1.0.0",
        "categoria_ambiental": "queimada",
        "nome_indicador": "Confiança da detecção do foco de calor (FIRMS)",
        "valor_referencia": "confidence in {'l','n','h'} ou 0-100 conforme produto",
        "unidade_medida": "categoria/percentual",
        "regiao_aplicabilidade": "Brasil (todos os biomas)",
        "fonte_nome": "NASA FIRMS — Confidence, level and definitions",
        "fonte_url": "https://www.earthdata.nasa.gov/data/tools/firms/faq",
        "data_publicacao_fonte": "documentação contínua da NASA/LANCE",
        "justificativa_tecnica": (
            "A própria NASA recomenda usar o campo de confiança para filtrar "
            "falsos positivos (reflexos solares, fontes industriais de calor) "
            "antes de qualquer interpretação de incêndio."
        ),
        "limitacoes_conhecidas": (
            "A escala de confiança varia entre produtos (MODIS usa 0-100; "
            "VIIRS usa categorias l/n/h). Confiança alta não implica incêndio "
            "de grandes proporções, apenas maior certeza de detecção térmica."
        ),
        "metodo_classificacao": (
            "Focos com confiança baixa são desconsiderados na contagem de "
            "risco; concentração espaço-temporal de focos com confiança "
            "nominal/alta eleva o nível de atenção."
        ),
        "experimental": True,
    },
    {
        "codigo": "queimadas_concentracao_espacial",
        "versao": "1.0.0",
        "categoria_ambiental": "queimada",
        "nome_indicador": "Concentração espacial de focos em raio de 5km em 24h",
        "valor_referencia": ">=10 focos concentrados = atenção; >=30 = alto",
        "unidade_medida": "contagem de focos",
        "regiao_aplicabilidade": "Brasil (limiar experimental, não validado por bioma)",
        "fonte_nome": "Metodologia própria do projeto (TCC), inspirada em "
                      "práticas de clusterização usadas por boletins do INPE (Programa Queimadas)",
        "fonte_url": "https://queimadas.dgi.inpe.br/queimadas/portal",
        "data_publicacao_fonte": "referência institucional geral, sem limiar numérico oficial equivalente",
        "justificativa_tecnica": (
            "Concentração espacial e recorrência temporal são citadas pelo "
            "INPE como mais relevantes que a contagem absoluta de focos "
            "isolados para identificar eventos de queimada relevantes."
        ),
        "limitacoes_conhecidas": (
            "Os limiares numéricos (10 e 30 focos) são PROVISÓRIOS e definidos "
            "para fins de demonstração acadêmica — não correspondem a um "
            "limiar publicado oficialmente pelo INPE ou por outra instituição."
        ),
        "metodo_classificacao": "Clusterização espacial (raio fixo) + janela temporal de 24h.",
        "experimental": True,
    },
    {
        "codigo": "hidrologia_variacao_vazao",
        "versao": "1.0.0",
        "categoria_ambiental": "hidrologia",
        "nome_indicador": "Variação percentual da vazão frente à média histórica do próprio ponto",
        "valor_referencia": ">=50% acima da média histórica local = atenção; >=100% = alto",
        "unidade_medida": "percentual (%)",
        "regiao_aplicabilidade": "Por ponto de monitoramento (limiar relativo, não absoluto)",
        "fonte_nome": "Open-Meteo Flood API — documentação de variáveis (river_discharge)",
        "fonte_url": "https://open-meteo.com/en/docs/flood-api",
        "data_publicacao_fonte": "documentação contínua da Open-Meteo",
        "justificativa_tecnica": (
            "Não existe um limiar universal de vazão para todos os rios "
            "brasileiros (seção 8 do escopo); por isso a regra compara cada "
            "ponto com sua PRÓPRIA série histórica, e não com um valor fixo."
        ),
        "limitacoes_conhecidas": (
            "Requer histórico mínimo de dados no ponto para ser confiável; "
            "sem essa base a classificação deve ser 'indeterminado'. Modelos "
            "hidrológicos globais têm resolução limitada em bacias pequenas."
        ),
        "metodo_classificacao": "Comparação da vazão diária com a média móvel histórica do mesmo ponto.",
        "experimental": True,
    },
    {
        "codigo": "desmatamento_area_concentrada",
        "versao": "1.0.0",
        "categoria_ambiental": "desmatamento",
        "nome_indicador": "Área de alertas integrados de perda de cobertura em raio de 1km em 30 dias",
        "valor_referencia": ">=3 alertas próximos = atenção; >=10 = alto",
        "unidade_medida": "contagem de alertas",
        "regiao_aplicabilidade": "Brasil (todos os biomas, limiar não diferenciado por bioma nesta versão)",
        "fonte_nome": "Global Forest Watch — GFW Integrated Deforestation Alerts, metodologia",
        "fonte_url": "https://www.globalforestwatch.org/help/map/guides/integrated-deforestation-alerts/",
        "data_publicacao_fonte": "documentação contínua da GFW",
        "justificativa_tecnica": (
            "A GFW recomenda tratar alertas isolados com cautela devido a "
            "ruído (nuvens, sombras); concentração espacial e recorrência "
            "aumentam a confiabilidade de um evento real de perda de cobertura."
        ),
        "limitacoes_conhecidas": (
            "Alertas de perda de cobertura NÃO equivalem a desmatamento "
            "ilegal — podem incluir manejo florestal legal, queda natural de "
            "árvores ou eventos climáticos. Resolução de 10m limita a detecção "
            "de alterações muito pequenas."
        ),
        "metodo_classificacao": "Clusterização espacial (raio fixo) + janela temporal de 30 dias.",
        "experimental": True,
    },
    {
        "codigo": "sensor_nivel_agua_limiar_manual",
        "versao": "1.0.0",
        "categoria_ambiental": "sensor_nivel_agua",
        "nome_indicador": "Nível de água medido por sensor ultrassônico local (ESP32)",
        "valor_referencia": "definido manualmente pelo usuário na aba Sensor (sem valor padrão)",
        "unidade_medida": "centímetros (cm)",
        "regiao_aplicabilidade": "Ponto único de instalação do sensor físico",
        "fonte_nome": "Definido pelo usuário do sistema (sem base em estudo hidrológico do local)",
        "fonte_url": None,
        "data_publicacao_fonte": None,
        "justificativa_tecnica": (
            "Sensor físico próprio, sem série histórica ou estudo de cheia "
            "associado ao ponto de instalação; o limiar é uma estimativa do "
            "usuário, não um valor tecnicamente validado."
        ),
        "limitacoes_conhecidas": (
            "Sem validação por especialista em hidrologia. Não substitui "
            "alertas oficiais de Defesa Civil/ANA. Sensível a erro de "
            "instalação (altura medida incorretamente) e ruído do sensor "
            "ultrassônico (vegetação, objetos flutuantes)."
        ),
        "metodo_classificacao": "Comparação direta da última leitura com o limiar configurado pelo usuário.",
        "experimental": True,
    },
]
