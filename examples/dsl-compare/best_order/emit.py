"""Specialize Basket.lean to the parsed arithmetic tree and proposed schedule."""
from pathlib import Path

from .solve import propose, singles
from .tariff import require


def ite(rows, leaf):
    *rest, last = rows
    value = leaf(last)
    for r in reversed(rest):
        value = f"if q ≤ {r[1]} then {leaf(r)} else ({value})"
    return value


def line(r):
    a, b = r[2:4]
    pos = f"{max(0, a)} * q + {max(0, b)}"
    if min(a, b) < 0:
        return f"({pos} - ({max(0, -a)} * q + {max(0, -b)}))"
    return pos


def translate(tree, rows, U):
    # Inline lets but keep their safety checks, including unused bindings.
    name, root = tree

    def arm(t, env, path):
        needed = []

        def expr(x):
            if isinstance(x, int):
                s, v = f"({x} : Int)", x
            elif isinstance(x, str):
                s, v = env[x]
            else:
                l, a = expr(x[1])
                r, b = expr(x[2])
                s = f"({l} {x[0]} {r})"
                v = {"+": a+b, "-": a-b, "*": a*b}[x[0]]
            needed.append(f"in64 {s}")
            return s, v

        if t[0] == "return":
            raw, v = expr(t[1])
        elif t[0] == "let":
            rhs = expr(t[2])
            raw, safe, v = arm(t[3], {**env, t[1]: rhs}, path)
            needed.append(f"({safe})")
        else:
            (l, x), (r, y) = expr(t[1]), expr(t[2])
            test = f"({l} > {r})"
            if path is not None:
                path.append((test, x > y))
            a, sa, u = arm(t[3], env, path if x > y else None)
            b, sb, w = arm(t[4], env, path if x <= y else None)
            raw = f"(if {test} then {a} else {b})"
            needed.append(f"(if {test} then ({sa}) else ({sb}))")
            v = u if x > y else w
        return raw, " ∧ ".join(dict.fromkeys(needed)), v

    def walk(n, path):
        return arm(root, {name: ("(q : Int)", n)}, path)

    raw, safe, _ = walk(1, None)
    out = f"""
namespace Bill
def in64 (x : Int) : Prop := -9223372036854775808 ≤ x ∧ x ≤ 9223372036854775807
def raw (q : Nat) : Int := {raw}
def safe (q : Nat) : Prop := in64 (q : Int) ∧ ({safe})
def P (q : Nat) : Nat := {ite(rows, line)}

"""
    conclusion = "safe q ∧ (P q : Int) = raw q"
    for i, (lo, hi, a, b) in enumerate(rows):
        path, other = [], []
        for n, where in [(lo, path), (hi, other)]:
            require(walk(n, where)[2] == a*n+b, "line endpoint disagrees")
        require(path == other, "guard changes in segment")
        tests = path + [(f"(q ≤ {h})", hi <= h) for _, h, *_ in rows[:-1]]
        out += f"theorem path{i} (q : Nat) (lo : {lo} ≤ q) (hi : q ≤ {hi}) : {conclusion} := by\n"
        for j, (expr, yes) in enumerate(tests):
            cond = expr if yes else "¬ " + expr
            out += f"  have g{j} : {cond} := by omega\n"
        hints = "".join(f", g{j}" for j in range(len(tests)))
        out += f"  simp only [safe, in64, P, raw{hints}, ite_true, ite_false] <;> omega\n\n"
    out += f"theorem domain (q : Nat) (h : 0 < q) (u : q ≤ {U}) : {conclusion} := by\n"
    for i, r in enumerate(rows[:-1]):
        out += f"  by_cases e{i} : q ≤ {r[1]}\n  · exact path{i} q (by omega) e{i}\n"
    out += f"  exact path{len(rows)-1} q (by omega) u\n"
    return out


