#!/usr/bin/env python3
"""Verificador exacto propio (GMP/Kronecker) de Tir2026-1b-v3.

No reutiliza codigo del autor del witness ni sus verificadores. Comprueba:
  * hashes del archivo comprimido y del vector descomprimido;
  * rango y masa exacta de las N=3.506.176 alturas enteras D=2^53;
  * TODOS los coeficientes de correlacion con una unica multiplicacion GMP
    en base 2^128 sin acarreo (P(z)*Q(z), Q con el complemento invertido);
  * pico unico, identidad de la fraccion exacta y
  * sumas directas O(N) de los coeficientes pico y vecinos.
"""
import hashlib
import lzma
import sys
import time

import gmpy2
import numpy as np

N = 3_506_176
D = 1 << 53
DIGIT_BYTES = 16  # base 2^128 > N*D^2, luego no hay acarreo entre coeficientes
XZ_SHA = "6285cff74e8bb15344ec5cc4beec30a92531a04767378655ad6ebc74faa4cd3f"
RAW_SHA = "306aa95ead06f80bbb4308bc78fec299a244592c38c280f335d9c5c2490ac0c1"
EXPECTED_M = 54167998630051392238556376804193069192
EXPECTED_FRAC = (6770999828756424029819547100524133649,
                 17778424443623249800088419431249608704)


def fail(msg):
    raise SystemExit("FAIL: " + msg)


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "witness.xz"
    t0 = time.time()
    comp = open(path, "rb").read()
    hx = hashlib.sha256(comp).hexdigest()
    print("xz sha256 :", hx, flush=True)
    if hx != XZ_SHA:
        fail("SHA-256 del .xz no coincide")
    raw = lzma.decompress(comp)
    del comp
    hr = hashlib.sha256(raw).hexdigest()
    print("raw sha256:", hr, "bytes", len(raw), flush=True)
    if hr != RAW_SHA or len(raw) != N * 8:
        fail("SHA-256 o tamano del vector descomprimido no coinciden")
    # El runner de GitHub es little-endian x86_64. '<i8' y 'int64' locales coinciden.
    H = np.frombuffer(raw, dtype="<i8").astype(np.int64, copy=False)
    if H.shape != (N,):
        fail("forma incorrecta")
    if int(H.min()) < 0 or int(H.max()) > D:
        fail("altura fuera de rango")
    total = sum(map(int, H.tolist()))
    print("min/max/zeros/ones:", int(H.min()), int(H.max()),
          int(np.count_nonzero(H == 0)), int(np.count_nonzero(H == D)), flush=True)
    if 2 * total != N * D:
        fail("masa no exacta")
    print("masa exacta OK: sum(H) =", total, flush=True)

    # Empaquetado: P = sum_i H_i B^i; Q = sum_i (D-H_{N-1-i}) B^i, B=2^128.
    # El coeficiente r de P*Q es sum_i H_i*(D-H_{i-k}) con k=r-(N-1).
    P_arr = np.zeros((N, 2), dtype="<u8")
    Q_arr = np.zeros((N, 2), dtype="<u8")
    P_arr[:, 0] = H.view(np.uint64)
    Q_arr[:, 0] = (D - H[::-1]).view(np.uint64)
    P_int = int.from_bytes(P_arr.tobytes(), "little")
    Q_int = int.from_bytes(Q_arr.tobytes(), "little")
    del P_arr, Q_arr, raw
    P = gmpy2.mpz(P_int)
    Q = gmpy2.mpz(Q_int)
    del P_int, Q_int
    print("empaquetado listo, segundos", round(time.time() - t0, 1), flush=True)
    t1 = time.time()
    Z = gmpy2.mul(P, Q)
    print("producto GMP listo, segundos", round(time.time() - t1, 1), flush=True)
    del P, Q
    nbytes = (2 * N - 1) * DIGIT_BYTES
    zb = int(Z).to_bytes(nbytes, "little")
    del Z
    C = np.frombuffer(zb, dtype="<u8").reshape(-1, 2)
    if C.shape[0] != 2 * N - 1:
        fail("numero de coeficientes incorrecto")
    hi = C[:, 1]
    maxhi = int(hi.max())
    idx_hi = np.flatnonzero(hi == maxhi)
    lo = C[idx_hi, 0]
    best_lo = int(lo.max())
    peaks = idx_hi[lo == best_lo]
    if len(peaks) != 1:
        fail("se esperaba un unico pico")
    pos = int(peaks[0])
    M = (maxhi << 64) | best_lo
    k = pos - (N - 1)
    print("M         :", M, flush=True)
    print("posicion  :", pos, " k_producto =", k, flush=True)
    print("coincide M esperado:", M == EXPECTED_M, flush=True)
    if M != EXPECTED_M:
        fail("el maximo no coincide con el esperado")
    # Si P*Q da S(k)=sum H_i(D-H_{i-k}), el k_T publicado con su convencion
    # opuesta debe ser -k. Se informa el k propio sin ambiguedad.
    print("pico en convencion producto:", k, flush=True)

    # Suma directa O(N) del pico y de sus vecinos (±1), en enteros Python.
    Hl = H.tolist()
    def direct_lag(kk):
        start = max(0, kk)
        end = min(N, N + kk)
        s = 0
        for i in range(start, end):
            s += Hl[i] * (D - Hl[i - kk])
        return s
    for kk in (k - 1, k, k + 1):
        val = direct_lag(kk)
        print("directo k=", kk, "S=", val, "match_peak=", val == M, flush=True)
    if direct_lag(k) != M:
        fail("la suma directa del pico no coincide")
    if direct_lag(k - 1) >= M or direct_lag(k + 1) >= M:
        fail("un vecino no es menor que el pico")

    from fractions import Fraction
    F = Fraction(2 * M, N * D * D)
    print("fraccion propia:", F.numerator, "/", F.denominator, flush=True)
    print("decimal       :", format(float(F), ".18f"), flush=True)
    if (F.numerator, F.denominator) != EXPECTED_FRAC:
        fail("la fraccion reducida no coincide")
    print("ALL INDEPENDENT GMP/KRONECKER REPLAY CHECKS PASSED; seconds",
          round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
