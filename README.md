# PRDU NTT — banco de pruebas neutral

Comparación reproducible de la **operación de correlación binaria balanceada** entre
implementaciones distintas, midiendo el mismo objeto y verificando que todas producen
exactamente los mismos coeficientes.

## Qué mide

Para una entrada binaria `x` de longitud par `L` con exactamente `L/2` unos, el resultado es
el vector de `2L-1` coeficientes de coincidencias por desplazamiento que define el contrato
PRL-06. Cada adaptador lo calcula por su camino idiomático:

| Adaptador | Camino |
|---|---|
| `prdu` | ABI pública del producto (`prdu_ntt.h`: `prdu_engine_create` y `prdu_engine_correlate`); se aportan la biblioteca y su directorio nativo |
| `fftw` | FFT real de FFTW, espectro de potencia, inversa y redondeo a entero |
| `acl` | convolución modular con la ACL de AtCoder v1.5.1 en `mod 998244353` |

El post-procesado de corrección es **idéntico** en los tres y vive en
`harness/include/correction.h`, tomado de la definición congelada: la comparación mide la
transformada, no el libro de cuentas.

Antes de publicar tiempos, cada adaptador se compara **byte a byte** contra el oráculo
congelado N05. Si uno no coincide, la ejecución falla y no se publican sus tiempos.

## Resultado definitivo en el CI — 12 de diciembre de 2026

GitHub Actions, `ubuntu-latest`: AMD EPYC 7763, **4 vCPU**, g++ 15.2.0, FFTW del sistema,
ACL v1.5.1. Medianas en microsegundos por llamada completa; 24 filas, **0 fallos** de
exactitud (acuerdo entre adaptadores, sin oráculo N05 en el CI público).

| Longitud | Hilos | ACL | FFTW | PRDU | PRDU/FFTW |
|---|---:|---:|---:|---:|---:|
| 4.096 | 1 | 331,39 | **43,48** | 68,80 | 1,58 |
| 4.096 | 4 | 331,76 | 97,12 | **68,88** | 0,71 |
| 100.000 | 1 | 13.985,76 | **2.072,44** | 2.235,73 | 1,08 |
| 100.000 | 4 | 13.923,56 | 1.657,72 | **1.174,90** | 0,71 |
| 500.000 | 1 | 60.928,22 | 16.679,76 | **9.936,87** | 0,60 |
| 500.000 | 4 | 61.244,29 | **10.798,75** | 16.115,00 | 1,49 |
| 4.194.304 | 1 | 594.761,67 | 277.530,49 | **135.298,03** | 0,49 |
| 4.194.304 | 4 | 597.988,07 | 153.348,03 | **88.456,17** | 0,58 |

**Lectura honesta:**

- **PRDU gana 5 de 8 configuraciones.** Su ventaja crece con la longitud: **2,05× más rápido que
  FFTW a 2²² con un hilo** y 1,73× con cuatro.
- **FFTW gana a 4.096 con un hilo** (1,58×) y por poco a 100.000 con un hilo (1,08×).
- **Anomalía que hay que mirar:** a 500.000 con cuatro hilos PRDU es **más lento que con un
  hilo** (16,1 ms frente a 9,9 ms). El camino paralelo no está ayudando en esa configuración;
  puede ser contención en una VM de 4 vCPU sobre un EPYC de 64 núcleos, o un reparto de trabajo
  mejorable. Queda registrado como observación, no como conclusión.
- **ACL es la más lenta en todo** porque su API de convolución recalcula dos transformadas por
  llamada y no expone planes reutilizables.

Números de una máquina virtual compartida. No son una clasificación mundial; sirven para mostrar
el método y para que cualquiera los repita.

## Enmienda de muestreo (12 de diciembre de 2026)

El banco aplica la misma enmienda que la campaña privada: **tres llamadas de calentamiento** sin
cronometrar y un **lote por muestra de 50, 20, 5 y 5** llamadas para 4.096, 100.000, 500.000 y
4.194.304. Se publica la **mediana** del lote, no el promedio.

Motivo: medido el mismo código con tres métodos distintos el mismo día, el resultado va de 0,90 a
1,09 según cómo se tome la muestra. La enmienda fija las condiciones para que dos ejecuciones sean
comparables.

## Comparador HEXL: repuesto y verificado

El adaptador de Intel HEXL se retiró el 13 de diciembre por cuatro defectos: no hacía el producto
espectral, escribía `uint64_t`, ignoraba los hilos y usaba un módulo incompatible con las
longitudes mayores. Se repuso con la secuencia contrastada en la campaña ME03.3J: dos transformadas
directas, producto espectral con `EltwiseMultMod`, inversa sin permutación manual, extracción desde
`L-1` y la corrección contractual compartida.

**Verificación:** el caso mínimo `a = [1,1,0,0]` produce `[1,2,1,0,0,0,0]`, y la corrección
compartida acepta las longitudes de 4.096, 100.000 y 500.000.

**Límite declarado:** HEXL trabaja en `X^N+1`, así que exige `2N` dividiendo a `p-1`. Con
`p = 998244353 = 119·2^23+1` el alcance llega a `N = 2^22`, o sea entradas de hasta 2.097.152. La
longitud de 4.194.304 necesita 8.388.608 puntos y **el adaptador la rechaza en voz alta**. Compararla
exigiría la misma descomposición por solapamiento que usa el producto, en los dos lados.

## Uso## Uso

```bash
bash harness/build.sh
python3 harness/run.py --oracle /ruta/libn05.so \
  --prdu /ruta/libn093.so --fftw --acl \
  --lengths 4096,100000,500000,4194304 --threads 1,4 --out results/local
```

Sin `--oracle`, la referencia pasa a ser el acuerdo entre adaptadores: todos deben producir el
mismo vector, y el informe lo declara (`exactness_basis`).

## Qué NO garantiza

- No es una clasificación mundial de NTT ni de correlación.
- Compara **lo que cada biblioteca ofrece en su API pública**, no variantes optimizadas a medida.
- Los tiempos en una máquina virtual no se extrapolan a hardware dedicado.
- Los resultados no son una afirmación comercial.

Ver `PROTOCOL.md` para las reglas completas y `NOTICE.md` para las licencias.

## Corrección: no era un defecto del motor

Una versión anterior de este documento afirmaba que la API interna `n093_*` fallaba con dos
hilos a longitud 100.000. **La afirmación era incorrecta y queda retirada.**

Lo que ocurría: el adaptador cargaba la biblioteca con `dlopen` desde un programa que **no
enlazaba OpenMP**. En ese caso, la primera región paralela de la biblioteca puede fallar al
inicializarse `libgomp` de forma diferida. Se reprodujo con una librería mínima de veinte
líneas que solo contiene un `#pragma omp parallel for`:

| Construcción | n093 | Librería mínima |
|---|---:|---:|
| Sonda sin enlazar OpenMP | 27/30 fallos | 13/30 fallos |
| Sonda enlazada con `-fopenmp` | **0/30** | **0/30** |

El fallo estaba en cómo se construía la sonda, no en el motor. El adaptador ahora enlaza con
`-fopenmp`, que es lo que necesita cualquier consumidor nativo que cargue la biblioteca por
`dlopen`. Si integras el SDK desde C++ sin enlazar OpenMP, enlázalo o precarga `libgomp`.
