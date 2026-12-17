# NEG-IFMA52 — plan de trabajo por gates

**Fecha:** 2026-12-17
**Estado:** ruta preparada; **sin implementación IFMA todavía**.
**Base congelada:** `v1.1.0` = `a9f79aa3`; motores históricos y `main` intactos.
**Rama experimental propuesta:** `experimental/neg-ifma52-20261217`, aislada de
`main`, de `ci/ib10-g6f-default-20261217` y de `v1.1.0`.

## 1. Punto de partida

- El kernel negacíclico actual usa `p = 998244353` (30 bits); `vector16c` es
  AVX-512 de 16 carriles de 32 bits. **No existe kernel IFMA52 de PRDU**; IFMA
  solo aparece en detección ISA y adaptadores externos (`ibm_ifma`, HEXL).
- R4A: 14 objetivos + contrato de carril `lane16` (19 en total) PASS; cubren
  aritmética 32-bit/16-carril, no IFMA52.
- G5 reducido: PASS en EPYC 9V45/9V74/7763, Xeon 6975P-C y Xeon 8573C, con la
  salvedad de **estabilidad 8573C** (vector16c e/f: cada compilador pasa una
  instancia y falla la otra; default32 falla ambas; una instancia bajo caps
  pasa).
- G7 vector16c: TSan/ASan/UBSan/LSan PASS para el ciclo de vida probado; G7
  sigue parcial. G6 completo, G6g, R4B/NT08 y G9 siguen pendientes.

## 2. Objetivo y no-objetivos

**Objetivo:** medir si una ruta IFMA52 (8 carriles de 52 bits) aporta una mejora
real y reproducible para módulos NTT de **48–50 bits**, y solo si la aporta,
integrarla como variante seleccionable. Para **30 bits**, conservar API32 y
vector16c salvo que IFMA52 demuestre una ventaja sin regresión.

**No-objetivos iniciales:** no sustituir API32/vector16c; no prometer el 1,64×
de Amdahl como throughput verificado; no asumir que se conserva la ventaja de
memoria API32; no tocar `v1.1.0`/`main`; no declarar G6/G7/G8/G9 cerrados.

## 3. Puertas de decisión (no se avanza sin pasar la anterior)

| Gate | Pregunta | Criterio de paso | Si falla |
|---|---|---|---|
| **G0** | ¿Base y evidencias congeladas? | commit/hashes/host/compiler; rama aislada; sin cambios de motores | corregir trazabilidad |
| **G1** | ¿IFMA52 acelera el microkernel? | IFMA-01: ganancia de cálculo ≥15% frente a la mejor ruta PRDU equivalente a p=50, misma CPU/compiler/frecuencia; sin pérdida de throughput verificado ni RSS desproporcionado; p=30 solo si no hay regresión | **no-go**: documentar y mantener vector16c/API32; no construir IFMA-02..09 |
| **G2** | ¿Es exacto y demostrable? | IFMA-02/03: 0 discrepancias contra oráculo big-int/referencia; boundary/invalid; cotas `4q<2^52` y carry/low-high formalizadas; sin `sorry`; R4A ampliado | corregir aritmética/prueba |
| **G3** | ¿Aguanta el motor y la memoria? | IFMA-04/05: NTT/INTT/twist/K5/workspace; 1/2/4 workers; caps; TSan/ASan/UBSan/LSan con fugas; sin OOM no explicados | rediseñar/limitar alcance |
| **G4** | ¿Compite a igual módulo? | IFMA-07: p50 mismo primo/entradas; HEXL con IFMA habilitado; SEAL/OpenFHE/IBM si soportan; reportar cálculo, throughput verificado, RSS, p95 | acotar afirmaciones; no claim universal |
| **G5** | ¿Selector y validación independiente? | IFMA-08/09: política congelada; 1/2/4; hosts/semillas independientes; G5 ≤2%/≤5% en el alcance declarado | mantener experimental |
| **G6** | ¿Generalización? | matriz completa: 1M/131k/262k, AVX2 full, SEAL/OpenFHE/IBM, hosts/semillas; G6g separado | G6 sigue pendiente |

## 4. Etapas

### IFMA-00 — congelar y preparar (0,5–1 día)
Congelar baseline, fijar `experimental/neg-ifma52-20261217`, copiar/verificar
hashes de R4A/lane, vector16c y G6f; documentar host/compilers; crear
workflows aislados `ib10-neg-ifma52-*.yml`; plantilla de evidencia y auditoría.

### IFMA-01 — microbenchmark de multiplicación/reducción (1–2 días)
- Dos regímenes: `p30 = 998244353` y un primo NTT de **50 bits** verificado
  (`p < 2^50`, `p ≡ 1 mod 2^22`, raíz primitiva comprobada de forma
  independiente; no inventar el primo: seleccionarlo y verificarlo con
  Miller-Rabin determinista + oráculo Python).
