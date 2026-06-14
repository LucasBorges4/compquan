# Modelagem do Problema de Irrigação com Base no WHIN

## 1. Objetivo

Modelar a decisão de irrigação como um problema de otimização combinatória a partir dos dados do dataset WHIN, usando uma formulação compatível com QUBO/QAOA.

O problema não é apenas "irrigar ou não irrigar" em cada timestamp. Ele envolve:

- a leitura do estado do solo e do clima em instantes discretos;
- a escolha de uma janela de decisão mais grossa do que a frequência nativa do sensor;
- a persistência física da água no solo após a aplicação;
- restrições operacionais do sistema de irrigação.

## 1.1 Escopo do trabalho em 5W2H

| Item | Definição |
|---|---|
| What | Modelar a irrigação como um problema de otimização combinatória com formulação clássica, binária, QUBO e interpretação para QAOA. |
| Why | Porque a escolha da irrigação afeta consumo de água, eficiência operacional e resposta hídrica do solo, e o problema cresce combinatoriamente. |
| Where | No contexto de estações do dataset WHIN, que contém medições meteorológicas e de umidade do solo por tempo e por estação. |
| When | Em janelas discretas de decisão derivadas da série temporal, preferencialmente 1h, 3h ou 6h para manter o problema tratável. |
| Who | O grupo do trabalho fará a modelagem, a análise do dataset e a formulação matemática; o sistema simulado representa o tomador de decisão de irrigação. |
| How | A partir das variáveis do WHIN, serão extraídas features, definidos custos e penalidades, construída a formulação QUBO e interpretado o Hamiltoniano de custo. |
| How much | Custo financeiro direto praticamente nulo, pois o trabalho usa dados públicos e execução local; o custo principal é computacional, medido em variáveis, qubits e tempo de análise. |
| How many | Serão necessários 4 blocos principais: análise do problema, formulação matemática, QUBO/Hamiltoniano e discussão final. Em escala prática, 3-4 estações e 3-4 janelas por instância protótipo. |

### 1.2 O que será feito

1. Identificar o problema real de irrigação a partir do WHIN.
2. Definir as variáveis de decisão e as variáveis de estado do solo.
3. Construir as features físicas e meteorológicas.
4. Formular a função objetivo e as restrições.
5. Converter a formulação para variáveis binárias.
6. Escrever a versão QUBO com penalidades e acoplamento temporal.
7. Descrever a passagem QUBO → Ising → Hamiltoniano de custo.
8. Justificar a adequação do problema ao QAOA.

---

## 2. Base de Dados WHIN

O dataset possui observações por estação com as seguintes famílias de variáveis:

- `station_id`: identificador da estação
- `observation_time`: timestamp da leitura
- `temp`, `humidity`, `solar_radiation`, `wind_speed_mph`
- `rain`, `rain_inches_last_hour`
- `soil_temp_1..4`
- `soil_moist_1..4`

### 2.1 Interpretação física das variáveis

- `soil_moist_1..4` representam o estado hídrico em diferentes profundidades.
- `rain` representa entrada natural de água no sistema.
- `temp`, `humidity`, `solar_radiation` e `wind_speed_mph` aumentam a demanda evaporativa.
- `observation_time` define a linha do tempo sobre a qual a decisão será construída.

### 2.2 Frequência temporal

O WHIN pode ter granularidade nativa fina, como 15 minutos, mas isso não deve ser usado diretamente como variável de decisão se o objetivo for manter um QUBO tratável.

Por isso, a modelagem separa:

- `Δt_medicao`: intervalo nativo das observações
- `Δt_decisao`: janela usada na otimização, por exemplo 1h, 3h ou 6h
- `τ_irrigacao`: duração física do evento de irrigação

---

## 3. Variáveis do Problema

### 3.1 Variável de decisão

Definimos:

```text
x[i,t] ∈ {0,1}
```

onde:

- `i` é a estação ou setor de irrigação
- `t` é a janela de decisão
- `x[i,t] = 1` significa iniciar irrigação no setor `i` na janela `t`
- `x[i,t] = 0` significa não irrigar naquele intervalo

