/-!
# IFMA52 integer Shoup bounds for p50 (core Lean, no Mathlib)

Self-contained certificate of the 52-bit Shoup quotient/remainder bounds used
by the p50 IFMA-02/03 prototype. It proves:
  c = floor(w*B/p) < B
  q*p <= x*w < (q+2)*p
  r = x*w - q*p < 2p
  one conditional subtraction gives (x*w) % p
for 0 <= x,w < p50, B = 2^52, p50 = 1125899831345153.
This is integer arithmetic only; it does not cover the FP64 reciprocal
pointwise path of FUS or C++/ISA refinement (R4B).
-/

namespace PRDUFormalAlgebra.IFMA52

abbrev p50 : Nat := 1125899831345153
abbrev B52 : Nat := 4503599627370496

def shoupTable52 (w : Nat) : Nat := w * B52 / p50
def shoupEstimate52 (x w : Nat) : Nat := x * shoupTable52 w / B52
def shoupResidue52 (x w : Nat) : Nat := x * w - shoupEstimate52 x w * p50
def shoupCorrect52 (x w : Nat) : Nat :=
  if p50 <= shoupResidue52 x w then shoupResidue52 x w - p50
  else shoupResidue52 x w

theorem p50_lt_B52 : p50 < B52 := by decide

theorem shoupTable52_bound (w : Nat) (hw : w < p50) :
    shoupTable52 w < B52 := by
  have h : p50 * (w * B52 / p50) + w * B52 % p50 = w * B52 :=
    Nat.div_add_mod _ _
  have hr : w * B52 % p50 < p50 := Nat.mod_lt _ (by decide)
  simp only [shoupTable52, p50, B52] at h hw hr ⊢
  omega

theorem shoupEstimate52_bounds (x w : Nat) (hx : x < p50)
    (hw : w < p50) :
    shoupEstimate52 x w * p50 <= x * w ∧
      x * w < (shoupEstimate52 x w + 2) * p50 := by
  let c := shoupTable52 w
  let r := w * B52 % p50
  let q := shoupEstimate52 x w
  let s := x * c % B52
  have hc : p50 * c + r = w * B52 := Nat.div_add_mod _ _
  have hq : B52 * q + s = x * c := Nat.div_add_mod _ _
  have hr : r < p50 := Nat.mod_lt _ (by decide)
  have hs : s < B52 := Nat.mod_lt _ (by decide)
  have hxr : x * r < B52 * p50 := by
    have h1a : x * r <= p50 * r :=
      Nat.mul_le_mul_right r (Nat.le_of_lt hx)
    have h1b : p50 * r < p50 * p50 :=
      Nat.mul_lt_mul_of_pos_left hr (by decide)
    have h1 : x * r < p50 * p50 := Nat.lt_of_le_of_lt h1a h1b
    have h2 : p50 * p50 < B52 * p50 :=
      Nat.mul_lt_mul_of_pos_right p50_lt_B52 (by decide)
    exact Nat.lt_trans h1 h2
  have he : B52 * (x * w) =
      B52 * (q * p50) + p50 * s + x * r := by
    calc
      B52 * (x * w) = x * (w * B52) := by
        rw [Nat.mul_comm B52 (x * w), Nat.mul_assoc]
      _ = x * (p50 * c + r) := by rw [hc]
      _ = p50 * (x * c) + x * r := by
        rw [Nat.mul_add, Nat.mul_left_comm x p50 c]
      _ = p50 * (B52 * q + s) + x * r := by rw [hq]
      _ = p50 * (B52 * q) + p50 * s + x * r := by rw [Nat.mul_add]
      _ = B52 * (q * p50) + p50 * s + x * r := by
        rw [Nat.mul_left_comm p50 B52 q, Nat.mul_comm p50 q]
  simp only [p50, B52] at *
  constructor <;> omega

theorem shoupResidue52_bound (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupResidue52 x w < 2 * p50 := by
  have h := shoupEstimate52_bounds x w hx hw
  change x * w - shoupEstimate52 x w * p50 < 2 * p50
  have h0 : shoupEstimate52 x w * p50 <= x * w := h.1
  have h1 : x * w < (shoupEstimate52 x w + 2) * p50 := h.2
  simp only [p50, B52] at h0 h1 ⊢
  omega

theorem shoupCorrect52_exact (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupCorrect52 x w = (x * w) % p50 := by
  have h := shoupEstimate52_bounds x w hx hw
  have hb := shoupResidue52_bound x w hx hw
  simp only [p50, B52] at *
  have he : x * w = shoupEstimate52 x w * p50 + shoupResidue52 x w := by
    unfold shoupResidue52
    have h0 : shoupEstimate52 x w * p50 <= x * w := h.1
    rw [Nat.add_comm]
    exact (Nat.sub_add_cancel h0).symm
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
    have hlt : shoupResidue52 x w < p50 + p50 := by omega
    exact Nat.sub_lt_left_of_lt_add hc hlt
  · rw [if_neg hc, Nat.mod_eq_of_lt (Nat.lt_of_not_ge hc)]

theorem shoupResidue52_signed52 (x w : Nat) (hx : x < p50)
    (hw : w < p50) : shoupResidue52 x w < 2 ^ 51 := by
  have hb := shoupResidue52_bound x w hx hw
  simp only [p50, B52] at hb ⊢
  omega

end PRDUFormalAlgebra.IFMA52
