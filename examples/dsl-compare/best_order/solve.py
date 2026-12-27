"""Propose a compact schedule. Only the exported proof can certify it."""
from collections import Counter
from fractions import Fraction

from .tariff import price, require


def best(rows, n):
    # An affine price has a minimum at one of the two remaining endpoints.
    return min((a*q+b, q) for l, h, a, b in rows if h >= n for q in (max(l, n), h))


def singles(rows):
    """Suffix minima [lo, hi, slope, offset, size]. Size 0 means buy n."""
    out = []
    for l, h, a, b in reversed(rows):
        later = best(rows, h+1) if h < rows[-1][1] else None
        if a < 0:
            cost, q = best(rows, l)
            out.append([l, h, 0, cost, q])
            continue
        # The current piece wins ties, including a whole flat interval.
        cut = h
        if later and a*h+b > later[0]:
            cut = (later[0]-b)//a if a else l-1
            out.append([max(l, cut+1), h, 0, *later])
        if l <= cut:
            out.append([l, cut, a, b, 0])
    return list(reversed(out))


def prefix(rows, H, N):
    # For equal costs prefer less surplus, then fewer orders.
    dp = [(0, 0, 0, ())]
    prices = [None] + [price(rows, q) for q in range(1, H+1)]
    for n in range(1, N+1):
        dp.append(min((prices[q]+cost, q+total, k+1, tuple(sorted((*xs, q))))
                      for q in range(1, H+1)
                      for cost, total, k, xs in [dp[max(n-q, 0)]]))
    return dp


def propose(rows, U):
    # Nonincreasing unit rates suggest that a single order suffices.
    if all(b >= 0 for _, _, _, b in rows) and all(
            price(rows, l)*(l-1) <= price(rows, l-1)*l for l, *_ in rows[1:]):
        return dict(mode="linear")

    m = min((Fraction(a*q+b, q), q)
            for l, h, a, b in rows for q in (l, h))[1]
    c = price(rows, m)

    def strict(H):
        # Test P(m) + P(q-m) < P(q) at the endpoints of each overlap.
        for l, h, a, b in rows:
            for x, y, d, e in rows:
                lo, hi = max(l, x+m, H+1), min(h, y+m)
                if lo <= hi and any(c+d*(q-m)+e >= a*q+b for q in (lo, hi)):
                    return False
        return True

    H = max(m, rows[-1][0]-1)
    while H <= min(U, 128) and not strict(H):
        H += 1
    require(H <= min(U, 128) and (m+H)*H <= 6000, "order cutoff outside search budget")
    dp = prefix(rows, H, 8*H+m)
    s = max((n+1 for n in range(len(dp)-m)
             if (dp[n][0]+c, dp[n][1]+m) != dp[n+m][:2]), default=0)
    require(s+m+H <= len(dp) and (s+m+H)*H <= 6000, "no short period found")
    table = [[cost, sorted(Counter(xs).items())] for cost, _, _, xs in dp[:s+m]]
    return dict(mode="period", m=m, H=H, c=c, s=s, table=table)


def quote(data, n):
    require(0 <= n <= data["U"], "demand outside 0..U")
    d, rows = data["solution"], data["pieces"]
    positive = max(1, n)
    l, h, a, b, fixed = next(r for r in data["singles"] if r[0] <= positive <= r[1])
    single_cost, one = a*positive+b, fixed or positive
    require((single_cost, one) == best(rows, positive), "wrong single-order schedule")
    counts = Counter()
    if not n:
        cost = 0
    elif d["mode"] == "linear":
        cost = single_cost
        counts[one] = 1
    else:
        m, s = d["m"], d["s"]
        k = max(0, n-s)//m
        base, bag = d["table"][n-k*m]
        counts.update(dict(bag))
        counts[m] += k
        cost = k*d["c"] + base
    basket = [[q, k] for q, k in sorted(counts.items()) if k]
    supply = sum(q*k for q, k in basket)
    require(supply >= n and cost == sum(price(rows, q)*k for q, k in basket),
            "invalid witness")
    return dict(demand=n, basket=basket, supplied=supply, surplus=supply-n,
                cents=cost, best_single_cents=single_cost, best_single_size=one)
