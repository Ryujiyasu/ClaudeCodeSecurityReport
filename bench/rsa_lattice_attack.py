"""
RSA Lattice Attack (Coppersmith / LLL)

Goal: Factor n = p*q using lattice basis reduction.

Approach 1: Direct Coppersmith small roots
  If we know part of p (e.g., high bits), we can find the rest via LLL.
  This models the "probabilistic narrowing" scenario:
  what if we've already narrowed p to a range?

Approach 2: Boneh-Durfee (small d attack)
  If d < n^0.292, lattice methods recover d.
  Not directly applicable here but illustrates lattice power.

Approach 3: Partial information + LLL
  Given: n, and a guess that p is in [p0, p0 + delta]
  Use Coppersmith to find exact p.
  The question: how large can delta be?

We start with Approach 1 — the most relevant to the "halving game" idea.
"""

import random
import math
import time
from fpylll import IntegerMatrix, LLL, BKZ

# --- RSA helpers ---

def is_prime(n, k=20):
    if n < 2: return False
    if n < 4: return True
    if n % 2 == 0: return False
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(k):
        a = random.randrange(2, n - 1)
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True

def gen_prime(bits):
    while True:
        p = random.getrandbits(bits) | (1 << (bits - 1)) | 1
        if is_prime(p):
            return p

def gen_rsa(bits):
    half = bits // 2
    p = gen_prime(half)
    q = gen_prime(half)
    while p == q:
        q = gen_prime(half)
    n = p * q
    return n, p, q


# =======================================================================
# Coppersmith's method for small roots of polynomials mod n
# =======================================================================

