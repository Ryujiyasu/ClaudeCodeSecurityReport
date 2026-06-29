"""
RSA Wrap Boundary Analysis (Chosen Plaintext)

Idea: If we can choose plaintexts, we can probe where mod n "wraps".
      m^e mod n behaves differently near wrap boundaries.
      By sweeping m and watching c, can we detect wrap points?

Method:
  - Choose sequential plaintexts m, m+1, m+2, ...
  - Compute c = m^e mod n for each
  - When m^e crosses a multiple of n, c "wraps" (drops from near n to near 0)
  - These wrap points reveal information about n^(1/e) boundaries
  - The SPACING between wraps is related to n / m^(e-1)

We look for:
  1. Can we detect wrap events from (m, c) pairs alone?
  2. Does wrap spacing leak information beyond what n reveals?
  3. Can we estimate e-th root boundaries (related to factoring)?
"""

import random
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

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


def detect_wraps_sequential(key, start_m, count):
    """
    Encrypt sequential plaintexts and detect wrap events.
    A "wrap" is when c(m+1) < c(m) by a large amount,
    suggesting m^e mod n crossed a multiple of n.
    """
    n, e = key['n'], key['e']
    results = []
    prev_c = None

    for i in range(count):
        m = start_m + i
        if m >= n:
            break
        c = pow(m, e, n)
        delta_c = None
        if prev_c is not None:
            delta_c = c - prev_c
        results.append({
            'm': m,
            'c': c,
            'delta_c': delta_c,
        })
        prev_c = c

    return results


def analyze_delta_patterns(results, n):
    """Analyze the delta_c pattern for wrap detection."""
    deltas = [r['delta_c'] for r in results if r['delta_c'] is not None]
    ms = [r['m'] for r in results if r['delta_c'] is not None]

    deltas = np.array(deltas, dtype=np.float64)
    ms = np.array(ms, dtype=np.float64)

    # Wraps are large negative jumps in c
    # When m^e crosses k*n, c drops by ~n
    threshold = -n * 0.5  # wrap if delta < -n/2
    wrap_indices = np.where(deltas < threshold)[0]

    return ms, deltas, wrap_indices


