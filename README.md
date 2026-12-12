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

## Primer resultado — 12 de diciembre de 2026

Máquina: Intel Core i3-1005G1 @ 1,20 GHz, 2 CPU lógicas, WSL2, g++ 15.2.0, FFTW del sistema,
ACL v1.5.1. Medianas en microsegundos por llamada completa, 32 filas, 0 fallos de exactitud.

| Longitud | Hilos | ACL | FFTW | PRDU base | PRDU J |
|---|---:|---:|---:|---:|---:|
| 4.096 | 1 | 319,8 | **50,0** | 86,4 | 71,8 |
| 4.096 | 4 | 336,3 | 300,2 | 78,9 | **69,1** |
| 100.000 | 1 | 12.993,9 | 3.100,3 | 3.282,3 | **2.632,4** |
| 100.000 | 4 | 13.275,0 | 5.977,7 | 3.403,4 | **3.004,5** |
| 500.000 | 1 | 60.049,9 | 42.297,9 | 15.464,9 | **14.400,4** |
| 500.000 | 4 | 111.958,6 | 32.297,4 | 17.735,3 | **14.545,1** |
| 4.194.304 | 1 | 744.297,7 | 505.819,8 | 187.778,0 | **176.790,8** |
| 4.194.304 | 4 | 602.523,7 | 336.779,3 | 214.752,6 | **214.247,9** |

**Lectura honesta:**

- **FFTW gana a 4.096 con un hilo** (50 µs frente a 72 µs). No hay superioridad universal.
- A partir de 100.000 el motor PRDU gana en todas las configuraciones: 1,2× a 2,9× frente a
  FFTW y 4,2× a 7,7× frente a ACL.
- Con más hilos, FFTW empeora en tamaños pequeños por el coste de su paralelismo; PRDU mejora.
- ACL es la más lenta porque su API de convolución no expone planes reutilizables: recalcula
  dos transformadas por llamada.

Estos números son de un portátil compartido con dos núcleos. No son una clasificación mundial
y no deben citarse como tal; sirven para mostrar el método y para que cualquiera los repita.

## Uso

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
