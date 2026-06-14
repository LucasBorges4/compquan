"""Módulo de engenharia de features para otimização de irrigação."""

import pandas as pd
import numpy as np


# Limiares configuráveis
DEFAULT_MOISTURE_THRESHOLD = 30.0
DEFAULT_RAIN_DECAY_HOURS = 24
DEFAULT_DRYNESS_CRITICAL_THRESHOLD = 0.5
DRYNESS_WEIGHT = 10.0  # Peso para escalar dryness_score


def calculate_soil_moisture_avg(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula a umidade média do solo entre as 4 profundidades.
    
    Args:
        df: DataFrame com colunas soil_moist_1 a soil_moist_4
    
    Returns:
        DataFrame com coluna soil_moist_avg adicionada
    """
    moist_cols = ['soil_moist_1', 'soil_moist_2', 'soil_moist_3', 'soil_moist_4']
    available = [c for c in moist_cols if c in df.columns]
    
    if available:
        df['soil_moist_avg'] = df[available].mean(axis=1)
    
    return df


def calculate_soil_temperature_avg(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula a temperatura média do solo entre as 4 profundidades.
    
    Args:
        df: DataFrame com colunas soil_temp_1 a soil_temp_4
    
    Returns:
        DataFrame com coluna soil_temp_avg adicionada
    """
    temp_cols = ['soil_temp_1', 'soil_temp_2', 'soil_temp_3', 'soil_temp_4']
    available = [c for c in temp_cols if c in df.columns]
    
    if available:
        df['soil_temp_avg'] = df[available].mean(axis=1)
    
    return df


def calculate_recent_rain(df: pd.DataFrame, window_hours: int = 24) -> pd.DataFrame:
    """
    Calcula a chuva acumulada nas últimas N horas para cada estação.
    
    Args:
        df: DataFrame preparado
        window_hours: Janela de tempo para acumular chuva
    
    Returns:
        DataFrame com coluna recent_rain adicionada
    """
    df['recent_rain'] = 0.0
    
    for station in df['station_id'].unique():
        mask = df['station_id'] == station
        station_data = df.loc[mask].sort_values('observation_time').copy()
        
        # Rolling por janela temporal real, não por contagem de linhas
        rain_col = 'rain' if 'rain' in df.columns else 'rain_inches_last_hour'
        if rain_col in df.columns:
            station_series = station_data.set_index('observation_time')[rain_col]
            rolling_rain = station_series.rolling(
                f'{window_hours}h', min_periods=1
            ).sum()
            df.loc[station_data.index, 'recent_rain'] = rolling_rain.values
    
    return df


def calculate_dryness_score(
    df: pd.DataFrame, 
    threshold: float = DEFAULT_MOISTURE_THRESHOLD
) -> pd.DataFrame:
    """
    Calcula o déficit hídrico normalizado (dryness_score).
    
    Args:
        df: DataFrame com soil_moist_avg
        threshold: Limiar mínimo de umidade considerado adequado
    
    Returns:
        DataFrame com coluna dryness_score adicionada
    """
    if 'soil_moist_avg' not in df.columns:
        df = calculate_soil_moisture_avg(df)
    
    df['dryness_score'] = np.maximum(0, (threshold - df['soil_moist_avg']) / threshold)
    return df


def calculate_rain_penalty(
    df: pd.DataFrame, 
    decay_factor: float = 1.0
) -> pd.DataFrame:
    """
    Calcula penalidade para irrigação logo após chuva.
    
    Penalidade decresce exponencialmente com a chuva acumulada recente.
    Maior chuva recente → maior penalidade → menor probabilidade de irrigar.
    
    Args:
        df: DataFrame com recent_rain
        decay_factor: Fator de decaimento da penalidade
    
    Returns:
        DataFrame com coluna rain_penalty adicionada
    """
    if 'recent_rain' not in df.columns:
        df = calculate_recent_rain(df)
    
    df['rain_penalty'] = np.exp(-df['recent_rain'] / decay_factor)
    return df


def calculate_evaporation_pressure(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula pressão evapotranspirativa baseada em temp, radiação, umidade e vento.
    
    Combina fatores meteorológicos que aumentam a demanda hídrica.
    
    Args:
        df: DataFrame com temp, humidity, solar_radiation, wind_speed_mph
    
    Returns:
        DataFrame com coluna evaporation_pressure adicionada
    """
    # Normalização básica (ajustar conforme unidades reais)
    temp_factor = df.get('temp', 70) / 100.0  # Assume temp média ~70°F
    radiation_factor = df.get('solar_radiation', 0) / 1000.0  # Normalizar
    humidity_factor = (100 - df.get('humidity', 50)) / 100.0  # Menor umidade = maior pressão
    wind_factor = df.get('wind_speed_mph', 5) / 20.0  # Normalizar
    
    df['evaporation_pressure'] = (
        temp_factor * radiation_factor * humidity_factor * wind_factor
    )
    return df


def calculate_irrigation_need_score(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula score combinado de necessidade de irrigação.
    
    Combina déficit hídrico e pressão evapotranspirativa.
    
    Args:
        df: DataFrame com dryness_score e evaporation_pressure
    
    Returns:
        DataFrame com coluna irrigation_need_score adicionada
    """
    if 'dryness_score' not in df.columns:
        df = calculate_dryness_score(df)
    
    if 'evaporation_pressure' not in df.columns:
        df = calculate_evaporation_pressure(df)
    
    df['irrigation_need_score'] = (
        df['dryness_score'] + df['evaporation_pressure']
    )
    return df


def calculate_cost_it(df: pd.DataFrame, penalty_weight: float = 1.0) -> pd.DataFrame:
    """
    Calcula custo total de irrigação para cada estação/tempo.
    
    custo = necessidade - penalidade_chuva (incentivo) + pressão_calor
    
    Args:
        df: DataFrame com irrigation_need_score, rain_penalty, evaporation_pressure
        penalty_weight: Peso da penalidade
    
    Returns:
        DataFrame com coluna cost_it adicionada
    """
    if 'irrigation_need_score' not in df.columns:
        df = calculate_irrigation_need_score(df)
    
    if 'rain_penalty' not in df.columns:
        df = calculate_rain_penalty(df)
    
    # Custo mais baixo = prioridade maior (menor custo = mais urgente irrigar)
    # rain_penalty baixa quando há chuva recente (incentivo para não irrigar)
    df['cost_it'] = (
        df['irrigation_need_score'] * (2 - df['rain_penalty']) +
        df['evaporation_pressure'] * penalty_weight
    )
    return df


def prepare_all_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Pipeline completo de engenharia de features.
    
    Args:
        df: DataFrame preparado e limpo
    
    Returns:
        DataFrame com todas as features calculadas
    """
    df = calculate_soil_moisture_avg(df)
    df = calculate_soil_temperature_avg(df)
    df = calculate_recent_rain(df)
    df = calculate_dryness_score(df)
    df = calculate_rain_penalty(df)
    df = calculate_evaporation_pressure(df)
    df = calculate_irrigation_need_score(df)
    df = calculate_cost_it(df)
    
    return df
