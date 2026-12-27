"""Run after make build with python3 test_best_order.py --project BUILT_LAKE_DIR."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile

COMMAND = Path(__file__).resolve().with_name("best-order")
TOP = 10**15
PILOT = """fn bill(units) {
    if (units > 3) { return 4 * units; }
    else {
        if (units > 2) { return 5; }
        else { return 4 * units; }
    }
}
"""
MENU = """fn bill(units) {
    if (units > 11) { return 4 * units; }
    else {
        if (units > 10) { return 13; }
        else {
            if (units > 7) { return 4 * units; }
            else {
                if (units > 6) { return 9; }
                else { return 4 * units; }
            }
        }
    }
}
"""
FEE = """fn bill(units) {
    let fee = 2;
    let delta = units - 13;
    if (delta > 0) { return 5 * units + fee; }
    else {
        if (units > 12) { return 18 + fee; }
        else {
            if (units > 5) { return 5 * units + fee; }
            else {
                if (units > 4) { return 6 + fee; }
                else { return 5 * units + fee; }
            }
        }
    }
}
"""
CLIFF = """fn bill(q) {
    if (q > 8) { return 3 * q; }
    else { return 5 * q + 1; }
}
"""


def compare(reply, price):
    from best_order.solve import quote

    # For these fixtures any size over 500 costs more than an ordinary 500.
    # Stop at first coverage, so the last order can overshoot by at most 499.
    exact = [0] + [math.inf] * 999
    for q in range(1, 501):
        p = price(q)
        for t in range(q, len(exact)):
            exact[t] = min(exact[t], exact[t-q] + p)
    data = json.loads((Path(reply["evidence"]) / "cert.json").read_text())
    for n in range(501):
        v = quote(data, n)
        assert v["cents"] == min(exact[n:n+500]), (n, v)
        assert v["cents"] == sum(price(q)*k for q, k in v["basket"])
        assert v["supplied"] == sum(q*k for q, k in v["basket"]) >= n
        assert v["surplus"] == v["supplied"] - n
        assert (v["best_single_cents"], v["best_single_size"]) == min(
            (price(q), q) for q in range(max(1, n), 501))
    print("exact-total knapsack and single orders agree for all 501 demands")


def exercise(project, root):
    plan = root / "plan.tariff"

    def run(source, u, n, *, fresh=False, reject=False):
        plan.write_text(source)
        cmd = [COMMAND, "--project", project, "--cache", root / "cache"]
        if fresh:
            cmd.append("--fresh")
        p = subprocess.run([*cmd, plan, str(u), str(n)], text=True, stdout=subprocess.PIPE)
        print(p.stdout, end="", flush=True)
        v = json.loads(p.stdout)
        if reject:
            assert p.returncode == 2 and v["status"] == "unknown" and "cents" not in v
        else:
            assert p.returncode == 0 and v["status"] == "checked"
            assert (v["U"], v["demand"]) == (u, n)
            assert not fresh or not v["reused"]
        return v

    a = run(PILOT, 12, 2, fresh=True)
    assert (a["cents"], a["basket"], a["surplus"]) == (5, [[3, 1]], 1)
    b = run(PILOT, 12, 4)
    assert b["reused"] and b["cents"] == 9 and b["supplied"] == 4
    z = run(PILOT, 12, 0)
    assert z["basket"] == [] and z["cents"] == z["supplied"] == 0
    top = run(MENU, TOP, TOP, fresh=True)
    assert top["basket"] == [[11, 90_909_090_909_091]]
    assert top["cents"] == 1_181_818_181_818_183 and top["surplus"] == 1
    compare(top, lambda q: {7: 9, 11: 13}.get(q, 4*q))
    old = run(MENU, TOP, 14)
    assert old["reused"] and old["basket"] == [[7, 2]]
    assert (old["cents"], old["best_single_cents"]) == (18, 56)
    changed = MENU.replace("return 9;", "return 14;")
    new = run(changed, TOP, 14)
    assert not new["reused"] and old["evidence"] != new["evidence"]
    assert (new["cents"], new["best_single_cents"]) == (25, 56)
    assert new["basket"] == [[3, 1], [11, 1]]
    compare(new, lambda q: {7: 14, 11: 13}.get(q, 4*q))
    fee = run(FEE, TOP, 14, fresh=True)
    compare(fee, lambda q: {5: 8, 13: 20}.get(q, 5*q+2))
    cliff = run(CLIFF, TOP, 6, fresh=True)
    assert (cliff["basket"], cliff["cents"], cliff["surplus"]) == ([[9, 1]], 27, 3)
    assert run(CLIFF, TOP, 5)["cents"] == 26

    for u, n in [(0, 0), (-1, 0), (12, -1), (12, 13), (2**63, 1)]:
        run(PILOT, u, n, reject=True)
    for body in ("return q*q;", "return q-2;", "return q*9223372036854775807;",
                 "let t = 9223372036854775807 + q; return t-q;", "return 2 / q;"):
        run("fn bill(q) { " + body + " }", 12, 1, reject=True)

    # The same source at a different ceiling cannot reuse the previous proof.
    run(MENU, 2**62, 14, reject=True)
    from best_order import audit

    proof = Path(old["evidence"])
    path = proof / "Cert.ndjson"
    complete = path.read_bytes()
    path.write_bytes(complete.rsplit(b"\n", 2)[0] + b"\n")
    try:
        run(MENU, TOP, 14, reject=True)
        # The Lang kernel accepts this valid prefix. It omits the last theorem.
        report = subprocess.check_output([proof / "checker", path], text=True)
        print("prefix", report.strip())
        data = json.loads((proof / "cert.json").read_text())
        try:
            audit.check(path, report, MENU.encode(), data)
        except ValueError as e:
            assert "missing thm Bill.optimal" in str(e)
            print("audit rejected prefix", e)
        else:
            raise AssertionError("incomplete export accepted")
    finally:
        path.write_bytes(complete)
    assert run(MENU, TOP, 14)["reused"]
    print("best-order passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--work", type=Path, help="retain evidence in a new directory")
    args = parser.parse_args()
    if not __debug__:
        raise SystemExit("tests require assertions")
    if args.work:
        args.work.mkdir()
        exercise(args.project, args.work)
    else:
        with tempfile.TemporaryDirectory() as folder:
            exercise(args.project, Path(folder))