- Microkernel 8×52 con `_mm512_madd52lo_epu64` / `_mm512_madd52hi_epu64`,
  reconstrucción de carry y reducción diferida; comparar:
  vector16c (16×32, p30), IFMA52 (p30), IFMA52 (p50), API32/64 p30, HEXL
  IFMA p50, referencia escalar 64-bit.
- Mismo host, compilador y frecuencia; 6 lotes históricos × 6 órdenes; medir
  cálculo (µs), throughput verificado, RSS/pico, frecuencia, desglose
  cálculo/verificación.
- **Salida:** `ifma01/` con binarios/logs/CSV y veredicto G1.

### IFMA-02 — primitivas de multiplicación y butterfly para p50 (2–3 días)
Multiplicación modular, Shoup/Barrett o reducción diferida con productos
52-bit; bounds; tests unitarios; boundary; comparación con oráculo big-int.

### IFMA-03 — NTT/INTT/twist completos (3–5 días)
Pipeline negacíclico p50 (2^k, k=10..22), exactitud completa, boundary,
entradas inválidas, 1/2/4 workers; pruebas Lean nuevas para low/high/carry y
reducción; memoria y layout (64-bit por coeficiente).

### IFMA-04/05 — integración y memoria
Twist con etapas compatibles, K5-shared y workspace, caps 128–512 MiB y
mayores; medir pico/RSS y el coste de duplicar el almacenamiento; comparar con
K5-shared histórico y con HEXL.

### IFMA-06 — caché y paralelismo
Afinidad, bloques, cola de productos (batch) y escalado 1/2/4; p95; sin
confundir G6g (>4 workers), que sigue siendo una ampliación separada.

### IFMA-07 — comparación internacional
Mismo primo p50 y mismas entradas: HEXL con IFMA realmente habilitado, SEAL,
OpenFHE, IBM y mejores variantes PRDU. Reportar cálculo, throughput verificado,
RSS, p95 y el cociente productos/s/GiB; no mezclar con resultados p30.

### IFMA-08/09 — selector, validación y congelación
Selector por módulo/CPU/ISA/memoria con repliegue a vector16c/API32; política
congelada y precomprometida; validación independiente en 6975P-C, 8573C y
EPYC9V74 (IFMA verificado); cierre formal R4B/NT08; auditoría pública.

## 5. Trabajo en paralelo (no bloquea IFMA-01)

- **Estabilidad 8573C:** repetir vector16c/tuned en instancias independientes;
  resolver la sensibilidad de compilador (e pasa v15, f pasa v13; default32
  falla) antes de presentar 8573C como estable. Esto es un prerrequisito para
  G6, no para el microbenchmark IFMA-01.
- **G6 matriz completa:** 1M/131k/262k, AVX2 full, 1/2/4, SEAL/OpenFHE/IBM,
  hosts/semillas; mantener congelados los motores actuales.
- **G7** (cobertura amplia), **R4B/NT08**, **G9**.

## 6. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| IFMA52 no gana a p30 | G1 con p30 y p50; si no gana, no adoptar para p30; conservar vector16c/API32 |
| Primo/raíz p50 mal elegidos | búsqueda y verificación independiente; test de orden de raíz; oráculo Python |
| Caída de frecuencia AVX-512 / coste de 8 carriles | medir frecuencia y comparar mismo host; no extrapolar de 16×32 |
| Memoria duplicada por 64-bit | medir RSS/pico y caps; no asumir K5-shared 54,88% |
| Errores de carry/low-high 52-bit | bounds formales, big-int, boundary, invalid, `4q<2^52` |
| Sensibilidad a compilador | matriz GCC13/15 y hosts; precomprometer; no elegir por 0,028 pp |
| 8573C no asignado | usar 6975P-C/9V74 para IFMA-01 y reintentar 8573C en G4/G5; documentar |
| Fugas/concurrencia del nuevo kernel | G7 propio: TSan/ASan/UBSan/LSan con leak detection; vida de planes |
| Scope creep | gates en este documento; no tocar v1.1.0/main; no declarar G6 por un microbenchmark |

## 7. Primer sprint (lo que haré)

1. Crear la rama y el directorio de evidencia; hashes y baseline.
2. Implementar IFMA-01 (microkernel + harness) para p30 y p50; sin tocar los
   motores congelados.
3. Ejecutar localmente y, si el harness está estable, en GitHub Actions sobre
   Xeon 6975P-C y 8573C.
4. Auditar: exactitud, cálculo, throughput, RSS, frecuencia, varianza.
5. Publicar veredicto **G1** con evidencia reproducible. Solo con G1 PASS se
   abre IFMA-02; un no-go se documenta y se conserva vector16c/API32.

**Criterio de éxito del sprint:** un resultado Go/No-Go claro y reproducible
sobre si IFMA52 merece la ruta 50-bit, sin modificar los motores históricos ni
`v1.1.0`.
