# Plano de Desenvolvimento - Otimização de Irrigação com QUBO/QAOA

## Dataset: dimitriosntentia/whin-data

### Informações do Dataset

**Colunas disponíveis:**
- `station_id` - Identificador único da estação
- `latitude`, `longitude` - Coordenadas geográficas
- `name` - Nome da estação
- `observation_time` - Timestamp da observação
- `temp`, `temp_high`, `temp_low` - Temperatura (°F)
- `humidity` - Umidade relativa do ar (%)
- `solar_radiation`, `solar_radiation_high` - Radiação solar
- `rain`, `rain_inches_last_hour` - Precipitação
- `wind_speed_mph`, `wind_direction_degrees`, `wind_gust_speed_mph`, `wind_gust_direction_degrees` - Dados de vento
- `pressure_in_hg` - Pressão atmosférica
- `soil_temp_1`, `soil_temp_2`, `soil_temp_3`, `soil_temp_4` - Temperatura do solo (4 profundidades)
- `soil_moist_1`, `soil_moist_2`, `soil_moist_3`, `soil_moist_4` - Umidade do solo (4 profundidades)
- `observation_time` deve ser tratado separadamente da janela de decisão; a granularidade original pode não coincidir com a granularidade usada no QUBO

---

## 1. Análise Inicial do Dataset

### 1.1 Estrutura
- Verificar tipos de dados para cada coluna
- Contar número total de linhas/registros
- Identificar número de estações únicas
- Determinar intervalo temporal (data início/fim)
- Contar valores ausentes (`NaN`) por coluna
- Calcular frequência temporal média das observações por estação
- Identificar a granularidade nativa do sensor e a granularidade agregada da decisão

### 1.2 Métricas Específicas
```python
# Estações únicas
n_stations = df['station_id'].nunique()

# Intervalo temporal
time_min = df['observation_time'].min()
time_max = df['observation_time'].max()

# Frequência média
frequency = df.groupby('station_id')['observation_time'].apply(
    lambda x: pd.to_datetime(x).diff().median()
)
```

---

## 2. Limpeza e Preparação

### 2.1 Transformações de Tempo
- Converter `observation_time` para datetime
- Ordenar DataFrame por `station_id` e `observation_time`
- Tratar valores ausentes:
  - `soil_moist_*`: interpolação linear ou mediana por estação
  - `rain`: substituir por 0 (ausência de dados = sem chuva)
  - `temp`, `humidity`: interpolação por estação

### 2.2 Features de Tempo
- `date` - data extraída
- `hour` - hora do dia (0-23)
- `native_window` - janela nativa do sensor
- `time_window` - janela agregada usada na otimização

### 2.3 Validações
- Consistência de chuva (valores negativos → 0)
- Temperatura plausível (-40°F a 120°F)
- Umidade do ar (0-100%)
- Umidade do solo (escala específica do sensor)

---

## 3. Estatísticas e Visualizações

### 3.1 Distribuições
- Histogramas de `soil_moist_1-4`
- Boxplots por estação
- KDE de variáveis meteorológicas

### 3.2 Séries Temporais
- Umidade do solo por estação (média das 4 profundidades)
- Tendências de longo prazo
- Estações mais secas vs. mais úmidas

### 3.3 Correlações
- Matriz de correlação: rain, temp, humidity, solar_radiation, soil_moist_*
- Heatmap de correlações
- Análise de lag (chuva → umidade do solo)

### 3.4 Períodos Críticos
- Períodos secos (>24h sem chuva + umidade < threshold)
- Períodos com chuva recente (<24h após precipitação)

---

## 4. Transformação em Problema de Irrigação

### 4.1 Definições
- **Limiar de umidade mínima (`threshold_moist`)**: valor crítico para irrigação
- **Déficit hídrico**: `threshold_moist - soil_moist_avg` (se positivo)
- **Risco de ressecamento**: déficit acumulado ao longo do tempo
- **Janela de decisão**: bloco temporal no qual a variável binária é avaliada
- **Duração física da irrigação**: tempo real de aplicação de água por setor, que pode atravessar mais de uma janela

### 4.2 Lógica de Decisão
```
x[i,t] = 1 → irrigar estação i na janela t
x[i,t] = 0 → não irrigar
```

---

## 5. Engenharia de Features

### 5.1 Features Principais
| Feature | Fórmula | Descrição |
|---------|---------|-----------|
| `soil_moist_avg` | `(m1 + m2 + m3 + m4) / 4` | Umidade média do perfil |
| `soil_temp_avg` | `(t1 + t2 + t3 + t4) / 4` | Temperatura média do solo |
| `recent_rain` | `sum(rain[-24h])` | Chuva acumulada 24h |
| `dryness_score` | `max(0, (threshold - moist_avg) / threshold)` | Deficit hídrico normalizado |
| `irrigation_need_score` | `dryness_score` | Necessidade de irrigação |

