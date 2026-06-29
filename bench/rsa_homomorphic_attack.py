"""
RSA Multiplicative Homomorphism Attack

RSA is multiplicatively homomorphic:
  E(m1) * E(m2) mod n = E(m1 * m2 mod n)

This means relationships between plaintexts are preserved in ciphertexts.

Attack angles:
  1. Dictionary attack: build table of known (m, c) pairs,
     use homomorphism to extend coverage
  2. Parity oracle simulation: can we determine if m is even/odd
     from c alone using the homomorphic property?
  3. Halving game: given cx, compute cx * E(2^-1)^e mod n
     = E(m/2 mod n). Does the distribution differ based on m's parity?
"""

import random
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from collections import defaultdict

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

def gen_rsa_keypair(bits):
    half = bits // 2
    p = gen_prime(half)
    q = gen_prime(half)
    while p == q:
        q = gen_prime(half)
    n = p * q
    phi = (p - 1) * (q - 1)
    e = 65537
    d = pow(e, -1, phi)
    return {'n': n, 'e': e, 'd': d, 'p': p, 'q': q, 'bits': n.bit_length()}


# =======================================================================
# Attack 1: Halving Game via Homomorphism
# =======================================================================
def halving_game(key, num_trials=10000):
    """
    The halving game:
    Given unknown c = m^e mod n, can we determine if m is even or odd?

    Method:
      - Compute c' = c * (2^e)^(-1) mod n = E(m * 2^(-1) mod n)
      - If m is even: m/2 is an integer, c' = E(m/2), result in [0, n/2)
      - If m is odd:  m * 2^(-1) mod n = (m + n) / 2 (since n is odd),
                       result in [n/2, n) typically
      - But we can't decrypt c' to see the value...
      - HOWEVER: we can use another homomorphic step to probe.

    Better method:
      - Compute c_2 = c * 2^e mod n = E(2m mod n)
      - If 2m < n:  E(2m) — no wrap
      - If 2m >= n: E(2m - n) — wrap occurred
      - The CIPHERTEXT ITSELF doesn't tell us which case...
      - BUT: if we have a chosen-plaintext oracle, we can build a
        statistical distinguisher.

    Actual test:
      For each trial, choose random m, compute c = m^e mod n.
      Compute c_doubled = c * pow(2, e, n) % n  (= E(2m mod n))
      Compare c_doubled against E(2m) computed directly.
      They MUST be equal (homomorphism is exact).
      The question is: can any STATISTICAL property of c_doubled
      distinguish even m from odd m?
    """
    n, e = key['n'], key['e']
    two_e = pow(2, e, n)  # 2^e mod n

    # Collect c_doubled values, separated by m parity
    c_doubled_even = []
    c_doubled_odd = []

    for _ in range(num_trials):
        m = random.randrange(2, n)
        c = pow(m, e, n)
        c_doubled = (c * two_e) % n  # E(2m mod n)

        if m % 2 == 0:
            c_doubled_even.append(c_doubled)
        else:
            c_doubled_odd.append(c_doubled)

    return c_doubled_even, c_doubled_odd


def analyze_parity_distinguisher(c_even, c_odd, n, key_bits):
    """
    Statistical tests to distinguish c_doubled for even vs odd plaintexts.
    """
    print(f"\n--- Parity Distinguisher Analysis (RSA-{key_bits}) ---")
    print(f"Samples: {len(c_even)} even, {len(c_odd)} odd")

    even = np.array(c_even, dtype=np.float64)
    odd = np.array(c_odd, dtype=np.float64)

    # Test 1: Mean value
    mean_even = even.mean() / n
    mean_odd = odd.mean() / n
    print(f"\nTest 1: Mean c_doubled / n")
    print(f"  Even m: {mean_even:.6f}")
    print(f"  Odd m:  {mean_odd:.6f}")
    print(f"  Diff:   {abs(mean_even - mean_odd):.6f}")

    # Test 2: Fraction above n/2
    frac_above_even = np.sum(even > n/2) / len(even)
    frac_above_odd = np.sum(odd > n/2) / len(odd)
    print(f"\nTest 2: Fraction of c_doubled > n/2")
    print(f"  Even m: {frac_above_even:.6f}")
    print(f"  Odd m:  {frac_above_odd:.6f}")
    print(f"  Diff:   {abs(frac_above_even - frac_above_odd):.6f}")

    # Test 3: MSB distribution
    msb_even = np.array([int(c).bit_length() for c in c_even])
    msb_odd = np.array([int(c).bit_length() for c in c_odd])
    print(f"\nTest 3: Mean bit length of c_doubled")
    print(f"  Even m: {msb_even.mean():.4f}")
    print(f"  Odd m:  {msb_odd.mean():.4f}")

    # Test 4: Low bits of c_doubled
    low_bits_even = np.array([int(c) & 0xFF for c in c_even])
    low_bits_odd = np.array([int(c) & 0xFF for c in c_odd])
    print(f"\nTest 4: Mean of low 8 bits")
    print(f"  Even m: {low_bits_even.mean():.4f}")
    print(f"  Odd m:  {low_bits_odd.mean():.4f}")

    return even, odd


