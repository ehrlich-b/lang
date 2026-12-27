import Init

-- A lower bound on the cost of every legal shopping list. The certificate
-- still owes the inequalities for the actual tariff and an attaining basket.
theorem basketBound (P F : Nat → Nat) (U : Nat) (zero : F 0 = 0)
    (step : ∀ n q, n ≤ U → 0 < q → q ≤ U → F n ≤ P q + F (n - q))
    (orders : List Nat) (n : Nat) (hn : n ≤ U)
    (legal : ∀ q ∈ orders, 0 < q ∧ q ≤ U) (covers : n ≤ orders.sum) :
    F n ≤ (orders.map P).sum := by
  induction orders generalizing n with
  | nil =>
    simp only [List.sum_nil] at covers
    have h : n = 0 := Nat.eq_zero_of_le_zero covers
    rw [h, zero]
    exact Nat.zero_le _
  | cons q qs ih =>
    simp only [List.sum_cons] at covers
    simp only [List.map_cons, List.sum_cons]
    have hq := legal q (List.mem_cons.mpr (Or.inl rfl))
    have rest : ∀ x ∈ qs, 0 < x ∧ x ≤ U :=
      fun x hx => legal x (List.mem_cons.mpr (Or.inr hx))
    have tail := ih (n - q) (Nat.le_trans (Nat.sub_le _ _) hn) rest (by omega)
    exact Nat.le_trans (step n q hn hq.1 hq.2) (Nat.add_le_add_left tail _)

set_option maxHeartbeats 8000000
set_option maxRecDepth 8192
set_option linter.unusedVariables false

abbrev Cart := List (Nat × Nat)
def decode (xs : Cart) : List Nat :=
  xs.flatMap (fun z => List.replicate z.2 z.1)
def Hits (P : Nat → Nat) (U n c : Nat) (xs : Cart) : Prop :=
  (∀ q ∈ decode xs, 0 < q ∧ q ≤ U) ∧ n ≤ (decode xs).sum ∧
  ((decode xs).map P).sum = c
def hitTest (P : Nat → Nat) (U n c : Nat) (xs : Cart) : Bool :=
  let ys := decode xs
  ys.all (fun q => decide (0 < q ∧ q ≤ U)) &&
    decide (n ≤ ys.sum) && decide ((ys.map P).sum = c)

theorem hitSound {P : Nat → Nat} {U n c : Nat} {xs : Cart}
    (h : hitTest P U n c xs = true) : Hits P U n c xs := by
  simp only [hitTest, Bool.and_eq_true, List.all_eq_true, decide_eq_true_eq] at h
  exact ⟨h.1.1, h.1.2, h.2⟩

def grid (P F : Nat → Nat) (N H : Nat) : Bool :=
  (List.range N).all fun n => (List.range H).all fun i =>
    decide (F n ≤ P (i+1) + F (n - (i+1)))

theorem gridSound {P F : Nat → Nat} {N H : Nat} (ok : grid P F N H = true)
    (n q : Nat) (hn : n < N) (hq : 0 < q) (hu : q ≤ H) :
    F n ≤ P q + F (n - q) := by
  unfold grid at ok
  cases q with
  | zero => omega
  | succ i =>
    exact of_decide_eq_true (List.all_eq_true.mp
      (List.all_eq_true.mp ok n (List.mem_range.mpr hn)) i (List.mem_range.mpr (by omega)))

-- Each row carries its own compressed witness. The optimizer need not be trusted.
def indexAt (s m n : Nat) := if n < s then n else s + (n-s) % m
def periodCost (s m c : Nat) (f : Nat → Nat) (n : Nat) :=
  (n-s) / m * c + f (indexAt s m n)
def periodCart (s m : Nat) (w : Nat → Cart) (n : Nat) : Cart :=
  (m, (n-s) / m) :: w (indexAt s m n)

