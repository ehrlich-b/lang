prelude
import Init.Data.Nat.Bitwise.Basic
import Init.Data.Nat.Gcd

namespace Probe

mutual
  inductive Tree (α : Type) where
    | leaf : α → Tree α
    | branch : Forest α → Tree α
  inductive Forest (α : Type) where
    | nil : Forest α
    | cons : Tree α → Forest α → Forest α
end

inductive Rose (α : Type) where
  | node : α → List (Rose α) → Rose α

inductive W where
  | node : (Nat → W) → W

inductive Chain : Nat → Type where
  | endAt : Chain 0
  | step : Chain n → Chain (n + 1)

def n : Nat := 123456789123456789123456789
def m : Nat := 987654321987654321
theorem plus : Nat.add n m = 123456790111111111111111110 := rfl
theorem minus : Nat.sub n m = 123456788135802467135802468 := rfl
theorem sat : Nat.sub m n = 0 := rfl
theorem times : Nat.mul n m = 121932631356500531469135800347203169112635269 := rfl
theorem power : Nat.pow 3 99 = 171792506910670443678820376588540424234035840667 := rfl
theorem div : Nat.div n m = 124999998 := rfl
theorem mod : Nat.mod n m = 850308642973765431 := rfl
theorem divZero : Nat.div n 0 = 0 := rfl
theorem modZero : Nat.mod n 0 = n := rfl
theorem gcd : Nat.gcd n m = 9 := rfl
theorem land : Nat.land n m = 45194461172732433 := rfl
theorem lor : Nat.lor n m = 123456790065916649938378677 := rfl
theorem xor : Nat.xor n m = 123456790020722188765646244 := rfl
theorem shl : Nat.shiftLeft n 63 = 1138687896561168177131728687993040792570560512 := rfl
theorem shr : Nat.shiftRight n 63 = 13385211 := rfl
theorem le : Nat.ble m n = true := rfl
theorem eq : Nat.beq n m = false := rfl
theorem bytes : "π🍋".toByteArray.size = 6 := rfl
theorem byteVal : "π🍋".toByteArray.getAsNat! 1 = 128 := rfl

def ident (x : Nat) := x
def one : Nat := Nat.succ 0
opaque hidden : Nat := 3
axiom token : Nat
theorem sameProof (p : Prop) (x y : p) : x = y := rfl
theorem functionEta (f : Nat → Nat) : (fun x => f x) = f := rfl
theorem pairEta (p : Nat × Nat) : (p.1, p.2) = p := rfl
theorem unique (x y : Unit) : x = y := rfl
theorem uniqueFn (x y : Nat → Unit) : x = y := by funext n; rfl
theorem useK (a : Nat) (h : a = a) : Eq.rec (motive := fun _ _ => Nat) a h = a := rfl
theorem useQuot (n : Nat) :
    Quot.lift (fun x => x) (fun _ _ e => e) (Quot.mk Eq n) = n := rfl
def rel (a : Nat) (b : Nat) := a = b
def zeta (a : Nat) := let b := Nat.succ a; Nat.add b b

universe u v
def polymorphic (α : Sort u) (β : Sort v) (x : α) (_ : β) := x
def dependent (α : Sort u) (β : α → Sort v) (f : (x : α) → β x) := f
end Probe