# =======================================================================
# Attack 2: Meet-in-the-middle via Homomorphism
# =======================================================================
def meet_in_middle(key, dict_size=1000, num_targets=100):
    """
    Build dictionary of known (m, c) pairs.
    Use homomorphism to crack unknown ciphertexts.

    If we know E(m1) and E(m2), we know E(m1*m2 mod n).
    So a dictionary of K entries covers K^2 products.

    For target cx = E(mx):
      For each known (mi, ci):
        Compute cx * ci^(-1) mod n = E(mx * mi^(-1) mod n)
        Check if this is in our dictionary.
        If E(mx * mi^(-1)) = cj = E(mj), then mx = mi * mj mod n.
    """
    n, e = key['n'], key['e']

    print(f"\n--- Meet-in-the-Middle Attack ---")
    print(f"Dictionary size: {dict_size}")
    print(f"Target ciphertexts: {num_targets}")
    print(f"Effective coverage: {dict_size}^2 = {dict_size**2:,} products")

    # Build dictionary: small plaintexts for efficiency
    dictionary = {}  # c -> m
    dict_ms = list(range(2, dict_size + 2))
    for m in dict_ms:
        c = pow(m, e, n)
        dictionary[c] = m

    # Generate targets from products of dictionary entries
    # (so we know they're crackable — this measures the method, not luck)
    crackable_targets = []
    for _ in range(num_targets):
        m1 = random.choice(dict_ms)
        m2 = random.choice(dict_ms)
        mx = (m1 * m2) % n
        cx = pow(mx, e, n)
        crackable_targets.append((mx, cx, m1, m2))

    # Also generate random targets (probably not crackable)
    random_targets = []
    for _ in range(num_targets):
        mx = random.randrange(2, n)
        cx = pow(mx, e, n)
        random_targets.append((mx, cx))

    # Attack crackable targets
    cracked = 0
    for mx, cx, true_m1, true_m2 in crackable_targets:
        for ci, mi in list(dictionary.items())[:dict_size]:
            # cx / ci mod n
            ci_inv = pow(ci, -1, n)
            ratio = (cx * ci_inv) % n
            if ratio in dictionary:
                mj = dictionary[ratio]
                recovered = (mi * mj) % n
                if recovered == mx:
                    cracked += 1
                    break

    print(f"\nCrackable targets (products of dict entries):")
    print(f"  Cracked: {cracked} / {num_targets} ({cracked/num_targets*100:.1f}%)")

    # Attack random targets
    cracked_random = 0
    for mx, cx in random_targets:
        for ci, mi in list(dictionary.items())[:dict_size]:
            ci_inv = pow(ci, -1, n)
            ratio = (cx * ci_inv) % n
            if ratio in dictionary:
                mj = dictionary[ratio]
                recovered = (mi * mj) % n
                if recovered == mx:
                    cracked_random += 1
                    break

    print(f"\nRandom targets:")
    print(f"  Cracked: {cracked_random} / {num_targets} ({cracked_random/num_targets*100:.1f}%)")
    prob = dict_size**2 / n
    print(f"  Expected (dict^2/n): {prob*100:.6f}%")

    return cracked, cracked_random


