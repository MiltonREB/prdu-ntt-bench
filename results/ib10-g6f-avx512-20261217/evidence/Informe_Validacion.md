# PRDU-NTT Unified · Validación de compiladores y producto AVX-512
17 de diciembre de 2026 · Rama experimental ci/ib10-g6f-default-20261217

## Validación prospectiva de default32

[Campaña con entradas nuevas](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50148834159) · [Implementación](https://github.com/MiltonREB/prdu-ntt-bench/blob/c397978b9c2c94e9819bdd0b56df0460bb6b48db/ib10/duo.py) · [Compiladores](https://github.com/MiltonREB/prdu-ntt-bench/blob/a199400c39dc254474b791ecda2a6edc4b125f99/ib10/tuned.sh)

Los dos candidatos aplican la misma regla de repliegue al producto integrado con el parche de concurrencia. Las cuatro rondas adicionales usan operandos distintos y el retorno a Balanced exige perder al menos tres, con mediana de cocientes de tasa ≤0,98. Las decisiones se guardan antes de medir las entradas reservadas. Se usa el catálogo ampliado común de 15 variantes, incluyendo ambos compiladores ajustados. Se calculan las tasas medianas de cinco repeticiones reservadas por variante y escenario. La pérdida se refiere a la mejor de esas tasas. G5 reducido exige una mediana de pérdidas ≤2 % y un máximo ≤5 % por instancia. Son dos tamaños, siete límites de memoria de 128 a 512 MiB y cuatro trabajadores. La nueva variante vectorial se evalúa por separado.

| Procesador y artefacto | Política | Mediana % | Máximo % | G5 reducido | Δ productos/s vs Balanced % | Escenario de pérdida máxima |
|---|---|---:|---:|---|---:|---|
| Intel(R) Xeon(R) 6975P-C 17159831921 | balanced | 3.579 | 4.015 | FAIL | 0.0 | 4096/160 |
| Intel(R) Xeon(R) 6975P-C 17159831921 | default32 | 1.142 | 3.944 | PASS | 2.38 | 4096/384 |
| Intel(R) Xeon(R) 6975P-C 17159831921 | tuned13 | 0.446 | 1.736 | PASS | 3.13 | 16384/192 |
| Intel(R) Xeon(R) 6975P-C 17159831921 | tuned15 | 0.0 | 0.939 | PASS | 3.63 | 4096/160 |
| INTEL(R) XEON(R) PLATINUM 8573C 17161163871 | balanced | 2.715 | 3.667 | FAIL | 0.0 | 4096/160 |
| INTEL(R) XEON(R) PLATINUM 8573C 17161163871 | default32 | 1.055 | 2.456 | PASS | 1.66 | 4096/192 |
| INTEL(R) XEON(R) PLATINUM 8573C 17161163871 | tuned13 | 1.235 | 2.241 | PASS | 1.54 | 4096/512 |
| INTEL(R) XEON(R) PLATINUM 8573C 17161163871 | tuned15 | 1.027 | 2.553 | PASS | 1.58 | 4096/224 |

Cada instancia completó 1.050 ensayos de calibración, 672 de recalibración y 1.050 de evaluación. Se contrastaron las 108 referencias con 432 hashes anteriores disponibles. Las instancias comparten operandos dentro de esta serie. Las comparaciones históricas de pérdida usan catálogos diferentes. Un PASS por instancia no acredita estabilidad entre instancias ni cierra la matriz general de G6.

## Prueba experimental de multiplicación por componentes

[Campaña de rendimiento](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50149351345) · [Fuente](https://github.com/MiltonREB/prdu-ntt-bench/blob/431b525644a8874894f1d56bc35881579f3cb34e/.github/workflows/ib10-vector16c.yml)

El prototipo procesa 16 coeficientes por vector en equipos compatibles, usa el cociente de Shoup para el segundo operando y elimina una reducción del primero. Si el primer operando x es una palabra sin signo de 32 bits y q es la parte entera de v·2³²/P, el error entre xv/P y xq/2³² es menor que uno. El residuo previo a la corrección es menor que 2P. Esta justificación requiere correspondencia formal de implementación. La ruta AVX2 se conserva.

Se usaron seis lotes históricos, seis órdenes rotados y dos tamaños, con 432 ensayos por máquina. La reducción positiva indica menos tiempo de cálculo. La ganancia de tasa es la mediana de cambios pareados contra el producto anterior con igual compilador. La última columna compara medianas globales con el mejor control HEXL del mismo tamaño. Un signo positivo indica más productos verificados por segundo. No se aplicaron límites de memoria en este diagnóstico.

| CPU | Tamaño | GCC | Reducción cálculo % | Δ productos/s % | Bloques ganados /36 | Δ frente a HEXL % |
|---|---:|---:|---:|---:|---:|---:|
| AMD EPYC 9V74 80-Core Processor | 4096 | 13 | 2.899 | 0.825 | 27 | 1.611 |
| AMD EPYC 9V74 80-Core Processor | 4096 | 15 | 3.09 | 0.555 | 29 | 2.26 |
| AMD EPYC 9V74 80-Core Processor | 16384 | 13 | 2.375 | 0.505 | 26 | 2.374 |
| AMD EPYC 9V74 80-Core Processor | 16384 | 15 | 2.679 | 0.549 | 27 | 2.999 |
| Intel(R) Xeon(R) 6975P-C | 4096 | 13 | 3.924 | 0.912 | 33 | 0.91 |
| Intel(R) Xeon(R) 6975P-C | 4096 | 15 | 3.975 | 1.015 | 29 | 1.273 |
| Intel(R) Xeon(R) 6975P-C | 16384 | 13 | 4.833 | 1.06 | 29 | 2.446 |
| Intel(R) Xeon(R) 6975P-C | 16384 | 15 | 4.211 | 1.063 | 29 | 3.319 |

Las comprobaciones locales sobre EPYC 9V74 incluyeron 1.048.832 multiplicaciones contra el residuo escalar, 44 productos completos frente a una referencia de enteros grandes y 72 entradas inválidas. Los ensayos de un hilo son exploratorios. Las pruebas locales de ASan y UBSan desactivan la detección de fugas. Los sanitizadores anteriores de G7 cubrían el producto previo. La variante experimental requiere sus propias comprobaciones de concurrencia y seguridad antes de integrarse.

## Decisión

El [Xeon 8573C](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50148834159/job/154645193334) pasó G5 reducido con los dos compiladores ajustados y con default32 sin ajuste. El 6975P-C también pasó con las tres configuraciones. La mejora respecto de Balanced se mantuvo en 28 de 28 escenarios para cada variante ajustada. No hubo repliegues en las dos políticas ajustadas. En el 8573C, GCC 15 ajustado consiguió la menor mediana de las tres configuraciones, con solo 0,028 puntos de ventaja sobre default32. GCC 13 ajustado obtuvo el mejor máximo. En 4.096 las pérdidas medianas de las rutas directas fueron 2,029 % y 1,797 % respectivamente para GCC 13 y 15. En 16.384 fueron 0,343 % y 0,314 %. La prueba de G5 se aplica a los 14 casos en conjunto. Una sola instancia del 8573C no demuestra estabilidad ante los fallos anteriores.

Se completaron 5.544 ensayos exactos sin OOM en esta validación, 42.252 acumulados al sumar los 36.708 históricos de G6f. En otra campaña se midió el prototipo vectorial con 864 ensayos exactos. Los 1.536 ensayos históricos de compiladores y los 864 del prototipo siguen fuera del acumulado G6f.

La variante AVX-512 redujo el tiempo mediano pareado de cálculo en las ocho combinaciones de dos tamaños, dos procesadores y dos compiladores. En el 6975P-C la reducción fue 3,924–4,833 % y la mejora de tasa verificada 0,912–1,063 %. En el 9V74 fue 2,375–3,090 % y 0,505–0,825 %. El 8573C no fue asignado a esa prueba. Su PASS corresponde a la ruta anterior. El siguiente paso es repetir la validación con la variante vectorial en el 8573C, conservando default32 como control, con entradas independientes y la matriz de memoria. Quedan los tamaños y trabajadores adicionales de G6, AVX2 completo, controles externos, cobertura de G7, R4B, NT08 y G9. La rama experimental no se promovió.

## Cómo reproducir los resultados

Extraer los archivos y ejecutar `bash check.sh` con Python 3 sin la opción -O. La auditoría lee datos, no ejecuta los binarios descargados. El informe de la prueba vectorial se genera en comparacion.csv y el de selección en resultados.csv. Las campañas públicas dependen de los archivos del repositorio y de artefactos con retención limitada. Los identificadores de imagen registrados corresponden a GCC 13.5 y 15.3. En simd se incluyen las fuentes de la prueba local, que requiere x86-64, g++ y OpenMP. Ejecutar en esa carpeta `bash build.sh`, `bash boundary.sh` y `python3 paired.py`. La prueba de frontera requiere AVX-512. Las cifras de tiempo pueden cambiar entre máquinas.

## Por qué aparecían 20 y 22 victorias

En los [primeros lotes](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50145139850) y la [réplica histórica](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50145731587), la mediana de cocientes por bloque de GCC 13 ajustado frente a su base gana 20/24. Al comparar las medianas por separado gana 22/24. Al dividir productos totales por tiempo acumulado, equivalente a la media armónica de tasas con igual trabajo, gana 21/24. Las cuatro cifras por fila en lotes.log corresponden a victorias por mediana de cocientes, por tasa acumulada, por bloque y por comparación de medianas.

La tasa acumulada reproduce las pérdidas frente al mejor HEXL por lote. En la segunda serie de 4.096, GCC 13 ajustado pierde 3,3494 % en promedio y 3,1970 % en mediana. Para GCC 15 ajustado los valores son 3,3276 % y 3,1896 %. Las diferencias son 0,0218 y 0,0074 puntos. El orden es sensible a la agregación. Por eso ambos compiladores se conservaron como candidatos.

