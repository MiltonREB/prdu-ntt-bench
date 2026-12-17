# NEG-IFMA52 — ruta tras IFMA-01 (IFMA-02 → IFMA-09)

**Fecha:** 2026-12-17
**Estado:** IFMA-01 ejecutado; **G1: GO p50, NO-GO p30**. IFMA-02 es el
siguiente sprint; no hay implementación IFMA-02 todavía.
**Base:** rama `experimental/neg-ifma52-20261217` (`1655fe4` + plan);
`v1.1.0`/`main`/motores históricos intactos.

## 1. Lo que ya está demostrado (IFMA-01)

- `p50 = 1125899831345153 = 2^23·23·5835553 + 1`, primo, `<2^50`; raíz
  primitiva `g=3`; `psi` de orden `2^23` = `763179315517758` (verificado con
  `verify_roots.py`); soporta negacíclico hasta `N=2^22` y cíclico `2^23`.
- IFMA52 p50 vs escalar Shoup: **4,07×** (Xeon 6975P-C), **3,63×** (EPYC 9V45),
  **3,27×** (i3 local); 0 discrepancias en 200k+boundary por ruta.
- IFMA52 p30 es **1,22–2,17× más lento** que vector16 16×32 en los tres hosts:
  **no se adopta para p30**; se conserva vector16c/API32.
- Pendiente G1/G4: Xeon 8573C, HEXL-IFMA a igual p50, caps/verificación
  end-to-end. No presentar el 3–4× como throughput verificado: es cálculo de
  microkernel.

## 2. Objetivo de IFMA-02 (sprint siguiente)

Implementar y validar las **primitivas p50** que IFMA-03 usará, sin tocar
motores congelados ni cambiar `default32`:

1. `mulmod_p50(a,b)` IFMA 8×52 con Shoup de 52 bits (ya validado en IFMA-01)
   y su recíproco precomputado; `a,b<p50`.
2. `addmod_p50`, `submod_p50`, reducción perezosa y reducción `r<2p`/`r<4p`;
   representación en `uint64_t` (<2^50) y los límites `4q<2^52`, `q<2^50`.
3. `butterfly_ifma` (u±v, multiplicación por twiddle) en 8 carriles; pares
   boundary `(0,1,p-1,p-2,p/2,2p-1,...)`.
4. Twiddles/raíces: `psi` (orden 2^23), `root_N` para N=2^10..2^22; tabla y
   verificación de orden; layout de 8 transformadas independientes por lote.
5. Contratos formales 50-bit (R4A-style): Shoup 52-bit, `0≤xw-qp<2p`,
   `4q<2^52`, low/high y carry; añadir a la prueba Lean; sin `sorry`.

**Archivos previstos:** `ib10/ifma52/ifma02.cpp` (o `ifma02.hpp`),
`ifma02_selftest`, `test_vectors`/`verify_roots.py`, `run_ifma02.sh`; evidencia
en `results/ib10-ifma52-20261217/ifma02/`.

**Aceptación G2 (antes de IFMA-03):**
- 0 discrepancias en ≥1.000.000 de pares/butterflies aleatorios + boundary, por
  ruta y por carril, contra `__uint128_t`/Python big-int.
- 0 falsos positivos/negativos en reducción; `r<2p`/`4p` verificados.
- Pruebas de raíces/twiddles de orden 2^k; N=2^10..2^22.
- Contratos Lean 50-bit compilados y auditados (axiomas estándar, sin `sorry`).
- Rendimiento de butterfly: IFMA p50 vs escalar p50; y p30 sigue sin regresión
  (no se toca).

## 3. Después de G2

- **IFMA-03 (3–5 días):** NTT/INTT/twist p50 (DIF/DIT o Cooley-Tukey, 8
  transformadas por lote), exactitud vs referencia escalar y big-int en N
  pequeño, boundary, N=2^10..2^22; medir cálculo/throughput/RSS.
- **IFMA-04/05:** twist integrado, K5-shared/workspace, caps; medir el coste de
  64 bits por coeficiente y no asumir el 54,88% de K5.
- **IFMA-06:** caché/paralelismo 1/2/4; p95; G6g separado.
- **IFMA-07 (G4):** p50 mismo primo/entradas: HEXL IFMA habilitado, SEAL,
  OpenFHE, IBM; cálculo, throughput verificado, RSS, p95, productos/s/GiB.
- **IFMA-08/09 (G5):** selector por módulo/CPU/ISA (p50 IFMA, p30
  vector16/API32), repliegue, semillas/hosts independientes, congelación;
  R4B/NT08.

## 4. Trabajo paralelo y bloqueos

- **Xeon 8573C:** IFMA-01 falta en 8573C; repetir microbenchmark y, más
  importante, resolver la estabilidad vector16c/tuned (e/f: ningún compilador
  pasa ambas; default32 falla ambas).
- **HEXL-IFMA:** construir/medir a igual p50 para G4; los 5,3–7,2× de HEXL son
  motivación, no baseline PRDU.
- **G6/G7/R4B/NT08/G9:** siguen pendientes; no se cierran con IFMA-01/02.

## 5. Criterios de parada

- Si IFMA-02/03 no supera al escalar/HEXL en producto completo o no mantiene
  exactitud/memoria: **no integrar**; documentar no-go y conservar
  vector16c/API32.
- Si p50 IFMA no gana a igual concurrencia/caps, no prometer ventaja universal.
- No usar 1,64× de Amdahl como resultado: el cálculo es solo una fracción del
  throughput verificado; el 39% era de cálculo con 65% acelerable.
- No tocar `main`, `v1.1.0` ni motores históricos.

## 6. Primeras acciones concretas (siguiente sprint)

1. Escribir `ifma02` con primitivas y tests; ejecutar local (i3) y GitHub
   Xeon/EPYC (mismo harness que `ifma01`).
2. Añadir `verify_roots.py` (ya verificado) y tablas de twiddles p50.
3. Crear contratos Lean 50-bit y auditarlos.
4. Publicar `G2` con evidencia reproducible; solo entonces IFMA-03.
