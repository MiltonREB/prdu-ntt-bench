import Mathlib

/-!
# IFMA52 integer Shoup bounds for p50

This file isolates the 52-bit Shoup quotient/remainder arithmetic used by the
p50 IFMA-02/03 prototype (`ib10/ifma52/ifma02_ntt.cpp`). It does not formalize
the C++ or the FP64-reciprocal pointwise path used by the FUS campaign; those
remain R4B/IFMA-52 obligations.

p50 = 1125899831345153 = 2^23 * 23 * 5835553 + 1, B = 2^52.
For 0 <= x,w < p50, with c = floor(w*B/p), q = floor(x*c/B):
  q*p <= x*w < (q+2)*p and r = x*w - q*p < 2p,
so one conditional subtraction gives the exact residue modulo p50.
-/

namespace PRDUFormalAlgebra.IFMA52

/-- The 50-bit NTT prime used by the p50 prototype. -/
abbrev p50 : Nat := 1125899831345153

/-- 2^52, the IFMA52 low/high split base. -/
abbrev B52 : Nat := 4503599627370496

/-- Precomputed 52-bit Shoup reciprocal of w. -/
def shoupTable52 (w : Nat) : Nat := w * B52 / p50

/-- 52-bit Shoup quotient estimate q = floor(x * floor(w*B/p) / B). -/
def shoupEstimate52 (x w : Nat) : Nat := x * shoupTable52 w / B52

/-- Unreduced remainder r = x*w - q*p. -/
def shoupResidue52 (x w : Nat) : Nat :=
  x * w - shoupEstimate52 x w * p50

/-- One conditional subtraction of p50. -/
def shoupCorrect52 (x w : Nat) : Nat :=
  if p50 <= shoupResidue52 x w then shoupResidue52 x w - p50
  else shoupResidue52 x w

theorem p50_lt_B52 : p50 < B52 := by decide

/-- c = floor(w*B/p) < B for every canonical w < p. -/
theorem shoupTable52_bound (w : Nat) (hw : w < p50) :
    shoupTable52 w < B52 := by
  simp only [p50, B52] at hw ⊢
  have h : p50 * (w * B52 / p50) + w * B52 % p50 = w * B52 :=
    Nat.div_add_mod _ _
  have hr : w * B52 % p50 < p50 := Nat.mod_lt _ (by decide)
  change w < p50 at hw
  change w * B52 / p50 < B52
  omega

/-- No overshoot and at most one q-step for every canonical pair. -/
theorem shoupEstimate52_bounds (x w : Nat) (hx : x < p50)
    (hw : w < p50) :
    shoupEstimate52 x w * p50 <= x * w ∧
      x * w < (shoupEstimate52 x w + 2) * p50 := by
  simp only [p50, B52] at hx hw ⊢
  let c := shoupTable52 w
  let r := w * B52 % p50
  let q := shoupEstimate52 x w
  let s := x * c % B52
  have hc : p50 * c + r = w * B52 :=
    Nat.div_add_mod _ _
  have hq : B52 * q + s = x * c :=
    Nat.div_add_mod _ _
  have hr : r < p50 := Nat.mod_lt _ (by decide)
  have hs : s < B52 := Nat.mod_lt _ (by decide)
  have hx' : x < p50 := hx
  have hxr : x * r < B52 * p50 := by
    have h1 : x * r < p50 * p50 := by nlinarith [hx, hr]
    have h2 : p50 * p50 < B52 * p50 := by nlinarith [p50_lt_B52]
    exact lt_trans h1 h2
  have he : B52 * (x * w) =
      B52 * (q * p50) + p50 * s + x * r := by
    calc
      B52 * (x * w) = x * (w * B52) := by ring
      _ = x * (p50 * c + r) := by rw [hc]
      _ = p50 * (x * c) + x * r := by ring
      _ = p50 * (B52 * q + s) + x * r := by rw [hq]
      _ = _ := by ring
  change q * p50 <= x * w ∧ x * w < (q + 2) * p50
  constructor <;> omega

/-- The unreduced remainder is strictly below 2*p50. -/
theorem shoupResidue52_bound (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupResidue52 x w < 2 * p50 := by
  simp only [p50, B52] at hx hw ⊢
  have h := shoupEstimate52_bounds x w hx hw
  change shoupEstimate52 x w * p50 <= x * w ∧
    x * w < (shoupEstimate52 x w + 2) * p50 at h
  change x * w - shoupEstimate52 x w * p50 < 2 * p50
  omega

/-- One conditional subtraction yields the exact canonical residue. -/
theorem shoupCorrect52_exact (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupCorrect52 x w = (x * w) % p50 := by
  simp only [p50, B52] at hx hw ⊢
  have h := shoupEstimate52_bounds x w hx hw
  have hb := shoupResidue52_bound x w hx hw
  have he : x * w = shoupEstimate52 x w * p50 + shoupResidue52 x w := by
    unfold shoupResidue52
    omega
  have hm : (x * w) % p50 = shoupResidue52 x w % p50 := by
    calc
      (x * w) % p50 =
          (shoupEstimate52 x w * p50 + shoupResidue52 x w) % p50 :=
            congrArg (fun a : Nat => a % p50) he
      _ = shoupResidue52 x w % p50 := by rw [Nat.add_mod]; simp
  rw [hm]
  unfold shoupCorrect52
  by_cases hc : p50 <= shoupResidue52 x w
  · rw [if_pos hc, Nat.mod_eq_sub_mod hc]
    apply (Nat.mod_eq_of_lt _).symm
    change shoupResidue52 x w - p50 < p50
    change shoupResidue52 x w < 2 * p50 at hb
    omega
  · rw [if_neg hc, Nat.mod_eq_of_lt (Nat.lt_of_not_ge hc)]

/-- The unreduced residue fits in the 52-bit (signed) window used by the SIMD
    low-52 residual: r < 2*p50 < 2^51 < 2^52. -/
theorem shoupResidue52_signed52 (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupResidue52 x w < 2 ^ 51 := by
  simp only [p50, B52] at hx hw ⊢
  have hb := shoupResidue52_bound x w hx hw
  omega

end PRDUFormalAlgebra.IFMA52