### 5.2 Penalidades
| Feature | Fórmula | Uso |
|---------|---------|-----|
| `rain_penalty` | `exp(-recent_rain / decay_factor)` | Penalizar irrigação após chuva |
| `heat_penalty` | `temp * solar_radiation * (1 - humidity/100)` | Estresse hídrico por calor |
| `evaporation_pressure` | combinação de temp, radiação, vento, umidade | Pressão evapotranspirativa |

### 5.3 Custo de Irrigação
| Feature | Fórmula |
|---------|---------|
| `cost_it` | `irrigation_need_score + rain_penalty + heat_penalty` |
| `priority_it` | `dryness_score` (priorizar estações secas) |
| `memory_it` | função de infiltração, redistribuição e ET usada no acoplamento temporal |

---

## 6. Instância Pequena para QAOA

### 6.1 Parâmetros
- **n_estações**: 3-4 estações (selecionadas pelas maiores necessidades)
- **n_janelas**: 3-4 janelas temporais consecutivas
- **n_qubits**: n_estações × n_janelas = 9-16 qubits
- **Δt_decisão**: 1h, 3h ou 6h, escolhida para balancear fidelidade e tamanho do problema

### 6.2 Seleção de Dados
```python
# Selecionar estações com maior dryness_score médio
top_stations = df.groupby('station_id')['dryness_score'].mean().nlargest(4).index

# Selecionar janelas consecutivas (usando intervalo nativo)
time_windows = df['time_window'].unique()[-4:]  # Últimas 4 janelas
```

### 6.3 Matriz de Custos
```python
c[station_id, time_window] = irrigation_need_score + rain_penalty
```

---

## 7. Formulação QUBO

### 7.1 Função Objetivo Geral
```
min x^T Q x = Σ_i Σ_t c[i,t] · x[i,t] + penalidades + acoplamento temporal
```

### 7.2 Componentes da Matriz Q

#### 7.2.1 Custo Linear (Diagonal)
```
Q[(i,t), (i,t)] = c[i,t]
```

#### 7.2.2 Penalidade de Estações Críticas
```
Se dryness_score[i,t] > threshold_crítico:
    Q[(i,t), (i,t)] -= P_critical (incentivo)
```

#### 7.2.3 Limite de Capacidade
```
Restrição: Σ_i x[i,t] ≤ k_max (máximo de setores simultâneos)

Penalidade: P_capacity · (Σ_i x[i,t] - k_max)²
```

Ao expandir o quadrado, o termo linear precisa entrar no diagonal:
```
P_capacity · (Σ_i x[i,t] - k_max)²
= P_capacity · (Σ_i x[i,t])² - 2k_max P_capacity · Σ_i x[i,t] + const
```

#### 7.2.4 Penalidade por Chuva Recente
```
Se recent_rain[i,t] > 0:
    Q[(i,t), (i,t)] += P_rain
```

#### 7.2.5 Acoplamento Temporal
```
Q[(i,t), (i,t+1)] += -P_continuity + P_memory(i,t)
```
Esse termo representa continuidade operacional mínima e memória hídrica do solo.

### 7.3 Formato Final
```
Q = diag(c) + P_capacity · A^T A + P_rain · R + P_time · T
```
Onde:
- `A` é a matriz de restrição de capacidade
- `R` é a penalidade por chuva
- `T` é o acoplamento temporal entre janelas consecutivas

---

## 8. Código Python (Estrutura Modular)

### 8.1 Módulos
```python
# irrigation_data.py
- load_kaggle_dataset()
- clean_and_prepare()
- generate_time_features()

# irrigation_features.py  
- calculate_soil_moisture_avg()
- calculate_dryness_score()
- calculate_penalties()

# irrigation_qubo.py
- build_cost_matrix()
- build_qubo_matrix()
- brute_force_solve()

# irrigation_analysis.py
- explore_dataset()
- generate_visualizations()
- find_critical_periods()
```

### 8.2 Pipeline
1. Download → 2. Limpeza → 3. Features → 4. Instância → 5. QUBO → 6. Validação

---

## 9. Separação de Responsabilidades

