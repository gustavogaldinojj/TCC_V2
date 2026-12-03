"""
Clusterização espacial por raio real (não por arredondamento de
coordenadas). O agrupamento anterior (`round(lat, 2), round(lon, 2)`)
tinha um bug de fronteira: dois pontos a poucos metros um do outro, em
lados opostos de uma fronteira de arredondamento, caíam em "clusters"
diferentes — subestimando a concentração espacial real.

Implementação sem dependências novas (só `math` da stdlib): grade hash
(tamanho de célula ≈ raio) + União-Busca, comparando cada ponto apenas com
os da própria célula e das 8 vizinhas — evita o O(n²) de comparar todos os
pontos entre si, e corrige o bug de fronteira (células vizinhas SÃO
checadas).
"""
from __future__ import annotations

import math
from datetime import date
import random

# Teto de pontos efetivamente comparados entre si. Sem isso, uma região
# muito densa (ex.: uma frente de desmatamento ativa, com milhares de
# alertas a poucos metros uns dos outros) pode encadear, por transitividade,
# um único cluster gigante — o método antigo por arredondamento escondia
# esse caso por acidente (fragmentava incorretamente em vários clusters
# menores, o que também era rápido, mas errado). Um raio real é correto,
# mas o custo de comparar pares dentro de uma região tão densa cresce
# rápido; amostrar mantém a resposta em segundos sem descaracterizar a
# classificação de risco (os limiares de atenção/alto são pequenos frente
# ao volume real observado, então uma amostra ainda os ultrapassa quando
# há concentração de verdade).
LIMITE_PONTOS_CLUSTERING = 40000
# Teto adicional por vizinhança (célula + 8 vizinhas): sem isso, mesmo uma
# amostra de poucos milhares de pontos pode concentrar a maioria numa
# única região densa (a amostra é proporcional à densidade real), fazendo
# o custo de comparação disparar ali. Acima desse teto, compara-se contra
# uma subamostra da vizinhança — como a região já está claramente densa o
# bastante para estourar qualquer limiar de risco, o tamanho exato do
# cluster deixa de importar para a classificação.
LIMITE_VIZINHANCA = 600


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância real (grande círculo) entre dois pontos, em km."""
    raio_terra_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * raio_terra_km * math.asin(math.sqrt(a))


def tamanhos_clusters_por_raio(pontos: list[tuple[float, float]], raio_km: float) -> list[int]:
    """
    Agrupa pontos (lat, lon) por proximidade real (raio em km) e retorna o
    tamanho de cada cluster encontrado.
    """
    n = len(pontos)
    if n == 0:
        return []

    tamanho_celula = max(raio_km / 111.0, 1e-6)  # ~111km por grau, aproximação já usada no projeto
    celulas: dict[tuple[int, int], list[int]] = {}
    for i, (lat, lon) in enumerate(pontos):
        chave = (math.floor(lat / tamanho_celula), math.floor(lon / tamanho_celula))
        celulas.setdefault(chave, []).append(i)

    pai = list(range(n))

    def encontrar(x: int) -> int:
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x

    def unir(a: int, b: int) -> None:
        ra, rb = encontrar(a), encontrar(b)
        if ra != rb:
            pai[ra] = rb

    for (cx, cy), indices in celulas.items():
        vizinhos_idx: list[int] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                vizinhos_idx.extend(celulas.get((cx + dx, cy + dy), []))
        if len(vizinhos_idx) > LIMITE_VIZINHANCA:
            vizinhos_idx = random.sample(vizinhos_idx, LIMITE_VIZINHANCA)
        for i in indices:
            lat_i, lon_i = pontos[i]
            for j in vizinhos_idx:
                if j <= i:
                    continue
                lat_j, lon_j = pontos[j]
                if _haversine_km(lat_i, lon_i, lat_j, lon_j) <= raio_km:
                    unir(i, j)

    tamanhos: dict[int, int] = {}
    for i in range(n):
        raiz = encontrar(i)
        tamanhos[raiz] = tamanhos.get(raiz, 0) + 1
    return list(tamanhos.values())


def clusterizar_com_amostra(
    pontos: list[tuple[float, float]], raio_km: float, limite_pontos: int = LIMITE_PONTOS_CLUSTERING
) -> tuple[list[int], bool]:
    """Mesma coisa que `tamanhos_clusters_por_raio`, mas amostra a entrada
    quando ela excede `limite_pontos` (mantém a resposta em segundos mesmo
    com uma região extremamente densa). Retorna `(tamanhos, amostrado)`."""
    if len(pontos) <= limite_pontos:
        return tamanhos_clusters_por_raio(pontos, raio_km), False
    amostra = random.sample(pontos, limite_pontos)
    return tamanhos_clusters_por_raio(amostra, raio_km), True


def _amostrar(pontos: list, limite: int) -> tuple[list, bool]:
    if len(pontos) <= limite:
        return pontos, False
    return random.sample(pontos, limite), True


def maior_cluster_por_dia(
    pontos: list[tuple[date, float, float]],
    raio_km: float,
    acumulado: bool = False,
    limite_pontos: int = LIMITE_PONTOS_CLUSTERING,
) -> tuple[dict[date, int], bool]:
    """
    Maior cluster (mesmo critério de raio de `tamanhos_clusters_por_raio`)
    para cada dia presente em `pontos` = [(dia, lat, lon), ...].

    - `acumulado=False`: cada dia é clusterizado isoladamente (regra de
      janela curta, ex.: queimadas em 24h).
    - `acumulado=True`: o valor de um dia considera todos os pontos desde o
      primeiro dia até ele (regra de janela longa, ex.: desmatamento em 30
      dias). Calculado de forma incremental (União-Busca que só cresce), em
      uma única passada — não reclusteriza a janela inteira a cada dia.

    Retorna `({dia: maior_cluster}, amostrado)`.
    """
    pontos, amostrado = _amostrar(pontos, limite_pontos)
    por_dia: dict[date, list[tuple[float, float]]] = {}
    for dia, lat, lon in pontos:
        por_dia.setdefault(dia, []).append((lat, lon))

    if not acumulado:
        return {
            dia: max(tamanhos_clusters_por_raio(pts, raio_km), default=0)
            for dia, pts in sorted(por_dia.items())
        }, amostrado

    tamanho_celula = max(raio_km / 111.0, 1e-6)
    celulas: dict[tuple[int, int], list[int]] = {}
    coords: list[tuple[float, float]] = []
    pai: list[int] = []
    tamanho: list[int] = []

    def encontrar(x: int) -> int:
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x

    maior = 0
    resultado: dict[date, int] = {}
    for dia, pts in sorted(por_dia.items()):
        for lat, lon in pts:
            i = len(coords)
            coords.append((lat, lon))
            pai.append(i)
            tamanho.append(1)
            cx, cy = math.floor(lat / tamanho_celula), math.floor(lon / tamanho_celula)
            vizinhos: list[int] = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    vizinhos.extend(celulas.get((cx + dx, cy + dy), []))
            if len(vizinhos) > LIMITE_VIZINHANCA:
                vizinhos = random.sample(vizinhos, LIMITE_VIZINHANCA)
            for j in vizinhos:
                ra, rb = encontrar(i), encontrar(j)
                if ra == rb:
                    # Já no mesmo grupo: a distância não muda o resultado. Em
                    # frentes densas de desmatamento isso evita a maior parte
                    # dos cálculos de distância (~2,5x mais rápido, mesmo valor).
                    continue
                lat_j, lon_j = coords[j]
                if _haversine_km(lat, lon, lat_j, lon_j) <= raio_km:
                    pai[ra] = rb
                    tamanho[rb] += tamanho[ra]
            celulas.setdefault((cx, cy), []).append(i)
            maior = max(maior, tamanho[encontrar(i)])
        resultado[dia] = maior
    return resultado, amostrado
