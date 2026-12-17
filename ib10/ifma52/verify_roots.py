#!/usr/bin/env python3
"""Verify the p50 primitive root and the 2-power roots needed for NTT/INTT.

p50 = 1125899831345153 = 2^23 * 23 * 5835553 + 1 (verified prime).
g = 3 is a primitive root.  For negacyclic N=2^22 the twist psi has order
2N = 2^23; for cyclic N=2^23 the root has order 2^23.
"""
P = 1125899831345153
N = P - 1
assert N == (1 << 23) * 23 * 5835553
assert P == (1 << 22) * 268435438 + 1
assert pow(3, N // 2, P) != 1 and pow(3, N // 23, P) != 1 and pow(3, N // 5835553, P) != 1
print("p50", P, "factors of p-1: 2^23 * 23 * 5835553; g=3 primitive")
for k in (10, 12, 14, 16, 22, 23):
    w = pow(3, N // (1 << k), P)
    assert pow(w, 1 << k, P) == 1
    assert pow(w, 1 << (k - 1), P) == P - 1
    print(f"order 2^{k}: root={w} (w^(2^{k})=1, w^(2^{k-1})=-1)")
psi = pow(3, N // (1 << 23), P)
assert pow(psi, 1 << 23, P) == 1
assert pow(psi, 1 << 22, P) == P - 1
print("psi (order 2^23, negacyclic N=2^22) =", psi, "psi^2 =", psi * psi % P)
print("p50 < 2^50:", P < (1 << 50), "p50 mod 2^22:", P % (1 << 22))