### 3.2 Variável de estado

A variável física de estado não deve ser binária. Ela representa a condição do solo após chuva, irrigação e evapotranspiração:

```text
d[i,t] ≥ 0
```

onde `d[i,t]` é o déficit hídrico do setor `i` na janela `t`.

Em termos práticos:

```text
d[i,t] = max(0, threshold_moist - soil_moist_avg[i,t])
```

com:

- `threshold_moist`: limiar mínimo aceitável de umidade
- `soil_moist_avg`: média das quatro profundidades do solo

---

## 4. Construção das Features

### 4.1 Umidade média do solo

```text
soil_moist_avg = (soil_moist_1 + soil_moist_2 + soil_moist_3 + soil_moist_4) / 4
```

Essa é a aproximação mais simples do estado hídrico do perfil.

### 4.2 Déficit hídrico

```text
dryness_score[i,t] = max(0, (threshold_moist - soil_moist_avg[i,t]) / threshold_moist)
```

Interpretação:

- valor próximo de 0: solo próximo do ideal
- valor alto: solo seco e candidato à irrigação

### 4.3 Chuva recente

```text
recent_rain[i,t] = soma da chuva nas últimas 24h
```

Essa variável reduz a necessidade de irrigar logo após precipitação natural.

### 4.4 Pressão evapotranspirativa

Construída a partir de:

- temperatura
- umidade relativa
- radiação solar
- vento

Ela representa a tendência do solo perder água rapidamente.

---

## 5. Modelo Físico Simplificado

O solo responde à irrigação com atraso e memória. A irrigação em `t` não afeta apenas `t`, mas também `t+1`, `t+2` e assim por diante.

### 5.1 Dinâmica conceitual

```text
irrigação -> infiltração -> redistribuição -> evapotranspiração
```

### 5.2 Equação recursiva simplificada

Uma forma prática de representar isso é:

```text
d[i,t+1] = d[i,t] - η_irrigação · x[i,t] - η_chuva · rain[i,t] + ET[i,t] + drainage[i,t]
```

onde:

- `η_irrigação` é a eficiência de aplicação
- `η_chuva` é a contribuição da chuva para reduzir déficit
- `ET[i,t]` é a perda por evapotranspiração
- `drainage[i,t]` é a drenagem/perda para camadas mais profundas

Essa equação é conceitual e serve para guiar a penalização temporal no QUBO.

---

## 6. Função Objetivo

O objetivo é minimizar o custo total da agenda de irrigação:

```text
min Σ_i Σ_t [c[i,t] · x[i,t]] + penalidades
```

onde `c[i,t]` combina:

- necessidade hídrica
- penalidade por chuva recente
- pressão evaporativa

Uma forma prática é:

```text
c[i,t] = α · dryness_score[i,t] + β · rain_penalty[i,t] + γ · evapotranspiration_pressure[i,t]
```

---

## 7. Restrições Operacionais

### 7.1 Capacidade simultânea

O sistema não pode irrigar todos os setores ao mesmo tempo:

```text
Σ_i x[i,t] ≤ k_max
```

onde `k_max` é o número máximo de setores que podem operar simultaneamente.

### 7.2 Janela preferencial

Em geral, a irrigação deve ocorrer em janelas de menor perda por evaporação, como:

- madrugada
- início da noite

Isso pode ser modelado como um termo de preferência temporal.

### 7.3 Continuidade operacional

Evita alternância artificial entre ligar/desligar o sistema em janelas consecutivas.

---

## 8. Formulação QUBO

A formulação QUBO deve representar:

- custo local da irrigação
- penalidade por exceder capacidade
- penalidade por irrigar após chuva
- acoplamento temporal entre janelas consecutivas

### 8.1 Forma geral

```text
min x^T Q x
```

### 8.2 Diagonal de Q

Para cada variável `x[i,t]`:

