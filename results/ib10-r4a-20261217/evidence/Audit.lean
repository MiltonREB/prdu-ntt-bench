import Mathlib

/-! R4A: scalar arithmetic contracts for K13b and K14, independent of the
frozen negacyclic proofs. These are not yet a proof of SIMD lane permutations,
C++ implementation refinement, concurrency, or the selector. -/
namespace PRDUFormalAlgebra.UnifiedR4

abbrev P : Nat := 998244353
abbrev B : Nat := 4294967296

theorem lazyWordBound : 4 * P < B := by decide

def lazyShoupQ (x w : Nat) : Nat := x * (w * B / P) / B
def lazyShoupR (x w : Nat) : Nat := x * w - lazyShoupQ x w * P

/-- K13b: Shoup's bound holds for every unsigned word, not just x < P. -/
theorem lazyShoup_bounds (x w : Nat) (hx : x < B) (hw : w < P) :
    lazyShoupQ x w * P ≤ x * w ∧ lazyShoupR x w < 2 * P := by
  let c := w * B / P
  let r := w * B % P
  let q := x * c / B
  let s := x * c % B
  have hc : P * c + r = w * B := Nat.div_add_mod _ _
  have hq : B * q + s = x * c := Nat.div_add_mod _ _
  have hr : r < P := Nat.mod_lt _ (by decide)
  have hs : s < B := Nat.mod_lt _ (by decide)
  have hxr : x * r < B * P := by
    calc
      x * r ≤ x * P := Nat.mul_le_mul_left x (Nat.le_of_lt hr)
      _ < B * P := Nat.mul_lt_mul_of_pos_right hx (by decide)
  have he : B * (x * w) = B * (q * P) + P * s + x * r := by
    calc
      B * (x * w) = x * (w * B) := by ring
      _ = x * (P * c + r) := by rw [hc]
      _ = P * (x * c) + x * r := by ring
      _ = P * (B * q + s) + x * r := by rw [hq]
      _ = _ := by ring
  change q * P ≤ x * w ∧ x * w - q * P < 2 * P
  simp only [P, B] at *
  omega

theorem lazyShoup_congruent (x w : Nat) (hx : x < B) (hw : w < P) :
    lazyShoupR x w % P = (x * w) % P := by
  have h := (lazyShoup_bounds x w hx hw).1
  have he : x * w = lazyShoupQ x w * P + lazyShoupR x w := by
    unfold lazyShoupR
    omega
  calc
    lazyShoupR x w % P =
        (lazyShoupQ x w * P + lazyShoupR x w) % P := by
          rw [Nat.add_mod]; simp
    _ = (x * w) % P := by rw [← he]

def lazyRed2 (r : Nat) : Nat := if 2 * P ≤ r then r - 2 * P else r

theorem lazyRed2_bound (r : Nat) (hr : r < 4 * P) :
    lazyRed2 r < 2 * P := by
  unfold lazyRed2
  split <;> omega

theorem lazyRed2_congruent (r : Nat) (hr : r < 4 * P) :
    lazyRed2 r % P = r % P := by
  unfold lazyRed2
  simp only [P] at *
  split <;> omega

/-- Exact unsigned-add and biased-subtraction ranges before min reduction. -/
theorem lazyButterfly_bounds (u v : Nat) (hu : u < 2 * P) (hv : v < 2 * P) :
    u + v < B ∧ v ≤ u + 2 * P ∧ u + 2 * P - v < B ∧
    lazyRed2 (u + v) < 2 * P ∧ lazyRed2 (u + 2 * P - v) < 2 * P := by
  simp only [P, B] at *
  refine ⟨by omega, by omega, by omega, lazyRed2_bound _ (by unfold P; omega), lazyRed2_bound _ (by unfold P; omega)⟩

theorem lazyButterfly_congruent (u v : Nat) (hu : u < 2 * P) (hv : v < 2 * P) :
    lazyRed2 (u + v) % P = (u + v) % P ∧
    lazyRed2 (u + 2 * P - v) % P = (u + 2 * P - v) % P := by
  exact ⟨lazyRed2_congruent _ (by omega), lazyRed2_congruent _ (by omega)⟩

/-- K14 constants taken from the actual AVX2 reconstruction. -/
abbrev M : Nat := 18479187002
abbrev C : Nat := 1299317818
def compactQ0 (w : Nat) : Nat := 4 * w + w * C / B
def compactResidue (w : Nat) : Nat := w * B - compactQ0 w * P
def compactQuot (w : Nat) : Nat :=
  compactQ0 w + (if P ≤ compactResidue w then 1 else 0)

theorem compactConstants : M = 4 * B + C ∧ B * B = M * P + 932051910 := by decide

theorem compactQ0_eq (w : Nat) : compactQ0 w = w * M / B := by
  unfold compactQ0
  simp only [B, C, M] at *
  omega

/-- K14: the reciprocal estimate is exact or one below the quotient. -/
theorem compactQ0_bounds (w : Nat) (hw : w < P) :
    compactQ0 w * P ≤ w * B ∧ w * B < (compactQ0 w + 2) * P := by
  have h := compactQ0_eq w
  have hd : B * (w * M / B) + w * M % B = w * M := Nat.div_add_mod _ _
  have hr : w * M % B < B := Nat.mod_lt _ (by decide)
  simp only [P, B, M] at *
  omega

theorem compactResidue_bound (w : Nat) (hw : w < P) :
    compactResidue w < 2 * P := by
  have h := compactQ0_bounds w hw
  unfold compactResidue
  simp only [P, B] at *
  omega

/-- The AVX2 low-word remainder (0 - q0*P modulo B) is the exact residual. -/
theorem compactLowWord_eq (w : Nat) (hw : w < P) :
    (B - (compactQ0 w * P) % B) % B = compactResidue w := by
  have h := compactQ0_bounds w hw
  have hr := compactResidue_bound w hw
  unfold compactResidue at *
  simp only [P, B] at *
  omega

theorem compactQuot_exact (w : Nat) (hw : w < P) :
    compactQuot w = w * B / P := by
  have h := compactQ0_bounds w hw
  have hr := compactResidue_bound w hw
  unfold compactQuot compactResidue
  unfold compactResidue at hr
  simp only [P, B] at *
  split <;> omega

theorem compactQuot_word (w : Nat) (hw : w < P) :
    compactQuot w < B := by
  rw [compactQuot_exact w hw]
  simp only [P, B] at *
  omega

end PRDUFormalAlgebra.UnifiedR4

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyWordBound

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyShoup_bounds

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyShoup_congruent

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyRed2_bound

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyRed2_congruent

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyButterfly_bounds

#print axioms PRDUFormalAlgebra.UnifiedR4.lazyButterfly_congruent

#print axioms PRDUFormalAlgebra.UnifiedR4.compactConstants

#print axioms PRDUFormalAlgebra.UnifiedR4.compactQ0_eq

#print axioms PRDUFormalAlgebra.UnifiedR4.compactQ0_bounds

#print axioms PRDUFormalAlgebra.UnifiedR4.compactResidue_bound

#print axioms PRDUFormalAlgebra.UnifiedR4.compactLowWord_eq

#print axioms PRDUFormalAlgebra.UnifiedR4.compactQuot_exact

#print axioms PRDUFormalAlgebra.UnifiedR4.compactQuot_word
