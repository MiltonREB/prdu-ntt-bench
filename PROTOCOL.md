# Protocolo del banco de pruebas

**Versión:** 1.0 · 2026-12-12

## 1. Operación

Sea `x` un vector binario de longitud par `L`, `2 ≤ L ≤ 2^22`, con exactamente `L/2` unos.
El resultado es el vector `c` de `2L-1` enteros sin signo definido por el contrato PRL-06 y
materializado por el oráculo congelado N05:

```
c[L-1] = 0
left = right = m, con m = L/2
para d = 1 .. L-1:
    right -= x[d-1]
    left  -= x[L-d]
    r = autocorrelación circular de x en el desplazamiento d
    c[L-1+d] = right - r
    c[L-1-d] = left  - r
```

El cálculo de `r` es lo que cada biblioteca aporta. La corrección anterior es idéntica en todos
los adaptadores y se toma literalmente de la definición congelada.

## 2. Entradas

Generadas por un generador declarado y una semilla fija. Cada entrada se publica con su
SHA-256 y su semilla, de modo que cualquiera puede regenerarla:

- corpus exhaustivo para longitudes pequeñas (todas las entradas balanceadas),
- corpus aleatorio en las longitudes de interés con semilla `480000 + índice`.

## 3. Exactitud

Antes de medir, **cada** adaptador debe producir exactamente el mismo vector que el oráculo N05
para cada entrada. Si un adaptador no coincide:

- se registra el fallo con la entrada y la posición del primer coeficiente distinto,
- **no se publican tiempos de ese adaptador**,
- la ejecución termina con código distinto de cero.

Una comparación de velocidad entre implementaciones que no calculan lo mismo no es una
comparación.

## 4. Medición

- Calentamiento: al menos 3 llamadas completas antes de cronometrar.
- Repeticiones por configuración: las que declare el protocolo de la ejecución; mínimo 7.
- Orden alternado entre adaptadores para repartir la deriva térmica.
- Se reporta **mediana** y **mínimo**; el mínimo acota el mejor caso, la mediana el típico.
- La medición incluye la creación del plan cuando el adaptador la necesita en cada llamada, y se
  declara en el informe cuándo el plan se reutiliza.
- Unidades: nanosegundos por llamada completa.

## 5. Entorno

Se registra y se publica: modelo de CPU, número de núcleos, sistema, compilador y versión,
versión de cada biblioteca, y banderas de compilación. Sin eso, el número no es interpretable.

## 6. Publicación

Cada ejecución produce:

- `results.json` con todas las filas, hashes y entorno,
- `results.md` con la tabla legible,
- los hashes SHA-256 de las entradas y de los binarios adaptadores,
- el commit del repositorio.

## 7. Límites declarados

- Un solo host por ejecución; las máquinas virtuales no acreditan independencia física.
- No se comparan variantes optimizadas a medida de terceros, solo su API pública.
- No se declara superioridad universal: se publica lo que se midió y cómo.