```text
Q[(i,t),(i,t)] = α · dryness_score[i,t] + β · rain_penalty[i,t] + γ · evapotranspiration_pressure[i,t] - δ · preferred_window(i,t)
```

### 8.3 Termos de capacidade

Para setores diferentes na mesma janela:

```text
Q[(i,t),(j,t)] += P_capacity,   i ≠ j
```

Esse termo penaliza excesso de setores simultâneos.

### 8.4 Termos temporais

Para a mesma estação em janelas consecutivas:

```text
Q[(i,t),(i,t+1)] += -P_continuity + P_memory(i,t)
```

Interpretação:

- `-P_continuity`: incentiva uma solução operacionalmente estável
- `P_memory(i,t)`: aproxima a persistência da umidade no solo após irrigação

### 8.5 Leitura correta do termo temporal

Esse termo não significa que a irrigação deve continuar sempre.
Ele significa que a decisão em `t` tem efeito físico em `t+1`, então o modelo não pode tratar cada janela como independente.

---

## 9. Mapeamento das Variáveis do Dataset para o Modelo

| Variável WHIN | Papel na modelagem |
|---|---|
| `soil_moist_1..4` | Cálculo de `soil_moist_avg` e `dryness_score` |
| `rain`, `rain_inches_last_hour` | Cálculo de `recent_rain` e `rain_penalty` |
| `temp` | Pressão térmica e evapotranspiração |
| `humidity` | Redução ou aumento da demanda evaporativa |
| `solar_radiation` | Intensidade de evaporação |
| `wind_speed_mph` | Transporte de vapor e perda hídrica |
| `observation_time` | Indexação temporal das janelas |
| `station_id` | Separação por setor ou estação |

---

## 10. Escolha da Janela de Decisão

### 10.1 Recomendação prática

Para o problema ser tratável em QAOA:

- `15 min`: muito fino para instâncias grandes
- `1 h`: ainda detalhado
- `3 h`: bom equilíbrio
- `6 h`: mais viável para protótipo quântico

### 10.2 Critério de escolha

A janela deve ser grande o suficiente para:

- reduzir o número de variáveis
- capturar o efeito físico da irrigação

Mas não tão grande a ponto de:

- esconder a dinâmica do solo
- perder a janela ótima de aplicação

---

## 11. Parâmetros Físicos para Calibração

Os principais parâmetros a estimar ou fixar a partir dos dados e da literatura são:

- `threshold_moist`
- `η_irrigação`
- `η_chuva`
- `field_capacity`
- `wilting_point`
- `evapotranspiration_daily`
- `infiltration_rate`
- `drainage_rate`

Esses parâmetros não precisam ser todos estimados diretamente do WHIN, mas devem ser coerentes com o comportamento observado.

---

## 12. Limitações da Formulação

1. A média das quatro profundidades simplifica demais o perfil do solo.
2. O dataset não descreve diretamente tipo de solo, cultura ou textura.
3. A relação entre chuva e umidade tem atraso e não é linear.
4. A disponibilidade de irrigação por setor pode variar na prática.
5. A modelagem QUBO captura bem decisões discretas, mas aproxima a dinâmica contínua do solo.

---

## 13. Formulação Resumida

### Variáveis

```text
x[i,t] ∈ {0,1}
d[i,t] ≥ 0
```

### Objetivo

```text
min x^T Q x
```

### Estrutura de Q

```text
Q = Q_local + Q_capacity + Q_rain + Q_time
```

onde:

- `Q_local` representa o custo hídrico local
- `Q_capacity` representa a restrição operacional
- `Q_rain` penaliza irrigação após chuva
- `Q_time` representa memória e continuidade temporal

---

## 14. Conclusão

A modelagem correta para o WHIN não deve tratar cada timestamp como uma decisão isolada.

O problema precisa refletir três níveis:

1. leitura do estado do solo e clima;
2. decisão binária por janela agregada;
3. evolução física do solo após a irrigação.

Essa separação torna a formulação mais fiel ao domínio agronômico e evita que o QUBO vire apenas uma tabela de custos sem memória temporal.
