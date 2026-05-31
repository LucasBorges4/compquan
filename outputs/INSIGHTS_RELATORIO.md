# Insights Acadêmicos - Otimização de Irrigação com QUBO/QAOA

## Por que o problema é combinatório?

O problema de decisão de irrigação é **combinatório** porque envolve:

1. **Decisões discretas**: Cada estação/setor `i` em cada janela temporal `t` requer uma decisão binária: irrigar (`x[i,t]=1`) ou não irrigar (`x[i,t]=0`).

2. **Combinatória exponencial**: Para `n` estações e `m` janelas temporais, há `n × m` variáveis binárias e `2^(n×m)` combinações possíveis. Cada combinação representa uma "agenda" de irrigação diferente, e o desafio é encontrar a agenda ótima.

3. **Constraint combinatorics**: Restrições como "máximo de K setores simultâneos" ou "estações críticas devem ser irrigadas" criam dependências entre variáveis, tornando o espaço de busca irrestrito inválido para a maioria das combinações.

---

## Complexidade computacional

### Crescimento exponencial das agendas

| Estações (n) | Janelas (m) | Variáveis | Combinações |
|--------------|-------------|-----------|-------------|
| 3 | 3 | 9 qubits | 512 |
| 4 | 4 | 16 qubits | 65.536 |
| 5 | 5 | 25 qubits | ~33.5M |
| 10 | 10 | 100 qubits | ~1.3×10³⁰ |

### Relação variáveis ↔ qubits

- **1 qubit = 1 variável binária**
- Para QAOA: precisimos codificar cada combinação `(i,t)` como um qubit físico ou lógico
- **Overhead de embedding**: Em hardware real (D-Wave), cada qubit pode precisar de múltiplos qubits físicos devido a restrições de conectividade

### Limitações práticas

1. **Quantum decoherence**: Hardware NISQ tem tempo limitado de execução
2. **Embedding overhead**: Resolução de ~100-500 qubits disponíveis vs. 1000+ necessários para problemas reais
3. **Readout errors**: Erros de medição introduzem ruído nas soluções
4. **Parametrização**: QAOA requer otimização de parâmetros contínuos (γ, β)

---

## Por que QAOA é uma abordagem interessante?

### Vantagens teóricas

1. **Approximation guarantee**: Para problemas NP-hard, QAOA pode fornecer aproximação com razão `α ≈ 0.6923` (para QUBO específico)

2. **Escalabilidade polinomial**: Se o número de qubits cresce linearmente com o problema, mas o *circuit depth* cresce logaritmicamente, QAOA oferece speedup

3. **Híbrido clássico-quântico**: Loop de otimização clássica para parâmetros permite adaptação a limitações de hardware

4. **Robustez a ruído**: Medido pelo gap espectral do Hamiltoniano; problemas de irrigação tendem a ter gap razoável

### Comparação com métodos clássicos

| Método | Complexidade | Scalabilidade | Qualidade solução |
|--------|--------------|---------------|-------------------|
| Força bruta | O(2^n) | 20-25 vars max | Ótima |
| Simulated Annealing | O(n²×iter) | 1000+ vars | Boa |
| QAOA (ideal) | O(n×p) | 100-500 vars (NISQ) | Aproximação |

---

## Simplificações agronômicas adotadas

### 1. Representação do solo

- **Assunção**: Umidade média das 4 profundidades representa o "estado hídrico"
- **Limitação**: Raiz de culturas tem perfis de extração hídrica específicos
- **Impacto**: Perde informação vertical de evapotranspiração

### 2. Limiar único de umidade

- **Assunção**: Um limiar `threshold_moist` válido para todas as estações
- **Realidade**: Drenagem, tipo de solo e cultura variam significativamente
- **Solução futura**: Mapear threshold por tipo de solo/cultura

### 3. Janelas temporais fixas

- **Assunção**: Intervalo nativo do dataset é apropriado
- **Realidade**: Irrigação pode precisar de resolução horária ou diurna
- **Tradeoff**: Resolução fina aumenta qubits exponencialmente

### 4. Custo uniforme

- **Assunção**: `cost_it` é idêntico para todas as estações
- **Realidade**: Distância, vazão e tipo de irrigação variam
- **Extensão**: Adicionar `distance[i]` ou `water_need[crop_type]`

### 5. Sem forecast

- **Assunção**: Decisões baseadas em dados observados apenas
- **Extensão**: Integrar previsão do tempo para janelas futuras

---

## Formulação QUBO - Detalhes matemáticos

### Função objetivo

Dada a matriz de custos `c[i,t]`:

```
min x^T Q x

onde:
Q[(i,t), (i,t)] = c[i,t]  -- custo de irrigar estação i em janela t
Q[(i,t), (j,t)] = 2·P -- penalidade por irrigar múltiplas estações no mesmo t
```

### Decisão binária

- `x[i,t] ∈ {0,1}` representa qubit físico
- QAOA encontra |ψ(γ,β)⟩ = e^(-iβB)e^(-iγC)|+⟩^⊗n
- Medição fornece candidato para agenda ótima

### Configurações de penalidade

| Penalidade | Peso típico | Objetivo |
|------------|-------------|----------|
| P_critical | 10.0 | Incentivar irrigação em estações secas |
| P_rain | 5.0 | Desincentivar irrigação após chuva |
| P_capacity | 2.0 | Limite de setores simultâneos |

---

## Próximos passos de implementação

1. **Validação com Qiskit**: Implementar QAOA variational
2. **Análise de convergência**: Comparar força bruta vs QAOA
3. **Scaling study**: Aumentar gradualmente n,m até limites de hardware
4. **Otimização híbrida**: Integrar forecast com modelo hídrico
5. **Benchmark**: Comparar com heurísticas clássicas (greedy, genetic algorithm)

---

## Resultados Experimentais (com dados simulados WHIN)

### Estatísticas das Features
| Feature | Média | Desvio Padrão | Min | Max |
|---------|-------|---------------|-----|-----|
| soil_moist_avg | 30.02 | 2.98 | 23.1 | 36.7 |
| dryness_score | 0.042 | 0.055 | 0.0 | 0.23 |
| irrigation_need_score | 0.069 | 0.074 | 0.0 | 0.45 |

### Instância QAOA 4×4
- **Qubits**: 16
- **Combinações**: 65.536
- **Coeficiente diagonal**: [-0.85, 4.00]

### Solução Ótima
```
Valor objetivo: -1.963
Estações irrigadas:
  - STA002 @ 2023-10-03 06:00
  - STA002 @ 2023-10-03 12:00  
  - STA004 @ 2023-10-03 18:00
  - STA007 @ 2023-10-03 00:00
```

### Correlações Observadas
- Chuva ~ Umidade: 0.023 (fraca)
- Umidade ~ Temperatura: 0.001 (muito fraca)

> Note: correlações simuladas são baixas por natureza aleatória dos dados mock; dados reais WHIN podem mostrar padrões mais fortes.