| Etapa | Arquivo | Função Principal |
|-------|---------|------------------|
| Análise exploratória | `notebooks/01_exploracao.ipynb` | Estatísticas descritivas |
| Engenharia de features | `src/features.py` | Feature engineering |
| Modelagem matemática | `src/model.py` | Definição de variáveis, constraints |
| QUBO | `src/qubo.py` | Construção da matriz Q |
| QAOA | `src/qaoa_solver.py` | Interface com Qiskit (próximo passo) |

---

## 10. Insights para Relatório Acadêmico

### 10.1 Natureza Combinatória
- Decisão binária tr discretiza o espaço de soluções
- Cada combinação válida é uma agenda de irrigação factível
- Número de combinações: 2^(n×m) - cresce exponencialmente

### 10.2 Complexidade
- **n qubits = n_estações × n_janelas_tempo**
- Para 10 estações × 7 dias = 70 qubits
- QAOA fornece aproximação com circuitos logarítmicos
- Se a janela de decisão cai para 15 min, o número de variáveis cresce muito rápido e o problema deixa de ser prático para instâncias maiores

### 10.3 Limitações Práticas
- Simplificação: umidade média = representatividade do perfil
- Não considera: drenagem, tipo de solo, cultura
- Janela temporal fixa pode não capturar variabilidade real

### 10.4 Por que QAOA?
- Problemas NP-hard de alocação de recursos
- Potencial speedup quadrático/logarítmico
- Robustez a ruído (NISQ era)
- Escalabilidade para sistemas multi-estação
- A escolha de `time_window` precisa equilibrar fidelidade física e número de qubits

### 10.5 Simplificações Agronômicas
- Umbral de umidade único para todas as estações
- Sem consideração de cultura específica
- Perfil de umidade médio ignora variação vertical
- Chuva recente usa janela fixa de 24h
- Custo uniforme de irrigação (não considera distância/vazão)

---

## Estrutura de Arquivos

```
compquan/
├── notebooks/
│   ├── 01_exploracao.ipynb
│   └── 02_qubo_analysis.ipynb
├── src/
│   ├── __init__.py
│   ├── irrigation_data.py
│   ├── irrigation_features.py
│   ├── irrigation_qubo.py
│   └── irrigation_analysis.py
├── data/
│   └── (dados baixados)
├── outputs/
│   ├── figures/
│   └── qubo_matrices/
├── PLAN.md
└── requirements.txt
```

---

## Próximos Passos

1. ✅ Criar estrutura de diretórios
2. ✅ Implementar carregamento e análise inicial (irrigation_data.py)
3. ✅ Desenvolver pipeline de feature engineering (irrigation_features.py)  
4. ✅ Construir matriz QUBO para instância pequena (irrigation_qubo.py)
5. ✅ Validar com força bruta
6. ✅ Executar relatório com dados simulados (scripts/final_report.py)

**Status**: Pipeline validado - pronto para integração com Qiskit QAOA.

---

## Resultados da Análise (com dados simulados)

### Estrutura do Dataset
- **Linhas**: 5000 (10 estações × 500 observações)
- **Colunas**: 26 (todas as colunas WHIN previstas)
- **Estações**: STA000-STA009

### Features Criadas
| Feature | Média | Desvio |
|---------|-------|--------|
| soil_moist_avg | 30.02 | 2.98 |
| dryness_score | 0.042 | 0.055 |
| irrigation_need_score | 0.069 | 0.074 |

### Instância QAOA
- **Dimensão**: 4×4 = 16 qubits
- **Combinações possíveis**: 65.536

### Solução Ótima (força bruta)
- **Valor objetivo**: -1.963
- **Estações irrigadas**: STA002, STA004, STA007 (máximo 1 por janela)

### Arquivos Gerados
```
compquan/
├── src/           # Módulos Python
├── notebooks/     # Jupyter notebooks
├── scripts/       # Scripts executáveis
├── outputs/       # Insights e figuras
└── data/          # Cache de dados
```

---

## Integração com Dataset Real

Para usar dados reais do Kaggle após configurar credenciais:

```python
# scripts/run_with_real_data.py (criar)
from src.irrigation_data import load_kaggle_csv, clean_and_prepare, generate_time_features
from src.irrigation_features import prepare_all_features
from src.irrigation_qubo import select_small_instance, build_qubo_matrix
from src.irrigation_analysis import explore_dataset

df = load_kaggle_csv("dimitriosntentia/whin-data")
df = clean_and_prepare(df)
df = generate_time_features(df)
df = prepare_all_features(df)
explore_dataset(df)  # Estatísticas reais

instance = select_small_instance(df)
Q, var_index = build_qubo_matrix(df, ...)
```

O dataset WHIN está disponível em https://www.kaggle.com/datasets/dimitriosntentia/whin-data
