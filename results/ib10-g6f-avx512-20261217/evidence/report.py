from statistics import median
from pathlib import Path
import csv
def read(f):
 return list(csv.DictReader(open(f)))
a=read('resultados.csv')
b=read('comparacion.csv')
print('''# PRDU-NTT Unified · Validación de compiladores y producto AVX-512
17 de diciembre de 2026 · Rama experimental ci/ib10-g6f-default-20261217

## Validación prospectiva de default32

[Campaña con entradas nuevas](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50148834159) · [Implementación](https://github.com/MiltonREB/prdu-ntt-bench/blob/c397978b9c2c94e9819bdd0b56df0460bb6b48db/ib10/duo.py) · [Compiladores](https://github.com/MiltonREB/prdu-ntt-bench/blob/a199400c39dc254474b791ecda2a6edc4b125f99/ib10/tuned.sh)

Los dos candidatos aplican la misma regla de repliegue al producto integrado con el parche de concurrencia. Las cuatro rondas adicionales usan operandos distintos y el retorno a Balanced exige perder al menos tres, con mediana de cocientes de tasa ≤0,98. Las decisiones se guardan antes de medir las entradas reservadas. Se usa el catálogo ampliado común de 15 variantes, incluyendo ambos compiladores ajustados. Se calculan las tasas medianas de cinco repeticiones reservadas por variante y escenario. La pérdida se refiere a la mejor de esas tasas. G5 reducido exige una mediana de pérdidas ≤2 % y un máximo ≤5 % por instancia. Son dos tamaños, siete límites de memoria de 128 a 512 MiB y cuatro trabajadores. La nueva variante vectorial se evalúa por separado.

| Procesador y artefacto | Política | Mediana % | Máximo % | G5 reducido | Δ productos/s vs Balanced % | Escenario de pérdida máxima |
|---|---|---:|---:|---|---:|---|''')
for f in sorted(set(x['file'] for x in a)):
 for p in ['balanced','default32','tuned13','tuned15']:
  r=[x for x in a if x['policy']==p and x['file']==f]
  assert len(r)==14
  g=[float(x['gap_pct']) for x in r];w=r[g.index(max(g))]
  print('|',w['host'],f[2:-4],'|',p,'|',round(median(g),3),'|',round(max(g),3),'|','PASS' if median(g)<=2 and max(g)<=5 else 'FAIL','|',round(median(float(x['gain_pct']) for x in r),2),'|',w['n']+'/'+w['cap'],'|')
print('''
Cada instancia completó 1.050 ensayos de calibración, 672 de recalibración y 1.050 de evaluación. Se contrastaron las 108 referencias con 432 hashes anteriores disponibles. Las instancias comparten operandos dentro de esta serie. Las comparaciones históricas de pérdida usan catálogos diferentes. Un PASS por instancia no acredita estabilidad entre instancias ni cierra la matriz general de G6.

## Prueba experimental de multiplicación por componentes

[Campaña de rendimiento](https://github.com/MiltonREB/prdu-ntt-bench/actions/runs/50149351345) · [Fuente](https://github.com/MiltonREB/prdu-ntt-bench/blob/431b525644a8874894f1d56bc35881579f3cb34e/.github/workflows/ib10-vector16c.yml)

El prototipo procesa 16 coeficientes por vector en equipos compatibles, usa el cociente de Shoup para el segundo operando y elimina una reducción del primero. Si el primer operando x es una palabra sin signo de 32 bits y q es la parte entera de v·2³²/P, el error entre xv/P y xq/2³² es menor que uno. El residuo previo a la corrección es menor que 2P. Esta justificación requiere correspondencia formal de implementación. La ruta AVX2 se conserva.

Se usaron seis lotes históricos, seis órdenes rotados y dos tamaños, con 432 ensayos por máquina. La reducción positiva indica menos tiempo de cálculo. La ganancia de tasa es la mediana de cambios pareados contra el producto anterior con igual compilador. La última columna compara medianas globales con el mejor control HEXL del mismo tamaño. Un signo positivo indica más productos verificados por segundo. No se aplicaron límites de memoria en este diagnóstico.

| CPU | Tamaño | GCC | Reducción cálculo % | Δ productos/s % | Bloques ganados /36 | Δ frente a HEXL % |
|---|---:|---:|---:|---:|---:|---:|''')
for x in b:
 if 'candidate' in x['arm']:
  print('|',' | '.join([x['cpu'],x['n'],x['arm'][:2],x['calc_reduction_pct'],x['paired_pct'],x['wins36'],x['vs_HEXL_pct']]),'|')
print('''
Las comprobaciones locales sobre EPYC 9V74 incluyeron 1.048.832 multiplicaciones contra el residuo escalar, 44 productos completos frente a una referencia de enteros grandes y 72 entradas inválidas. Los ensayos de un hilo son exploratorios. Las pruebas locales de ASan y UBSan desactivan la detección de fugas. Los sanitizadores anteriores de G7 cubrían el producto previo. La variante experimental requiere sus propias comprobaciones de concurrencia y seguridad antes de integrarse.
''')
print(Path('resumen.md').read_text())
print(Path('mem.md').read_text())
