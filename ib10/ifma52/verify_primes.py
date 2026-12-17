#!/usr/bin/env python3
"""Verify the two moduli and the 50-bit NTT-prime conditions used by IFMA-01."""
def isprime(n):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        s += 1
        d //= 2
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True

P30 = 998244353
P50 = 1125899831345153
assert isprime(P30)
assert isprime(P50)
assert P50 < (1 << 50)
assert P50 % (1 << 22) == 1
assert P50 == (1 << 22) * 268435438 + 1
print("P30", P30, "prime", isprime(P30), "bits", P30.bit_length())
print("P50", P50, "prime", isprime(P50), "bits", P50.bit_length(),
      "P50 % 2^22 =", P50 % (1 << 22), "P50 < 2^50 =", P50 < (1 << 50))