# =======================================================================
# Attack 3: Ratio Accumulation — the "halving game"
# =======================================================================
def ratio_accumulation(key, num_known=10000):
    """
    Given many known (m, c) pairs:
    For an unknown cx, compute cx/ci mod n for all known ci.
    The DISTRIBUTION of these ratios might leak information about mx.

    Specifically: if mx has small factors in common with any known mi,
    mx/mi mod n might fall in a recognizable range.
    """
    n, e = key['n'], key['e']

    print(f"\n--- Ratio Accumulation ---")

    # Known pairs
    known = []
    for _ in range(num_known):
        m = random.randrange(2, n)
        c = pow(m, e, n)
        known.append((m, c))

    # Target
    mx = random.randrange(2, n)
    cx = pow(mx, e, n)

    # Compute ratios
    ratios_c = []  # cx/ci mod n (ciphertext domain)
    ratios_m = []  # mx/mi mod n (plaintext domain, for verification)

    for mi, ci in known:
        ci_inv = pow(ci, -1, n)
        ratio_c = (cx * ci_inv) % n
        mi_inv = pow(mi, -1, n)
        ratio_m = (mx * mi_inv) % n
        ratios_c.append(ratio_c)
        ratios_m.append(ratio_m)

    ratios_c = np.array(ratios_c, dtype=np.float64)
    ratios_m = np.array(ratios_m, dtype=np.float64)

    # Are ratios uniformly distributed in [0, n)?
    # If they cluster or show structure, there's a leak.
    print(f"Target: mx = {mx}")
    print(f"Ratio distribution (ciphertext domain):")
    print(f"  Mean/n: {ratios_c.mean()/n:.6f} (expected: 0.5)")
    print(f"  Std/n:  {ratios_c.std()/n:.6f} (expected: ~0.289)")

    # Check: do ratios in ciphertext domain equal E(ratio in plaintext domain)?
    # This MUST be true by homomorphism
    verified = 0
    for i in range(min(100, num_known)):
        expected_c = pow(int(ratios_m[i]), e, n)
        if expected_c == int(ratios_c[i]):
            verified += 1
    print(f"\nHomomorphism verification (first 100): {verified}/100 match")

    # The ratio distribution should be uniform — that's the whole point of RSA security
    # But let's check if there's any clustering near small values
    small_ratio_count = np.sum(ratios_m < n * 0.001) # ratios < 0.1% of n
    print(f"Ratios with mx/mi mod n < n/1000: {small_ratio_count} (expected: {num_known * 0.001:.0f})")

    return ratios_c, ratios_m


def run_all(key_bits=64):
    print(f"\n{'='*60}")
    print(f"RSA-{key_bits} Homomorphic Attack Analysis")
    print(f"{'='*60}")

    key = gen_rsa_keypair(key_bits)
    n = key['n']
    print(f"n = {hex(n)}")
    print(f"p = {hex(key['p'])}, q = {hex(key['q'])}")

    # Attack 1: Parity distinguisher
    c_even, c_odd = halving_game(key, num_trials=50000)
    even_arr, odd_arr = analyze_parity_distinguisher(c_even, c_odd, n, key_bits)

    # Plot parity
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    axes[0][0].hist(even_arr / n, bins=100, alpha=0.6, color='blue', label='even m', density=True)
    axes[0][0].hist(odd_arr / n, bins=100, alpha=0.6, color='red', label='odd m', density=True)
    axes[0][0].set_title('Distribution of E(2m mod n) / n')
    axes[0][0].set_xlabel('c_doubled / n')
    axes[0][0].legend()

    axes[0][1].hist(even_arr / n, bins=100, alpha=0.6, color='blue', density=True, cumulative=True, label='even m CDF')
    axes[0][1].hist(odd_arr / n, bins=100, alpha=0.6, color='red', density=True, cumulative=True, label='odd m CDF')
    axes[0][1].set_title('CDF of E(2m mod n) / n')
    axes[0][1].legend()

    # Attack 2: Meet-in-the-middle
    cracked, cracked_rand = meet_in_middle(key, dict_size=1000, num_targets=100)

    # Attack 3: Ratio accumulation
    ratios_c, ratios_m = ratio_accumulation(key, num_known=10000)

    axes[1][0].hist(ratios_c / n, bins=100, alpha=0.7, color='steelblue', density=True)
    axes[1][0].set_title('Ciphertext ratio distribution (cx/ci mod n)')
    axes[1][0].set_xlabel('ratio / n')
    axes[1][0].axhline(y=1.0, color='red', linestyle='--', label='uniform')
    axes[1][0].legend()

    axes[1][1].hist(ratios_m / n, bins=100, alpha=0.7, color='green', density=True)
    axes[1][1].set_title('Plaintext ratio distribution (mx/mi mod n)')
    axes[1][1].set_xlabel('ratio / n')
    axes[1][1].axhline(y=1.0, color='red', linestyle='--', label='uniform')
    axes[1][1].legend()

    plt.suptitle(f'RSA-{key_bits} Homomorphic Attack Analysis', fontsize=14)
    plt.tight_layout()
    plt.savefig(f'/data/veil/bench/rsa_{key_bits}_homomorphic.png', dpi=150)
    print(f"\nPlot saved: /data/veil/bench/rsa_{key_bits}_homomorphic.png")


if __name__ == '__main__':
    run_all(64)

    print("\n\n=== SUMMARY ===")
    print("1. Parity distinguisher: Can E(2m mod n) distinguish even/odd m?")
    print("2. Meet-in-middle: Can homomorphism extend a small dictionary?")
    print("3. Ratio accumulation: Do ciphertext ratios reveal plaintext structure?")
