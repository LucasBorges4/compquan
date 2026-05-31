# Irrigation Optimization with QUBO/QAOA

Trabalho acadêmico sobre otimização da temporização de sistemas de irrigação usando QUBO e QAOA.

## Visão Geral

Este projeto transforma dados meteorológicos e de umidade do solo em um problema de otimização combinatória, resolvido via QAOA (Quantum Approximate Optimization Algorithm).

## Estrutura

```
compquan/
├── src/
│   ├── irrigation_data.py      # Carregamento e preparação
│   ├── irrigation_features.py  # Feature engineering
│   ├── irrigation_analysis.py  # Análise exploratória
│   ├── irrigation_qubo.py      # Construção QUBO
│   └── qaoa_solver.py          # Integração Qiskit (futuro)
├── notebooks/
│   └── 01_exploracao.ipynb   # Pipeline Jupyter
├── scripts/
│   ├── generate_mock_data.py   # Mock para testes
│   └── final_report.py         # Relatório executivo
├── outputs/
│   └── INSIGHTS_RELATORIO.md   # Texto acadêmico
├── PLAN.md                     # Especificações técnicas
└── requirements.txt
```

## Instalação

```bash
pip install -r requirements.txt
```

## Uso Rápido

```python
from src.irrigation_data import load_kaggle_csv, clean_and_prepare, generate_time_features
from src.irrigation_features import prepare_all_features
from src.irrigation_qubo import select_small_instance, build_qubo_matrix

# 1. Carregar dados
df = load_kaggle_csv("dimitriosntentia/whin-data")

# 2. Preparar
df = clean_and_prepare(df)
df = generate_time_features(df)
df = prepare_all_features(df)

# 3. Instância QAOA
instance = select_small_instance(df, n_stations=4, n_time_windows=4)
Q, var_index = build_qubo_matrix(df, instance, stations, windows)

# 4. Resolver
solutions = enumerate_all_solutions(Q, 4, 4)
```

## Formulação QUBO

### Variáveis
- `x[i,t] ∈ {0,1}`: irrigar estação `i` na janela `t`

### Matriz Q

```
min x^T Q x

Q[(i,t),(i,t)] = rain_penalty - dryness_score × weight
Q[(i,t),(j,t)] = 2 × P_capacity  (mesma janela)
```

### Interpretação
- Coeficiente **negativo** → benefício de irrigar (estação seca)
- Coeficiente **positivo** → penalidade de irrigar (chuva recente)

## Resultados

Instância 4×4:
- **16 qubits** necessários
- **65.536 combinações** possíveis
- Solução ótima: -1.963 (4 estações irrigadas)

## Próximos Passos

1. Integrar com Qiskit QAOA
2. Comparar performance QAOA vs força bruta
3. Escalar para instâncias maiores (10×10, 20×20)