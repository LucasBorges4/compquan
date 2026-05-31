"""Módulo de análise exploratória e visualizações."""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns


def explore_dataset(df: pd.DataFrame) -> None:
    """
    Exibe análise exploratória básica do dataset.
    """
    print("=" * 50)
    print("ANÁLISE EXPLORATÓRIA DO DATASET WHIN")
    print("=" * 50)
    
    print(f"\n📊 Formato: {df.shape[0]} linhas × {df.shape[1]} colunas")
    print(f"\n📍 Estações únicas: {df['station_id'].nunique()}")
    print(f"\n⏱️ Intervalo temporal:")
    print(f"   Início: {df['observation_time'].min()}")
    print(f"   Fim:    {df['observation_time'].max()}")
    
    print(f"\n❓ Valores ausentes por coluna:")
    missing = df.isnull().sum()
    for col in df.columns:
        if missing[col] > 0:
            print(f"   {col}: {missing[col]} ({missing[col]/len(df)*100:.1f}%)")


def plot_soil_moisture_distributions(df: pd.DataFrame, save_path: str = None) -> None:
    """
    Plota distribuição das 4 profundidades de umidade do solo.
    """
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    moist_cols = ['soil_moist_1', 'soil_moist_2', 'soil_moist_3', 'soil_moist_4']
    
    for ax, col in zip(axes.flatten(), moist_cols):
        if col in df.columns:
            df[col].hist(ax=ax, bins=50, edgecolor='black')
            ax.set_title(f'Distribuição {col}')
            ax.set_xlabel('Umidade')
            ax.set_ylabel('Frequência')
    
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.show()


def plot_soil_moisture_time_series(
    df: pd.DataFrame, 
    n_stations: int = 5, 
    save_path: str = None
) -> None:
    """
    Plota série temporal de umidade média do solo para top N estações.
    """
    if 'soil_moist_avg' not in df.columns:
        return
    
    top_stations = df.groupby('station_id')['soil_moist_avg'].mean().nsmallest(n_stations).index
    
    fig, ax = plt.subplots(figsize=(14, 6))
    
    for station in top_stations:
        station_data = df[df['station_id'] == station].sort_values('observation_time')
        ax.plot(
            station_data['observation_time'], 
            station_data['soil_moist_avg'],
            label=f'Estação {station}', 
            alpha=0.7
        )
    
    ax.set_xlabel('Data/Hora')
    ax.set_ylabel('Umidade Média do Solo')
    ax.set_title(f'Série Temporal - Top {n_stations} Estações Mais Secas')
    ax.legend(loc='best')
    plt.xticks(rotation=45)
    
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.show()


def plot_correlation_heatmap(df: pd.DataFrame, save_path: str = None) -> None:
    """
    Plota heatmap de correlações entre variáveis meteorológicas e umidade.
    """
    cols_of_interest = [
        'temp', 'humidity', 'solar_radiation', 'rain',
        'wind_speed_mph', 'soil_moist_avg'
    ]
    available = [c for c in cols_of_interest if c in df.columns]
    
    corr_matrix = df[available].corr()
    
    fig, ax = plt.subplots(figsize=(10, 8))
    sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', center=0, ax=ax)
    ax.set_title('Correlação: Clima vs Umidade do Solo')
    
    if save_path:
        plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.show()


def identify_dry_periods(
    df: pd.DataFrame, 
    moisture_threshold: float = 30.0
) -> pd.DataFrame:
    """
    Identifica períodos secos por estação.
    
    Args:
        df: DataFrame com soil_moist_avg
        moisture_threshold: Limiar para considerar seca
    
    Returns:
        DataFrame com estatísticas de períodos secos
    """
    if 'soil_moist_avg' not in df.columns:
        return pd.DataFrame()
    
    dry_periods = df[df['soil_moist_avg'] < moisture_threshold].copy()
    
    summary = dry_periods.groupby('station_id').agg({
        'soil_moist_avg': ['mean', 'std'],
        'time_window': 'count'
    }).round(2)
    
    summary.columns = ['moist_mean', 'moist_std', 'n_dry_observations']
    summary = summary.sort_values('moist_mean')
    
    return summary


def identify_rain_impact(
    df: pd.DataFrame, 
    rain_threshold: float = 0.1
) -> pd.DataFrame:
    """
    Analisa o impacto da chuva na umidade do solo.
    
    Args:
        df: DataFrame com rain e soil_moist_avg
        rain_threshold: Limiar para considerar chuva significativa
    
    Returns:
        Estatísticas de impacto
    """
    rain_col = 'rain' if 'rain' in df.columns else 'rain_inches_last_hour'
    
    with_rain = df[df[rain_col] >= rain_threshold]['soil_moist_avg'].mean()
    without_rain = df[df[rain_col] < rain_threshold]['soil_moist_avg'].mean()
    
    return pd.DataFrame({
        'condition': ['Com chuva', 'Sem chuva'],
        'avg_soil_moisture': [with_rain, without_rain]
    })