"""Módulo preparatório para integração com Qiskit QAOA."""

import numpy as np


def qubo_to_qiskit_format(Q: np.ndarray) -> tuple:
    """
    Converte matriz QUBO para formato compatível com Qiskit.
    
    Args:
        Q: Matriz QUBO (n_vars × n_vars)
    
    Returns:
        Dicionário no formato {(i, j): coef} para Qiskit
    """
    n_vars = Q.shape[0]
    qubo_dict = {}
    
    for i in range(n_vars):
        if Q[i, i] != 0:
            qubo_dict[(i, i)] = float(Q[i, i])
        for j in range(i + 1, n_vars):
            if Q[i, j] != 0:
                qubo_dict[(i, j)] = float(Q[i, j])
    
    return qubo_dict


def solve_with_qaoa(
    Q: np.ndarray,
    p: int = 1,
    shots: int = 1024,
    backend=None
) -> dict:
    """
    Resolve QUBO usando QAOA do Qiskit.
    
    Args:
        Q: Matriz QUBO
        p: Profundidade do circuito
        shots: Número de shots
        backend: Backend quântico (None = simulador)
    
    Returns:
        Dicionário com melhor solução e resultados
    """
    try:
        from qiskit_optimization import QuadraticProgram
        from qiskit_optimization.algorithms import MinimumEigenOptimizer
        from qiskit_algorithms import QAOA
        from qiskit_algorithms.optimizers import COBYLA
        
        qubo_dict = qubo_to_qiskit_format(Q)
        
        # Criar problema
        qp = QuadraticProgram()
        n_vars = Q.shape[0]
        
        for i in range(n_vars):
            qp.binary_var(name=f'x{i}')
        
        # Adicionar função objetivo
        qp.minimize(linear={i: qubo_dict.get((i, i), 0) for i in range(n_vars)},
                    quadratic={(i, j): qubo_dict[(i, j)] 
                              for i in range(n_vars) 
                              for j in range(i + 1, n_vars) 
                              if (i, j) in qubo_dict})
        
        # QAOA
        optimizer = COBYLA(maxiter=100)
        qaoa = QAOA(optimizer=optimizer, reps=p, quantum_instance=backend)
        qaoa_solver = MinimumEigenOptimizer(qaoa)
        
        result = qaoa_solver.solve(qp)
        
        return {
            'solution': result.x,
            'objective_value': result.fval,
            'status': 'success'
        }
        
    except ImportError:
        return {'status': 'qiskit_not_installed'}


def analyze_solution_quality(Q: np.ndarray, x_opt: np.ndarray) -> dict:
    """
    Analisa a qualidade da solução ótima.
    
    Args:
        Q: Matriz QUBO
        x_opt: Solução binária
    
    Returns:
        Métricas de qualidade
    """
    obj_value = x_opt @ Q @ x_opt
    
    return {
        'n_variables': len(x_opt),
        'n_active': int(np.sum(x_opt)),
        'objective_value': float(obj_value),
        'sparsity': float(np.sum(x_opt)) / len(x_opt)
    }