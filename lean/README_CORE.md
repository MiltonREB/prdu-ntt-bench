# IFMA52 Shoup bounds — verified core Lean

`IFMA52ShoupCore.lean` is a **self-contained Lean 4 proof (no Mathlib)** of the
integer 52-bit Shoup quotient/remainder bounds used by the p50 IFMA-02/03
prototype (`ib10/ifma52/ifma02_ntt.cpp`):

- `p50 = 1125899831345153`, `B52 = 2^52`;
- `c = floor(w * B52 / p50) < B52`;
- `q = floor(x * c / B52)`, `r = x*w - q*p50`;
- `q*p50 <= x*w < (q+2)*p50` and `r < 2*p50`;
- one conditional subtraction yields `(x*w) % p50`;
- `r < 2^51` (fits the signed 52-bit low residual).

## Verification

Local WSL2, Lean **4.34.1** (commit `5045d0056413266e57c625dcd7c365b10e377c52`):

```
cd lean
~/.elan/bin/lean --version
~/.elan/bin/lean IFMA52ShoupCore.lean
# axiom audit from a temporary copy with #print axioms:
'PRDUFormalAlgebra.IFMA52.shoupTable52_bound' depends on axioms: [propext, Quot.sound]
'PRDUFormalAlgebra.IFMA52.shoupEstimate52_bounds' depends on axioms: [propext, Quot.sound]
'PRDUFormalAlgebra.IFMA52.shoupResidue52_bound' depends on axioms: [propext, Quot.sound]
'PRDUFormalAlgebra.IFMA52.shoupCorrect52_exact' depends on axioms: [propext, Quot.sound]
'PRDUFormalAlgebra.IFMA52.shoupResidue52_signed52' depends on axioms: [propext, Quot.sound]
```

Output captured in `ifma52-core-lean.log`. No `sorry`; only standard axioms
(`propext`, `Quot.sound`).

## Scope and limits

- **Verified:** integer Shoup arithmetic bounds for p50 (local compilation).
- **Not covered:** the FUS **FP64-reciprocal** pointwise path
  (`FUS-PROOF-01` is a hand proof), C++/ISA correspondence (R4B), lane
  permutations, K5/workspace, the selector, or NTT-level equivalence.
- `IFMA52Shoup.lean` (Mathlib candidate) is **not verified**: public GitHub
  Actions became locked by billing before it could compile; local Mathlib was
  unavailable. Prefer `IFMA52ShoupCore.lean` for the verified statement.
- This is a partial G2/Lean result, not a complete R4A/R4B replacement.