theorem shiftCost {s m c : Nat} {f : Nat → Nat} (hm : 0 < m)
    (n : Nat) (hn : s ≤ n) :
    periodCost s m c f (n+m) = c + periodCost s m c f n := by
  have e : n+m-s = n-s+m := by omega
  simp only [periodCost, indexAt, ite_eq_right (show ¬ n + m < s by omega),
    ite_eq_right (show ¬ n < s by omega), e, Nat.add_mod_right, Nat.add_div_right _ hm,
    Nat.succ_mul]
  omega

theorem periodHit {P f : Nat → Nat} {w : Nat → Cart} {U s m : Nat}
    (hm : 0 < m) (hu : m ≤ U)
    (ok : (List.range (s+m)).all (fun i => hitTest P U i (f i) (w i)) = true)
    (n : Nat) :
    Hits P U n (periodCost s m (P m) f n) (periodCart s m w n) := by
  have b : indexAt s m n < s+m := by
    have := Nat.mod_lt (n-s) hm
    unfold indexAt
    split <;> omega
  have e : (n-s)/m * m + indexAt s m n = n := by
    have h := Nat.div_add_mod' (n-s) m
    unfold indexAt
    split
    · have hz : n-s = 0 := by omega
      rw [hz, Nat.zero_div, Nat.zero_mul, Nat.zero_add]
    · omega
  have h := hitSound (List.all_eq_true.mp ok _ (List.mem_range.mpr b))
  rcases h with ⟨legal, cover, cost⟩
  unfold Hits periodCart periodCost
  rw [show decode ((m,(n-s)/m) :: w (indexAt s m n)) =
    List.replicate ((n-s)/m) m ++ decode (w (indexAt s m n)) from rfl]
  refine ⟨?_, ?_, ?_⟩
  · intro q hq
    rcases List.mem_append.mp hq with hq | hq
    · rw [(List.mem_replicate.mp hq).2]
      exact ⟨hm, hu⟩
    · exact legal q hq
  · rw [List.sum_append, List.sum_replicate_nat]
    exact Nat.le_trans (Nat.le_of_eq e.symm) (Nat.add_le_add_left cover _)
  · rw [List.map_append, List.map_replicate, List.sum_append, List.sum_replicate_nat, cost]

-- The rectangle includes the complete seam and each truncating final order.
theorem smallStep {P F : Nat → Nat} {s m H c : Nat}
    (hm : 0 < m) (period : ∀ n, s ≤ n → F (n+m) = c + F n)
    (ok : grid P F (s+m+H) H = true) (q : Nat) (hq : 0 < q) (h : q ≤ H)
    (n : Nat) : F n ≤ P q + F (n-q) := by
  induction n using Nat.strongRecOn with
  | ind n ih =>
    by_cases b : n < s+m+H
    · exact gridSound ok n q b hq h
    have a := ih (n-m) (by omega)
    have t := period (n-m) (by omega)
    have u := period (n-m-q) (by omega)
    rw [show n-m+m = n by omega] at t
    rw [show n-m-q+m = n-q by omega] at u
    omega

-- Strip a legal pack from an arbitrary large order. No relation q ≤ n is used.
theorem allStep {P F : Nat → Nat} {U m H : Nat}
    (hm : 0 < m) (mh : m ≤ H)
    (small : ∀ q, 0 < q → q ≤ H → ∀ n, F n ≤ P q + F (n-q))
    (strip : ∀ q, H < q → q ≤ U → P m + P (q-m) ≤ P q)
    (q : Nat) (hq : 0 < q) (hu : q ≤ U) (n : Nat) : F n ≤ P q + F (n-q) := by
  induction q using Nat.strongRecOn generalizing n with
  | ind q ih =>
    by_cases h : q ≤ H
    · exact small q hq h n
    have a := small m hm mh n
    have b := ih (q-m) (by omega) (by omega) (by omega) (n-m)
    have d := strip q (by omega) hu
    rw [show n-m-(q-m) = n-q by omega] at b
    omega