def run_experiment(key_bits=32, num_sweeps=3):
    """
    Use small RSA for tractability.
    RSA-32 means n ~ 2^32, m^e ~ 2^(32*65537) which is huge.
    But for small e=3, m^e is manageable to reason about.
    """
    print(f"\n{'='*60}")
    print(f"RSA-{key_bits} Wrap Boundary Analysis")
    print(f"{'='*60}")

    # Use e=3 for small RSA to make wraps observable
    # With e=65537, wrap spacing is astronomically small
    half = key_bits // 2
    while True:
        p = gen_prime(half)
        q = gen_prime(half)
        if p == q:
            continue
        n = p * q
        phi = (p - 1) * (q - 1)
        if math.gcd(3, phi) == 1:
            e = 3
            d = pow(e, -1, phi)
            break

    key = {'n': n, 'e': e, 'd': d, 'p': p, 'q': q, 'bits': n.bit_length()}
    print(f"n = {n} ({hex(n)})")
    print(f"e = {e}")
    print(f"p = {p}, q = {q}")
    print(f"n^(1/3) = {n**(1/3):.2f}")
    print(f"Wraps occur near multiples of n^(1/3) = {n**(1/3):.2f}")

    # For e=3: c = m^3 mod n
    # Wraps happen when m^3 crosses k*n
    # First wrap at m ≈ n^(1/3)
    # Spacing between wraps: ~n^(1/3) / (3*k^(2/3)) for the k-th wrap

    cube_root_n = int(n ** (1/3))
    print(f"Integer cube root of n: ~{cube_root_n}")

    # Sweep around the first wrap boundary
    sweep_radius = max(cube_root_n // 10, 100)
    sweep_center = cube_root_n
    sweep_count = min(sweep_radius * 2, 10000)

    print(f"\nSweep: m in [{sweep_center - sweep_radius}, {sweep_center + sweep_radius}]")
    print(f"  Points: {sweep_count}")

    results = detect_wraps_sequential(key, sweep_center - sweep_radius, sweep_count)
    ms, deltas, wrap_indices = analyze_delta_patterns(results, n)

    print(f"\n--- Wrap Detection ---")
    print(f"Total delta measurements: {len(deltas)}")
    print(f"Detected wraps (delta < -n/2): {len(wrap_indices)}")

    if len(wrap_indices) > 0:
        wrap_ms = ms[wrap_indices]
        print(f"Wrap positions (m values): {wrap_ms.tolist()}")
        print(f"True n^(1/3): {n**(1/3):.6f}")

        # Can we estimate n^(1/3) from wrap positions?
        if len(wrap_ms) >= 1:
            # First wrap should be near n^(1/3)
            estimated_cbrt = wrap_ms[0]
            true_cbrt = n ** (1/3)
            error = abs(estimated_cbrt - true_cbrt)
            print(f"\nEstimated n^(1/3) from first wrap: {estimated_cbrt:.0f}")
            print(f"True n^(1/3):                      {true_cbrt:.6f}")
            print(f"Error:                             {error:.6f}")

        if len(wrap_ms) >= 2:
            spacings = np.diff(wrap_ms)
            print(f"Wrap spacings: {spacings.tolist()}")
            print(f"Mean spacing: {spacings.mean():.2f}")

    # --- Additional: sweep multiple regions to find wrap pattern ---
    print(f"\n--- Multi-region sweep ---")
    all_wrap_ms = []
    for k in range(1, 6):
        # k-th wrap is near (k*n)^(1/3)
        expected_m = int((k * n) ** (1/3))
        radius = max(expected_m // 20, 50)
        count = min(radius * 2, 5000)
        res = detect_wraps_sequential(key, expected_m - radius, count)
        ms_k, deltas_k, wraps_k = analyze_delta_patterns(res, n)
        if len(wraps_k) > 0:
            wrap_m = ms_k[wraps_k[0]]
            expected = (k * n) ** (1/3)
            error = abs(wrap_m - expected)
            print(f"  k={k}: wrap at m={wrap_m:.0f}, expected (k*n)^(1/3)={expected:.2f}, error={error:.2f}")
            all_wrap_ms.append(wrap_m)
        else:
            print(f"  k={k}: no wrap found near m={expected_m}")

    # --- Can we recover n from wrap positions alone? ---
    if len(all_wrap_ms) >= 2:
        print(f"\n--- Recovering n from wrap positions ---")
        # If wrap at m_k means m_k^3 ≈ k*n, then n ≈ m_k^3 / k
        for i, m_w in enumerate(all_wrap_ms):
            k = i + 1
            estimated_n = int(m_w) ** 3 // k
            error_pct = abs(estimated_n - n) / n * 100
            print(f"  k={k}: m={m_w:.0f}, estimated n = {estimated_n}, "
                  f"true n = {n}, error = {error_pct:.4f}%")

    # --- Plot ---
    fig, axes = plt.subplots(3, 1, figsize=(14, 12))

    # c vs m
    cs = [r['c'] for r in results]
    plot_ms = [r['m'] for r in results]
    axes[0].scatter(plot_ms, cs, s=0.5, alpha=0.5, color='steelblue')
    axes[0].set_xlabel('m (plaintext)')
    axes[0].set_ylabel('c (ciphertext)')
    axes[0].set_title(f'RSA-{key_bits} (e={e}): c = m^{e} mod n')
    if len(wrap_indices) > 0:
        for wi in wrap_indices:
            axes[0].axvline(x=ms[wi], color='red', alpha=0.5, linewidth=0.5)

    # delta_c vs m
    axes[1].scatter(ms, deltas, s=0.5, alpha=0.5, color='steelblue')
    axes[1].axhline(y=0, color='black', linewidth=0.5)
    axes[1].axhline(y=-n*0.5, color='red', linestyle=':', label='wrap threshold (-n/2)')
    axes[1].set_xlabel('m')
    axes[1].set_ylabel('Δc = c(m) - c(m-1)')
    axes[1].set_title('Delta between consecutive ciphertexts')
    axes[1].legend()

    # Normalized c/n vs m/n^(1/3)
    cs_norm = np.array(cs, dtype=np.float64) / n
    ms_norm = np.array(plot_ms, dtype=np.float64) / (n ** (1.0/e))
    axes[2].scatter(ms_norm, cs_norm, s=0.5, alpha=0.5, color='steelblue')
    axes[2].set_xlabel('m / n^(1/e)')
    axes[2].set_ylabel('c / n')
    axes[2].set_title('Normalized view: c/n vs m/n^(1/e)')

    plt.suptitle(f'RSA-{key_bits} (e={e}) Wrap Boundary Analysis', fontsize=14)
    plt.tight_layout()
    plt.savefig(f'/data/veil/bench/rsa_{key_bits}_wrap_boundary.png', dpi=150)
    print(f"\nPlot saved: /data/veil/bench/rsa_{key_bits}_wrap_boundary.png")


if __name__ == '__main__':
    # RSA-32 with e=3: wraps are at m ≈ n^(1/3) ≈ 1000-range, very observable
    run_experiment(32)

    # RSA-64 with e=3: wraps at m ≈ n^(1/3) ≈ 10^6-range
    run_experiment(64)

    print("\n\n=== KEY QUESTION ===")
    print("Can wrap positions reveal information BEYOND n (which is public)?")
    print("n is already known. n^(1/3) is trivially computable from n.")
    print("If wraps only reveal n^(1/e) — no new information.")
    print("If wrap FINE STRUCTURE reveals p or q — that's a real leak.")