def linear(rows, U):
    return f"""
def F (q : Nat) : Nat := if q ≤ 0 then 0 else ({ite(rows,line)})
def W (n : Nat) : Cart := if n = 0 then [] else [(single n,1)]

theorem step (n q : Nat) (hn : n ≤ {U}) (hq : 0 < q) (hu : q ≤ {U}) :
    F n ≤ P q + F (n-q) := by
  unfold F P
  repeat' first | split | omega

theorem one (n : Nat) (hp : 0 < n) (hn : n ≤ {U}) :
    n ≤ single n ∧ single n ≤ {U} ∧ P (single n) = F n := by
  unfold P single F
  repeat' first | split | omega

theorem attain (n : Nat) (hn : n ≤ {U}) : Hits P {U} n (F n) (W n) := by
  by_cases h : n = 0
  · subst n
    exact hitSound (by decide +kernel)
  have ⟨a,b,c⟩ := one n (by omega) hn
  have e : decode (W n) = [single n] := by
    rw [W, ite_eq_right h]
    rfl
  unfold Hits
  rw [e]
  simp only [List.mem_singleton, List.map_cons, List.map_nil, List.sum_cons, List.sum_nil, Nat.add_zero]
  exact ⟨fun q hq => hq.symm ▸ And.intro (by omega) b, a, c⟩

"""


def periodic(d, U):
    s, m, H = d["s"], d["m"], d["H"]
    table = [(v, list(map(tuple, xs))) for v, xs in d["table"]]
    return f"""
def table : List (Nat × Cart) := {table}
def f (n : Nat) := (table[n]?.getD (0,[])).1
def w (n : Nat) := (table[n]?.getD (0,[])).2
def F := periodCost {s} {m} (P {m}) f
def W := periodCart {s} {m} w
theorem strip (q : Nat) (h : {H} < q) (u : q ≤ {U}) :
    P {m} + P (q-{m}) < P q := by
  rw [show P {m} = {d['c']} from rfl]
  unfold P
  repeat' first | split | omega

theorem rect : grid P F ({s}+{m}+{H}) {H} = true := by decide +kernel

theorem step (n q : Nat) (hn : n ≤ {U}) (hq : 0 < q) (hu : q ≤ {U}) :
    F n ≤ P q + F (n-q) := by
  have per : ∀ x, {s} ≤ x → F (x+{m}) = P {m} + F x :=
    shiftCost (s:={s}) (m:={m}) (c:=P {m}) (f:=f) (by decide)
  exact allStep (m:={m}) (H:={H}) (by decide) (by decide)
    (smallStep (by decide) per rect) (fun x h u => Nat.le_of_lt (strip x h u)) q hq hu n

theorem attain (n : Nat) (hn : n ≤ {U}) : Hits P {U} n (F n) (W n) :=
  periodHit (f:=f) (s:={s}) (w:=w) (m:={m}) (by decide) (by decide) (by decide +kernel) n

"""


def generate(tree, rows, U):
    sol = propose(rows, U)
    one = singles(rows)
    src = Path(__file__).with_name("Basket.lean").read_text() + translate(tree, rows, U)
    src += f"""
def single (q : Nat) : Nat := {ite(one, lambda r: str(r[4] or 'q'))}

theorem cheapest (n q : Nat) (hp : 0 < n) (h : n ≤ q) (u : q ≤ {U}) :
    n ≤ single n ∧ single n ≤ {U} ∧ P (single n) ≤ P q := by
  unfold P single
  repeat' first | split | omega
"""
    src += periodic(sol, U) if sol["mode"] == "period" else linear(one, U)
    src += f"""
theorem zero : F 0 = 0 := by rfl

theorem optimal (n : Nat) (hn : n ≤ {U}) :
    Hits P {U} n (F n) (W n) ∧
    ∀ orders : List Nat, (∀ q ∈ orders, 0 < q ∧ q ≤ {U}) →
    n ≤ orders.sum → F n ≤ (orders.map P).sum :=
  ⟨attain n hn, fun orders => basketBound P F {U} zero step orders n hn⟩

#print axioms domain
#print axioms cheapest
#print axioms optimal
end Bill
"""
    return src, dict(U=U, pieces=rows, singles=one, solution=sol)
