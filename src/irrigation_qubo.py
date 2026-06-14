"""Módulo de formulação QUBO para otimização de irrigação."""

import numpy as np
import pandas as pd
from itertools import product


def select_small_instance(
    df: pd.DataFrame, 
    n_stations: int = 4, 
    n_time_windows: int = 4
) -> pd.DataFrame:
    """
    Seleciona uma instância pequena para QAOA.
    
    Args:
        df: DataFrame completo com features
        n_stations: Número de estações a incluir
        n_time_windows: Número de janelas temporais a incluir
    
    Returns:
        DataFrame com instância reduzida
    """
    # Selecionar estações com maior dryness_score médio
    station_priority = df.groupby('station_id')['dryness_score'].mean()
    top_stations = station_priority.nlargest(n_stations).index.tolist()
    
    # Selecionar janelas temporais mais recentes
    top_windows = df['time_window'].unique()[-n_time_windows:].tolist()
    
    instance = df[
        df['station_id'].isin(top_stations) & 
        df['time_window'].isin(top_windows)
    ].copy()
    
    return instance


def build_cost_matrix(
    df: pd.DataFrame,
    stations: list,
    time_windows: list
) -> dict:
    """
    Constrói a matriz de custos c[i,t] para irrigação.
    
    Args:
        df: DataFrame com coluna cost_it
        stations: Lista de estações
        time_windows: Lista de janelas temporais
    
    Returns:
        Dicionário {(station, time_window): custo}
    """
    cost_matrix = {}
    
    for station, tw in product(stations, time_windows):
        mask = (df['station_id'] == station) & (df['time_window'] == tw)
        match = df[mask]
        
        if len(match) > 0:
            cost_matrix[(station, tw)] = match['cost_it'].iloc[0]
        else:
            cost_matrix[(station, tw)] = float('inf')
    
    return cost_matrix


def build_qubo_matrix(
    df: pd.DataFrame,
    cost_matrix: dict,
    stations: list,
    time_windows: list,
    P_critical: float = 10.0,
    P_rain: float = 5.0,
    P_capacity: float = 2.0,
    P_time: float = 0.0,
    max_simultaneous: int = 2
) -> np.ndarray:
    """
    Constrói a matriz QUBO para o problema de irrigação.
    
    Função Objetivo:
    min x^T Q x = -Σ dryness_score·x[i,t] + Σ rain_penalty·x[i,t] + P_capacity·(Σx[i,t] - k_max)²
    
    Lógica:
    - dryness_score alto → benefício negativo (incentivo para irrigar)
    - rain_penalty alto → benefício positivo (penalidade para irrigar)
    - max_simultaneous → penalidade quadrática para exceder capacidade
    
    Args:
        df: DataFrame com features (dryness_score, rain_penalty)
        cost_matrix: Dicionário de custos pre-calculados
        stations, time_windows: Listas de estações e janelas
        P_critical, P_rain, P_capacity, P_time: Pesos de penalidade
        max_simultaneous: Máximo de setores simultâneos
    
    Returns:
        Matriz Q no formato QUBO (n_vars × n_vars), var_index mapeamento
    """
    n_vars = len(stations) * len(time_windows)
    Q = np.zeros((n_vars, n_vars))
    
    var_index = {(s, t): i for i, (s, t) in enumerate(product(stations, time_windows))}
    
    for (station, tw), _ in cost_matrix.items():
        i = var_index[(station, tw)]
        mask = (df['station_id'] == station) & (df['time_window'] == tw)
        row_data = df[mask].iloc[0] if len(df[mask]) > 0 else None
        
        if row_data is not None:
            benefit = float(row_data.get('dryness_score', 0))
            rain_p = float(row_data.get('rain_penalty', 1.0))
            # Negativo = incentivo para irrigar (benefício)
            # Positivo = penalidade (rain_penalty)
            Q[i, i] = rain_p - benefit * 10  # Escalar dryness_score
    
    # Penalidade de capacidade
    for i in range(n_vars):
        sw_i = list(var_index.keys())[i][1]
        for j in range(i + 1, n_vars):
            sw_j = list(var_index.keys())[j][1]
            if sw_i == sw_j:
                Q[i, j] += 2 * P_capacity
                Q[j, i] += 2 * P_capacity

    # Acoplamento temporal opcional entre janelas consecutivas do mesmo setor
    if P_time != 0:
        for station in stations:
            for t_idx in range(len(time_windows) - 1):
                tw_current = time_windows[t_idx]
                tw_next = time_windows[t_idx + 1]
                i = var_index[(station, tw_current)]
                j = var_index[(station, tw_next)]
                Q[i, j] += -P_time
                Q[j, i] += -P_time
    
    return Q, var_index


def enumerate_all_solutions(Q: np.ndarray, n_stations: int, n_time_windows: int) -> list:
    """
    Enumera todas as soluções para validação por força bruta.
    
    Args:
        Q: Matriz QUBO
        n_stations, n_time_windows: Dimensões do problema
    
    Returns:
        Lista de (solução, valor_objetivo) ordenada por valor
    """
    n_vars = n_stations * n_time_windows
    solutions = []
    
    for bits in range(2 ** n_vars):
        x = np.array([(bits >> i) & 1 for i in range(n_vars)])
        obj_value = x @ Q @ x
        solutions.append((x.copy(), obj_value))
    
    solutions.sort(key=lambda s: s[1])
    return solutions


def decode_solution(x: np.ndarray, var_index: dict) -> list:
    """
    Decodifica uma solução binária em decisões de irrigação.
    
    Args:
        x: Vetor binário
        var_index: Mapeamento de variáveis
    
    Returns:
        Lista de (station_id, time_window, decision) com x=1
    """
    decisions = []
    
    for (station, tw), idx in var_index.items():
        if x[idx] == 1:
            decisions.append((station, tw))
    
    return decisions


def print_qubo_summary(
    Q: np.ndarray, 
    var_index: dict, 
    cost_matrix: dict
) -> None:
    """
    Exibe resumo da matriz QUBO.
    """
    n_vars = len(var_index)
    
    print("=" * 60)
    print("RESUMO DA MATRIZ QUBO")
    print("=" * 60)
    print(f"\n📊 Dimensão: {n_vars} qubits")
    print(f"   (equivale a {len(set(s for s, t in var_index.keys()))} estações × "
          f"{len(set(t for s, t in var_index.keys()))} janelas temporais)")
    
    print(f"\n📈 Custo médio das variáveis: {np.mean(np.diag(Q)):.3f}")
    print(f"   Custo máximo: {np.max(np.diag(Q)):.3f}")
    print(f"   Custo mínimo: {np.min(np.diag(Q)):.3f}")
    
    print(f"\n⚖️ Termos off-diagonal não-zero: {np.sum(Q - np.diag(np.diag(Q)) > 0)}")
    
    print("\n💰 Matriz de Custos c[i,t]:")
    for (station, tw), custo in sorted(cost_matrix.items()):
        print(f"   Estação {station}, Janela {tw[-8:]}: {custo:.3f}")
