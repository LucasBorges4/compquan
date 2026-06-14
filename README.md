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

### Configuração Kaggle API

Para baixar o dataset real:

1. Crie conta em https://kaggle.com
2. Vá em "My Account" → "API" → "Create New Token"
3. Salve `kaggle.json` em `~/.kaggle/kaggle.json`
4. Execute: `chmod 600 ~/.kaggle/kaggle.json`

```bash
kaggle datasets download -d dimitriosntentia/whin-data
unzip whin-data.zip -d data/
```

## Uso Rápido (dados reais)

```python
from src.irrigation_data import load_kaggle_csv, clean_and_prepare, generate_time_features
from src.irrigation_features import prepare_all_features
from src.irrigation_qubo import select_small_instance, build_qubo_matrix

# Carregar dados reais (após config API)
df = load_kaggle_csv("dimitriosntentia/whin-data")

# Ou usar dados mock para teste
python scripts/final_report.py
```

## Formulação QUBO

### Camadas temporais
- `Δt_medicao`: frequência nativa do sensor, quando disponível
- `Δt_decisao`: janela agregada usada na otimização
- `τ_irrigacao`: duração física do evento de irrigação

### Variáveis
- `x[i,t] ∈ {0,1}`: iniciar irrigação no setor `i` na janela `t`
- `d[i,t]`: estado hídrico/deficit do solo no setor `i` na janela `t`

### Matriz Q

```
min x^T Q x

Q[(i,t),(i,t)] = c[i,t] + P_window(i,t) + P_switch
Q[(i,t),(j,t)] = 2 × P_capacity   (i ≠ j, mesma janela)
Q[(i,t),(i,t+1)] = -P_continuity + P_memory(i,t)
```

### Interpretação
- Coeficiente **negativo**: incentivo para irrigar quando o déficit hídrico é alto
- Coeficiente **positivo**: penalidade para irrigar após chuva, fora da janela preferencial ou acima da capacidade
- O termo temporal `Q[(i,t),(i,t+1)]` não representa só “persistência”; ele aproxima a memória do solo e reduz alternância artificial entre janelas

## Resultados

Instância 4×4:
- **16 qubits** necessários
- **65.536 combinações** possíveis
- Solução ótima: -1.963 (4 estações irrigadas)

## Próximos Passos

1. Integrar com Qiskit QAOA
2. Comparar performance QAOA vs força bruta
3. Escalar para instâncias maiores (10×10, 20×20)