def coppersmith_univariate(f_coeffs, n, X, beta=1.0, m=None, t=None):
    """
    Find small roots of f(x) = 0 mod b, where b divides n and b >= n^beta.

    f_coeffs: list of coefficients [a0, a1, ..., ad] for f(x) = a0 + a1*x + ... + ad*x^d
    n: modulus
    X: upper bound on root (|x0| < X)
    beta: b >= n^beta
    m: lattice parameter (determines dimension)
    t: lattice parameter

    Returns list of small roots found.
    """
    d = len(f_coeffs) - 1  # degree

    if m is None:
        m = max(1, int(math.ceil(beta**2 / (d * 0.01 + 0.001))))
        m = min(m, 8)  # cap for performance
    if t is None:
        t = max(0, int(math.floor(d * m * (1.0/beta - 1.0))))
        t = min(t, 3)  # cap

    # Build the lattice basis for Howgrave-Graham's method
    # Polynomials: x^i * f(x)^j * n^(m-j) for appropriate i, j
    dim = d * m + max(0, t)
    if dim < 2:
        dim = 2

    # Construct shifted polynomials
    shifts = []

    # g_{i,j}(x) = x^i * f(x)^j * N^{m-j}  for j = 0..m-1, i = 0..d-1
    for j in range(m):
        for i in range(d):
            # x^i * f(x)^j * N^(m-j)
            poly = polynomial_multiply_scalar([0]*i + [1], 1)  # x^i
            fj = polynomial_power(f_coeffs, j, n)  # f(x)^j mod n (but keep coefficients)
            poly = polynomial_multiply(poly, fj)
            poly = polynomial_multiply_scalar(poly, pow(n, m - j))
            shifts.append(poly)

    # h_{i,j}(x) = x^i * f(x)^m  for i = 0..t-1
    for i in range(t):
        poly = polynomial_multiply_scalar([0]*i + [1], 1)
        fm = polynomial_power(f_coeffs, m, n)
        poly = polynomial_multiply(poly, fm)
        shifts.append(poly)

    # Actual dimension
    dim = len(shifts)
    if dim < 2:
        return []

    # Determine max degree
    max_deg = max(len(s) for s in shifts)

    # Build lattice matrix
    # Each row is a polynomial evaluated with x -> X*x
    # Coefficient of x^k gets multiplied by X^k
    B = IntegerMatrix(dim, max_deg)
    for i, poly in enumerate(shifts):
        for k, coeff in enumerate(poly):
            B[i, k] = int(coeff * (X ** k))

    # LLL reduce
    start = time.time()
    B = LLL.reduction(B)
    lll_time = time.time() - start

    # Extract short vectors and find roots
    roots = set()
    for i in range(min(dim, 3)):  # check first few short vectors
        # Reconstruct polynomial from lattice vector
        poly = []
        for k in range(max_deg):
            if X ** k != 0:
                poly.append(int(B[i, k]) // (X ** k) if X ** k != 0 else 0)
            else:
                poly.append(0)

        # Find integer roots of this polynomial
        for root in find_integer_roots(poly, X):
            if root != 0:
                roots.add(root)

    return list(roots), lll_time, dim


def polynomial_multiply(a, b):
    """Multiply two polynomials represented as coefficient lists."""
    if not a or not b:
        return [0]
    result = [0] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        for j, bj in enumerate(b):
            result[i + j] += ai * bj
    return result

def polynomial_multiply_scalar(poly, scalar):
    return [c * scalar for c in poly]

def polynomial_power(poly, exp, mod=None):
    """Compute poly^exp."""
    if exp == 0:
        return [1]
    result = [1]
    base = poly[:]
    while exp > 0:
        if exp % 2 == 1:
            result = polynomial_multiply(result, base)
        base = polynomial_multiply(base, base)
        exp //= 2
    return result

def find_integer_roots(poly, bound):
    """Find integer roots of polynomial within [-bound, bound]."""
    roots = []
    # For small bounds, just try all values
    if bound <= 10000:
        for x in range(-bound, bound + 1):
            val = sum(c * x**i for i, c in enumerate(poly))
            if val == 0:
                roots.append(x)
    else:
        # Try some heuristic values
        for x in [0, 1, -1, 2, -2]:
            val = sum(c * x**i for i, c in enumerate(poly))
            if val == 0:
                roots.append(x)
    return roots


# =======================================================================
# Experiment: Partial knowledge of p
# =======================================================================

def partial_p_attack(n_bits=64):
    """
    Scenario: We know the high bits of p, can we find the rest?
    This models: "what if statistical narrowing gave us partial information?"

    Coppersmith's theorem: if we know p up to n^(1/4) uncertainty,
    we can find the exact p in polynomial time.

    Test: gradually reveal more bits of p, measure when LLL succeeds.
    """
    print(f"\n{'='*60}")
    print(f"RSA-{n_bits}: Partial Knowledge of p — Lattice Attack")
    print(f"{'='*60}")

    n, p, q = gen_rsa(n_bits)
    p_bits = p.bit_length()

    print(f"n = {hex(n)} ({n.bit_length()} bits)")
    print(f"p = {hex(p)} ({p_bits} bits)")
    print(f"q = {hex(q)} ({q.bit_length()} bits)")
    print(f"n^(1/4) ≈ {int(n**0.25)} ({int(math.log2(n**0.25))} bits)")
    print(f"Coppersmith bound: unknown part must be < n^(1/4) ≈ {int(math.log2(n**0.25))} bits")

    print(f"\n--- Sweeping known bits of p ---")
    print(f"{'Known bits':>12} {'Unknown':>10} {'X (bound)':>15} {'Method':>10} {'Result':>10} {'Time':>8}")

    for known_bits in range(0, p_bits + 1, max(1, p_bits // 12)):
        if known_bits >= p_bits:
            known_bits = p_bits

        unknown_bits = p_bits - known_bits
        if unknown_bits == 0:
            print(f"{known_bits:>12} {unknown_bits:>10} {'—':>15} {'trivial':>10} {'p known':>10} {'0ms':>8}")
            continue

        # Mask: keep top known_bits of p, zero out the rest
        if known_bits > 0:
            mask = ((1 << known_bits) - 1) << unknown_bits
            p_high = p & mask  # known high bits
        else:
            p_high = 0

        X = 1 << unknown_bits  # bound on unknown part
        delta = p - p_high  # true unknown part (what we're looking for)

        # f(x) = p_high + x, and we want f(x) ≡ 0 mod p
        # Since p | n, this is equivalent to: gcd(f(x), n) = p
        # Coppersmith: find x such that p_high + x ≡ 0 mod p, with |x| < X

        # Simple approach: f(x) = p_high + x, find small root mod n
        # This works when X < n^(1/degree * beta) approximately

        # For factoring: f(x) = p_high + x, degree 1, beta = 0.5 (since p ≈ sqrt(n))
        # Bound: X < n^(beta^2/degree) = n^(0.25) for degree 1

        n_quarter_bits = int(math.log2(n ** 0.25)) if n > 1 else 0

        if unknown_bits > n_quarter_bits + 2:
            # Too many unknown bits for Coppersmith
            print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'skip':>10} {'too large':>10} {'—':>8}")
            continue

        # Try direct GCD approach first (simpler, works for small cases)
        start = time.time()

        # Method: brute force for very small unknown parts
        if unknown_bits <= 20:
            found = False
            for x in range(X):
                candidate = p_high + x
                if candidate > 1 and n % candidate == 0:
                    elapsed = time.time() - start
                    print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'brute':>10} {'FOUND p':>10} {elapsed*1000:>7.1f}ms")
                    found = True
                    break
            if not found:
                elapsed = time.time() - start
                print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'brute':>10} {'FAILED':>10} {elapsed*1000:>7.1f}ms")
        else:
            # Try LLL-based approach
            # Construct lattice for f(x) = p_high + x mod p
            f_coeffs = [p_high, 1]  # f(x) = p_high + x

            try:
                roots, lll_time, dim = coppersmith_univariate(
                    f_coeffs, n, X, beta=0.5, m=4, t=1
                )
                if delta in roots or any(n % (p_high + r) == 0 for r in roots if p_high + r > 1):
                    print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'LLL':>10} {'FOUND p':>10} {lll_time*1000:>7.1f}ms")
                else:
                    print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'LLL':>10} {'no root':>10} {lll_time*1000:>7.1f}ms")
            except Exception as e:
                print(f"{known_bits:>12} {unknown_bits:>10} {X:>15} {'LLL':>10} {str(e)[:10]:>10} {'—':>8}")

    # --- Key insight ---
    print(f"\n--- Key Insight ---")
    print(f"Coppersmith bound for RSA-{n_bits}:")
    print(f"  p has {p_bits} bits")
    print(f"  Need to know all but {n_quarter_bits} bits ({n_quarter_bits} bits unknown)")
    print(f"  That means {p_bits - n_quarter_bits} of {p_bits} bits must be known ({(p_bits - n_quarter_bits)/p_bits*100:.0f}%)")
    print(f"")
    print(f"For RSA-2048:")
    print(f"  p has ~1024 bits")
    print(f"  Coppersmith needs ~512 bits unknown (n^0.25 ≈ 2^512)")
    print(f"  So knowing ~512 of 1024 bits of p (50%) is enough!")
    print(f"  But our statistical experiments couldn't extract even 1 bit.")


if __name__ == '__main__':
    partial_p_attack(64)
    partial_p_attack(128)

    print("\n\n=== CONCLUSION ===")
    print("The gap between 'statistical observation' and 'lattice attack' is clear:")
    print("")
    print("Statistical methods:  0 bits of p recovered (today's experiments)")
    print("Coppersmith needs:    ~50% of p's bits known")
    print("Brute force needs:    100% of p's bits unknown (2^512 for RSA-2048)")
    print("")
    print("The 'halving game + lattice' hybrid would need a way to")
    print("statistically recover ~50% of p's bits. Our experiments show")
    print("that ciphertext statistics leak exactly 0 bits of p.")
    print("")
    print("RSA's security rests on this gap being uncrossable.")
