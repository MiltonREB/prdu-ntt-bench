# G6a — Preparación independiente de casos nuevos
Referencia matemática de control, no campaña de rendimiento, no G6 PASS.

El driver histórico M07/M09b usa casos fijos. Se generan dos juegos deterministas distintos: calibración (sal 0x160601) y holdout (0x160602), 3 pares densos por tamaño 4096, 131072, 1048576. La sal cambia los operandos, no solo el orden de las ejecuciones. Se conservan las pruebas históricas por separado: los nuevos casos densos no sustituyen los casos de borde originales.

Se usa una implementación Python/NumPy independiente, con aritmética entera (productos < 2^63), salida forward en orden bit-reversal, entrada inverse en el mismo orden, producto negacíclico natural, SHA-256 sobre uint64 little-endian. Se verificaron 12 hashes históricos y convolución directa n=16. Ambos archivos contienen 27 hashes; no hay hashes compartidos entre ambos juegos. No es una prueba formal ni verificación del motor nativo.

`python generate.py` reproduce las referencias (requiere NumPy). `sha256sum -c SHA256SUMS` verifica la entrega original antes de regenerar.

`python prepare_driver.py /ruta/prdu-ntt-bench /ruta/nueva/g6-drivers` prepara y compila dos copias del driver en carpetas nuevas, usando commit fbbadc3d57fb318eaa7a6f39647ab58ffda184b2 y verificando los tres blobs Git. No altera el repositorio. El script ha pasado py_compile; compilación contra repo y ejecución nativa pendientes. Usar driver y oracle del mismo conjunto. El lanzador G6 deberá seleccionar ambos en fases distintas y congelar predicciones antes del holdout; todavía no implementado. No usar un solo conjunto para ambas fases.

Mantener intactos main, port/negacyclic, v1.1.0. Para G6 todavía se requiere banco nativo completo con caps duros, swap off, tamaños/semillas de holdout adicionales, controles API64/HEXL, selección elegida y auditoría de evidencias. No promoción.
