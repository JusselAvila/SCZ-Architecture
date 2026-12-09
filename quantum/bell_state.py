"""
Estado de Bell |Φ+> = (|00> + |11>) / √2 con Qiskit
Chapala Butchery · SIS-131 Arquitectura de Computadoras · UCB San Pablo (Santa Cruz)

Instalación:  pip install qiskit qiskit-aer
Ejecución:    python bell_state.py
Resultado esperado: P(00) ≈ 50 %, P(11) ≈ 50 %, P(01) = P(10) = 0 %
"""
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator

SHOTS = 1024

# 2 qubits (q0, q1) y 2 bits clásicos (c0, c1); ambos qubits empiezan en |0>
qc = QuantumCircuit(2, 2)
qc.h(0)                      # Hadamard: superposición en q0 -> (|0> + |1>)/√2
qc.cx(0, 1)                  # CNOT: entrelaza q0 (control) con q1 (objetivo)
qc.barrier()                 # separa la preparación de la medición
qc.measure([0, 1], [0, 1])   # medición destructiva: q0 -> c0, q1 -> c1

sim = AerSimulator()
res = sim.run(qc, shots=SHOTS).result()
counts = res.get_counts()

print(qc.draw("text"))
print("Conteos:", counts)
for estado in ("00", "01", "10", "11"):
    n = counts.get(estado, 0)
    print(f"  {estado}: {n:5d}  ({n / SHOTS:6.1%})  " + "#" * round(40 * n / SHOTS))

# Histograma opcional (requiere matplotlib):
# from qiskit.visualization import plot_histogram
# plot_histogram(counts).savefig("histograma_bell.png")
