# Aviso y licencias

## Código de este banco de pruebas

Los adaptadores, el driver y el protocolo son obra de Milton Roberto Escobar Brunaud.
Se publican para que cualquiera pueda **leerlos, ejecutarlos y verificar los resultados**.

No se concede por este aviso una licencia de uso comercial ni de incorporación a otro
producto. Si necesitas un término distinto, hay que acordarlo por escrito.

## Componentes de terceros

- **ACL — AtCoder Library v1.5.1**, `harness/vendor/acl/`. Licencia **CC0 1.0 Universal**;
  el texto íntegro está en `harness/vendor/acl/LICENSE`. Se incluye sin modificar.
- **FFTW 3**, enlazado dinámicamente contra la biblioteca del sistema. Licencia **GPL-2.0-or-later**
  (la versión de doble licencia de FFTW); este repositorio **no** distribuye FFTW, solo lo enlaza
  en tiempo de compilación en tu propia máquina. Si redistribuyes un binario que enlace FFTW,
  las obligaciones de la GPL son tuyas.
- **NumPy**, dependencia del driver, licencia BSD.

## Qué no contiene este repositorio

No contiene el motor PRDU NTT ni sus núcleos. El adaptador `prdu` carga una biblioteca que el
usuario aporta en su propia máquina, por ruta. Sin esa biblioteca, el banco de pruebas compara
FFTW y ACL y verifica que ambos coinciden.
