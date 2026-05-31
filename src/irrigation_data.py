"""Módulo para carregamento e preparação do dataset WHIN."""

import os
import pandas as pd
import numpy as np

try:
    import kagglehub
    KAGGLE_AVAILABLE = True
except ImportError:
    KAGGLE_AVAILABLE = False


def load_kaggle_csv(dataset_handle: str) -> pd.DataFrame:
    """
    Baixa um dataset do Kaggle e carrega o primeiro arquivo CSV encontrado.
    
    Args:
        dataset_handle: Nome do dataset no Kaggle (ex: "dimitriosntentia/whin-data")
    
    Returns:
        DataFrame com os dados carregados ou None se falhar
    """
    print(f"Baixando dataset: {dataset_handle}...")
    base_path = kagglehub.dataset_download(dataset_handle)
    
    for root, dirs, files in os.walk(base_path):
        for file in files:
            if file.endswith('.csv'):
                target_file = os.path.join(root, file)
                print(f"Arquivo encontrado: {target_file}")
                df = pd.read_csv(target_file)
                print(f"DataFrame carregado: {df.shape[0]} linhas, {df.shape[1]} colunas")
                return df
    
    print("Nenhum arquivo CSV encontrado no dataset.")
    return None


def clean_and_prepare(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpa e prepara o DataFrame para análise.
    
    Args:
        df: DataFrame bruto do dataset WHIN
    
    Returns:
        DataFrame limpo e preparado
    """
    # Converter timestamp
    df['observation_time'] = pd.to_datetime(df['observation_time'])
    
    # Ordenar por estação e tempo
    df = df.sort_values(['station_id', 'observation_time']).reset_index(drop=True)
    
    # Tratar valores ausentes em soil_moist
    moist_cols = ['soil_moist_1', 'soil_moist_2', 'soil_moist_3', 'soil_moist_4']
    for col in moist_cols:
        if col in df.columns:
            # Interpolação por estação
            df[col] = df.groupby('station_id')[col].transform(
                lambda x: x.interpolate(method='linear', limit_direction='both')
            )
    
    # Tratar rain: ausência = sem chuva
    rain_cols = ['rain', 'rain_inches_last_hour']
    for col in rain_cols:
        if col in df.columns:
            df[col] = df[col].fillna(0)
            df.loc[df[col] < 0, col] = 0  # Chuva negativa = erro
    
    # Tratar temp/humidity
    for col in ['temp', 'temp_high', 'temp_low', 'humidity']:
        if col in df.columns:
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)
    
    return df


def generate_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Gera features de tempo a partir de observation_time.
    
    Args:
        df: DataFrame preparado
    
    Returns:
        DataFrame com colunas adicionais: date, hour, time_window
    """
    df['date'] = df['observation_time'].dt.date
    df['hour'] = df['observation_time'].dt.hour
    
    # Janela temporal nativa (mantém intervalo original)
    df['time_window'] = df['observation_time'].dt.to_period('H').astype(str)
    
    return df


def get_dataset_summary(df: pd.DataFrame) -> dict:
    """
    Retorna resumo estatístico do dataset.
    
    Returns:
        Dicionário com métricas do dataset
    """
    summary = {
        'total_rows': len(df),
        'total_columns': len(df.columns),
        'n_stations': df['station_id'].nunique(),
        'time_range': f"{df['observation_time'].min()} a {df['observation_time'].max()}",
        'n_time_windows': df['time_window'].nunique(),
        'missing_values': df.isnull().sum().to_dict()
    }
    
    # Frequência média entre observações
    time_diffs = df.groupby('station_id')['observation_time'].diff().dropna()
    if len(time_diffs) > 0:
        summary['avg_observation_interval'] = time_diffs.mean()
    
    return summary