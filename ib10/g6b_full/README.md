# PRDU-NTT G6b — Banco nativo exploratorio

**No es G6 PASS ni promoción.** Conserva la versión congelada y las ramas existentes. Calibración y holdout usan los dos conjuntos de operandos de G6a (sal distinta por conjunto). El selector diagnóstico elige por mediana medida, solo API32 PRDU, antes de la evaluación. El oráculo de rendimiento incluye API64 y HEXL. Tres réplicas por fase y configuración. Los OOM exploratorios se registran por eventos del cgroup, los fallos sin explicación bloquean la corrida. El proceso de control permanece fuera del cgroup. No cambia la configuración de controladores de memoria del host.

## Requisitos
Linux/WSL2, AVX2, cgroup v2 memory delegado/escribible con sudo, Python 3, g++, Git y dependencias del build público M09b (CMake, NumPy, patch, unzip, compiladores y fuentes requeridas). El repo local debe contener el commit `fbbadc3d57fb318eaa7a6f39647ab58ffda184b2`. Si faltan dependencias o el commit, no se simula la campaña. Si usa un build anterior, debe provenir del mismo commit y los paths registrados en `libraries.sha256` deben seguir siendo accesibles.

## Ejecutar
Desde la carpeta extraída:

```bash
sha256sum -c SHA256SUMS
python3 g6_native.py --selftest
python3 g6_native.py --plan-only --mode full --out ./plan_g6b
# Cambiar esta ruta a la del clon local de benchmarks:
BENCH=/ruta/prdu-ntt-bench
git -C "$BENCH" fetch origin ci/ib10-m09b-variant-selector
bash run_g6b.sh "$BENCH" "$PWD/g6b_smoke_$(date -u +%Y%m%dT%H%M%SZ)" smoke
```

La prueba smoke usa 3 tamaños, cap 384 MiB, 1 worker, API32, API64 y HEXL compartido e independiente: 36 ensayos de calibración y 36 de holdout. El build (si no se reutiliza) también realiza las calificaciones originales y el control exhaustivo K14 antes de la prueba corta. El cuarto argumento opcional permite reutilizar un build M09b ya disponible, con sus hashes. Si el smoke pasa, ejecutar con `full` y otra carpeta nueva; no sustituye el selector definitivo M09b. El modo completo usa 7 caps, 3 tamaños y workers 1/2/4 según afinidad disponible, con variantes de ISA reales. En AVX512/4 CPU: 756 celdas por fase, 2268 ensayos por fase; en AVX2/4 CPU: 567 celdas, 1701 ensayos por fase. En 2 CPU: 504 o 378 celdas. En este paquete se mantienen los tamaños históricos, se añaden operandos nuevos; faltan tamaños inéditos adicionales, controles SEAL/OpenFHE/IBM, integración con selector elegido, pruebas G7–G9 y validación en hosts independientes. No cambiar G5 para aprobar resultados.

## Evidencias
`evidence/plan.json`, `provenance.json`, `calibration.jsonl`, `predictions.json`, `preholdout.sha256`, `holdout.jsonl`, `summary.json`, logs del build. El resumen reporta regret frente a mejor brazo viable en cada escenario, latencia separada, coste de calibración y estado de selección. No equivale a G5/G6 certificados. No se hace push ni se cambia `main`, `port/negacyclic`, la rama privada ni `v1.1.0`. El worktree de build es temporal y separado. 

## Verificación de entrega
Se ejecutaron py_compile, bash -n, tests de lógica de la matriz y plan-only. No se ejecutó el motor bajo memoria restringida en el entorno de preparación (cgroup2 de solo lectura); no se garantiza que compile en otro host antes del smoke. El archivo `summary.json` en la raíz es evidencia G6a del generador, no resultado nativo G6b.
