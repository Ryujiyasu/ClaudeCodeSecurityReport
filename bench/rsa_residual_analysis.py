"""
RSA Ciphertext Residual Analysis

Previous finding: MSB bias exists but is explained by mod n ceiling effect.
This experiment: subtract the expected bias (from n alone), look at residuals.
If residuals correlate with p, q, or d — that's a real leak.

Method:
1. Generate expected bit distribution from n alone (uniform [0, n-1])
2. Generate actual bit distribution from RSA ciphertexts (m^e mod n)
3. Residual = actual - expected
4. Test if residuals correlate with secret key bits
5. Compare two different keys with same n-size to confirm
"""

import random
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# --- RSA Key Generation ---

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


def compute_expected_distribution(n, num_bits):
    """
    Expected bit distribution for uniform random in [0, n-1].
    This is what you'd see WITHOUT RSA — just random numbers mod n.
    """
    # Monte Carlo: sample uniform [0, n-1] and count bits
    samples = 200_000
    counts = np.zeros(num_bits, dtype=np.int64)
    for _ in range(samples):
        x = random.randrange(0, n)
        for pos in range(num_bits):
            if x & (1 << pos):
                counts[pos] += 1
    return counts / samples


def compute_rsa_distribution(key, num_samples):
    """Actual RSA ciphertext bit distribution."""
    n, e = key['n'], key['e']
    num_bits = key['bits']
    counts = np.zeros(num_bits, dtype=np.int64)
    for _ in range(num_samples):
        m = random.randrange(2, n)
        c = pow(m, e, n)
        for pos in range(num_bits):
            if c & (1 << pos):
                counts[pos] += 1
    return counts / num_samples


def key_bits_array(value, num_bits):
    """Extract bits of a value as numpy array."""
    return np.array([(value >> i) & 1 for i in range(num_bits)], dtype=np.float64)


