"""Script final de execução - gera relatório completo."""

import sys
sys.path.append('src')

import numpy as np
import pandas as pd
from datetime import datetime, timedelta

from irrigation_features import prepare_all_features
from irrigation_qubo import (
    select_small_instance, build_cost_matrix, build_qubo_matrix,
    enumerate_all_solutions, decode_solution
)
from irrigation_data import generate_time_features


def create_mock_whin_data(n_stations=10, n_observations=500):
    """Cria dados mock do WHIN para teste."""
    np.random.seed(42)
    
    data = []
    start_time = datetime(2023, 6, 1, 0, 0)
    
    for station_id in range(n_stations):
        lat = 39.0 + np.random.random() * 2
        lon = -107.0 + np.random.random() * 2
        
        for i in range(n_observations):
            obs_time = start_time + timedelta(hours=i*6)
            hour = obs_time.hour
            
            temp_base = 70 - 20 * np.cos(2 * np.pi * obs_time.day / 365)
            temp = temp_base + 15 * np.sin(2 * np.pi * hour / 24) + np.random.randn() * 5
            
            humidity = np.clip(50 + 20 * np.sin(2 * np.pi * hour / 24) + np.random.randn() * 10, 10, 95)
            solar = max(0, 800 * np.sin(2 * np.pi * hour / 24) + np.random.randn() * 50)
            rain = np.random.exponential(0.1) if np.random.random() < 0.1 else 0
            
            base_moisture = 25 + 10 * np.random.random()
            soil_moist = [max(15, base_moisture + (np.random.random() - 0.5) * 5) for _ in range(4)]
            soil_temp = [temp - 5 + np.random.randn() for _ in range(4)]
            
            row = {
                'station_id': f'STA{station_id:03d}', 'latitude': lat, 'longitude': lon,
                'name': f'Weather Station {station_id}', 'observation_time': obs_time,
                'temp': temp, 'temp_high': temp + 5, 'temp_low': temp - 5,
                'humidity': humidity, 'solar_radiation': solar,
                'solar_radiation_high': solar + 100, 'rain': rain,
                'rain_inches_last_hour': rain / 24 if rain > 0 else 0,
                'wind_speed_mph': 5 + np.random.rand() * 15,
                'wind_direction_degrees': np.random.rand() * 360,
                'wind_gust_speed_mph': 10 + np.random.rand() * 20,
                'wind_gust_direction_degrees': np.random.rand() * 360,
                'pressure_in_hg': 29.5 + np.random.randn() * 0.5,
                'soil_temp_1': soil_temp[0], 'soil_temp_2': soil_temp[1],
                'soil_temp_3': soil_temp[2], 'soil_temp_4': soil_temp[3],
                'soil_moist_1': soil_moist[0], 'soil_moist_2': soil_moist[1],
                'soil_moist_3': soil_moist[2], 'soil_moist_4': soil_moist[3]
            }
            data.append(row)
    
    return pd.DataFrame(data)


if __name__ == "__main__":
    print("=" * 70)
    print("RELATÓRIO FINAL - OTIMIZAÇÃO DE IRRIGAÇÃO COM QUBO/QAOA")
    print("=" * 70)
    
    df_mock = create_mock_whin_data()
    df_features = generate_time_features(df_mock)
    df_features = prepare_all_features(df_features)
    
    print(f"\n1. DATASET SIMULADO: {len(df_mock)} linhas, {df_mock['station_id'].nunique()} estações")
    
    instance = select_small_instance(df_features, n_stations=4, n_time_windows=4)
    stations = instance['station_id'].unique().tolist()
    time_windows = instance['time_window'].unique().tolist()
    
    print(f"\n2. INSTÂNCIA QAOA: {len(stations)}×{len(time_windows)} = {len(stations)*len(time_windows)} QUBITS")
    
    cost_matrix = build_cost_matrix(instance, stations, time_windows)
    Q, var_index = build_qubo_matrix(df_features, cost_matrix, stations, time_windows)
    
    print(f"\n3. MATRIZ QUBO: diagonal range [{Q.min():.3f}, {Q.max():.3f}]")
    
    solutions = enumerate_all_solutions(Q, len(stations), len(time_windows))
    x_opt, obj_opt = solutions[0]
    decisions = decode_solution(x_opt, var_index)
    
    print(f"\n4. SOLUÇÃO ÓTIMA (força bruta):")
    print(f"   Valor: {obj_opt:.3f}")
    print(f"   Irrigar {len(decisions)} (estacao, janela):")
    for s, t in decisions:
        print(f"      - {s} @ {t}")
    
    print(f"\n5. INSIGHTS ACADÊMICOS:")
    print(f"   - Problema combinatório: 2^{len(var_index)} = {2**len(var_index):,} combinações")
    print(f"   - Dryness médio nas estações: {df_features.groupby('station_id')['dryness_score'].mean().mean():.3f}")
    print(f"   - Correlação chuva~umidade: {df_features['rain'].corr(df_features['soil_moist_avg']):.3f}")
    
    print("\n" + "=" * 70)