def run_residual_experiment(key_bits=64, num_samples=100_000):
    print(f"\n{'='*60}")
    print(f"RSA-{key_bits} Residual Analysis")
    print(f"{'='*60}")

    # Generate TWO different keys of same size for comparison
    key1 = gen_rsa_keypair(key_bits)
    key2 = gen_rsa_keypair(key_bits)

    for label, key in [("Key A", key1), ("Key B", key2)]:
        n = key['n']
        num_bits = key['bits']
        print(f"\n--- {label} ---")
        print(f"n = {hex(n)}")
        print(f"p = {hex(key['p'])}, q = {hex(key['q'])}")

        # Step 1: Expected distribution (from n alone, no secret needed)
        print(f"Computing expected distribution (uniform mod n)...")
        expected = compute_expected_distribution(n, num_bits)

        # Step 2: Actual RSA ciphertext distribution
        print(f"Computing RSA ciphertext distribution ({num_samples:,} samples)...")
        actual = compute_rsa_distribution(key, num_samples)

        # Step 3: Residual
        residual = actual - expected
        expected_std = math.sqrt(0.25 / num_samples)

        print(f"\nResidual stats:")
        print(f"  Mean:  {residual.mean():.8f}")
        print(f"  Std:   {residual.std():.8f}")
        print(f"  Max:   {residual.max():.8f} at bit[{np.argmax(residual)}]")
        print(f"  Min:   {residual.min():.8f} at bit[{np.argmin(residual)}]")
        print(f"  Expected noise floor (1σ): {expected_std:.8f}")

        # Z-scores of residuals
        # Combined std from both sampling processes
        combined_std = math.sqrt(0.25/num_samples + 0.25/200_000)
        z_residual = residual / combined_std

        outliers = np.where(np.abs(z_residual) > 3)[0]
        print(f"  Residual outliers (>3σ): {len(outliers)} / {num_bits}")
        # Expected false positives at 3σ: ~0.27% = ~0.17 for 64 bits
        expected_false_pos = num_bits * 0.0027
        print(f"  Expected false positives: ~{expected_false_pos:.1f}")

        if len(outliers) > 0 and len(outliers) > expected_false_pos * 2:
            print(f"  *** SIGNIFICANT: more outliers than expected ***")
            for pos in outliers:
                print(f"    bit[{pos}]: residual={residual[pos]:.6f}, z={z_residual[pos]:+.2f}σ")
        else:
            print(f"  Within expected noise. No information leak detected.")

        # Step 4: Correlation with secret key bits
        p_bits = key_bits_array(key['p'], num_bits)
        q_bits = key_bits_array(key['q'], num_bits)
        d_bits = key_bits_array(key['d'], num_bits)

        # Pearson correlation between residuals and secret key bits
        corr_p = np.corrcoef(residual, p_bits)[0, 1] if residual.std() > 0 else 0
        corr_q = np.corrcoef(residual, q_bits)[0, 1] if residual.std() > 0 else 0
        corr_d = np.corrcoef(residual, d_bits)[0, 1] if residual.std() > 0 else 0

        print(f"\nCorrelation with secret key:")
        print(f"  residual vs p bits: r = {corr_p:+.6f}")
        print(f"  residual vs q bits: r = {corr_q:+.6f}")
        print(f"  residual vs d bits: r = {corr_d:+.6f}")

        # Is correlation significant? For N=64, r > 0.25 is ~p<0.05
        sig_threshold = 2.0 / math.sqrt(num_bits)  # rough 2σ significance
        for name, corr in [("p", corr_p), ("q", corr_q), ("d", corr_d)]:
            if abs(corr) > sig_threshold:
                print(f"  *** {name}: correlation {corr:+.4f} exceeds threshold {sig_threshold:.4f} ***")

        key[f'residual'] = residual
        key[f'z_residual'] = z_residual
        key[f'expected'] = expected
        key[f'actual'] = actual

    # --- Plot comparison ---
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))

    for idx, (label, key) in enumerate([("Key A", key1), ("Key B", key2)]):
        num_bits = key['bits']
        combined_std = math.sqrt(0.25/num_samples + 0.25/200_000)

        # Residual
        ax = axes[0][idx]
        colors = ['red' if abs(z) > 3 else 'steelblue' for z in key['z_residual']]
        ax.bar(range(num_bits), key['residual'], width=1.0, color=colors, alpha=0.7)
        ax.axhline(y=0, color='black', linewidth=0.5)
        ax.axhline(y=3*combined_std, color='orange', linestyle=':', label='3σ')
        ax.axhline(y=-3*combined_std, color='orange', linestyle=':')
        ax.set_title(f'{label}: Residual (actual RSA - expected uniform mod n)')
        ax.set_xlabel('Bit Position')
        ax.set_ylabel('Residual')
        ax.legend()

        # Z-scores
        ax = axes[1][idx]
        colors = ['red' if abs(z) > 3 else 'steelblue' for z in key['z_residual']]
        ax.bar(range(num_bits), key['z_residual'], width=1.0, color=colors, alpha=0.7)
        ax.axhline(y=3, color='orange', linestyle=':', label='±3σ')
        ax.axhline(y=-3, color='orange', linestyle=':')
        ax.axhline(y=0, color='black', linewidth=0.5)
        ax.set_title(f'{label}: Residual Z-scores')
        ax.set_xlabel('Bit Position')
        ax.set_ylabel('Z-score')
        ax.legend()

    plt.suptitle(f'RSA-{key_bits} Residual Analysis: Does RSA add bias beyond mod n?', fontsize=14)
    plt.tight_layout()
    plt.savefig(f'/data/veil/bench/rsa_{key_bits}_residual.png', dpi=150)
    print(f"\nPlot saved: /data/veil/bench/rsa_{key_bits}_residual.png")


if __name__ == '__main__':
    run_residual_experiment(64, num_samples=100_000)
    run_residual_experiment(256, num_samples=100_000)

    print("\n\n=== INTERPRETATION ===")
    print("If residuals are within noise floor:")
    print("  → RSA ciphertext distribution = uniform mod n")
    print("  → m^e mod n does NOT add bias beyond the mod n ceiling effect")
    print("  → No secret key information leaks through bit distribution")
    print("")
    print("If residuals show significant correlation with p/q/d:")
    print("  → RSA has a statistical weakness worth investigating further")
