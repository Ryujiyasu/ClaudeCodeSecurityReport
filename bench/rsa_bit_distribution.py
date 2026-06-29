"""
RSA Ciphertext Bit Distribution Analysis

Goal: Encrypt 100,000 random plaintexts with RSA-64bit,
      measure bit-position-wise 0/1 ratio in ciphertexts.
      If perfectly random, each bit position should be ~50%.
      Any deviation could leak information about the secret key.
"""

import random
import math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from collections import Counter

# --- RSA Key Generation (small, for experimentation) ---

def is_prime(n, k=20):
    """Miller-Rabin primality test."""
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
    """Generate a random prime of specified bit length."""
    while True:
        p = random.getrandbits(bits) | (1 << (bits - 1)) | 1
        if is_prime(p):
            return p

def gen_rsa_keypair(bits):
    """Generate RSA keypair with given modulus bit size."""
    half = bits // 2
    p = gen_prime(half)
    q = gen_prime(half)
    while p == q:
        q = gen_prime(half)
    n = p * q
    phi = (p - 1) * (q - 1)
    e = 65537
    d = pow(e, -1, phi)
    return {
        'n': n, 'e': e, 'd': d,
        'p': p, 'q': q,
        'bits': n.bit_length()
    }

def rsa_encrypt(m, e, n):
    """Textbook RSA encryption: c = m^e mod n"""
    return pow(m, e, n)

# --- Experiment ---

def run_experiment(key_bits, num_samples=100_000):
    print(f"\n{'='*60}")
    print(f"RSA-{key_bits} Bit Distribution Analysis")
    print(f"{'='*60}")

    # Generate key
    key = gen_rsa_keypair(key_bits)
    n, e, d = key['n'], key['e'], key['d']
    actual_bits = key['bits']
    print(f"n = {hex(n)}")
    print(f"n bit length = {actual_bits}")
    print(f"p = {hex(key['p'])}")
    print(f"q = {hex(key['q'])}")
    print(f"Samples: {num_samples:,}")

    # Encrypt random plaintexts
    bit_counts = np.zeros(actual_bits, dtype=np.int64)  # count of 1s at each position

    for i in range(num_samples):
        # Random plaintext in [2, n-1]
        m = random.randrange(2, n)
        c = rsa_encrypt(m, e, n)

        # Count bits
        for bit_pos in range(actual_bits):
            if c & (1 << bit_pos):
                bit_counts[bit_pos] += 1

    # Calculate ratios
    ratios = bit_counts / num_samples  # ratio of 1s at each position

    # Statistics
    deviations = ratios - 0.5
    max_dev_idx = np.argmax(np.abs(deviations))
    max_dev = deviations[max_dev_idx]

    # Expected deviation for truly random: std = sqrt(0.25/N)
    expected_std = math.sqrt(0.25 / num_samples)

    print(f"\n--- Results ---")
    print(f"Expected std for random (N={num_samples:,}): {expected_std:.6f}")
    print(f"Max deviation from 0.5: bit[{max_dev_idx}] = {ratios[max_dev_idx]:.6f} (dev={max_dev:+.6f})")
    print(f"Mean ratio: {ratios.mean():.6f}")
    print(f"Std of ratios: {ratios.std():.6f}")

    # Count how many bits exceed 3-sigma
    sigma_3 = 3 * expected_std
    outliers = np.where(np.abs(deviations) > sigma_3)[0]
    print(f"Bits exceeding 3-sigma ({sigma_3:.6f}): {len(outliers)} / {actual_bits}")
    if len(outliers) > 0:
        print(f"  Outlier positions: {outliers.tolist()}")
        for pos in outliers:
            print(f"    bit[{pos}]: ratio={ratios[pos]:.6f}, dev={deviations[pos]:+.6f}, "
                  f"z={deviations[pos]/expected_std:.2f}σ")

    # MSB analysis (most likely to show bias due to mod n)
    print(f"\n--- MSB region (top 8 bits) ---")
    for pos in range(actual_bits - 1, max(actual_bits - 9, -1), -1):
        z = deviations[pos] / expected_std
        marker = " ***" if abs(z) > 3 else ""
        print(f"  bit[{pos}]: ratio={ratios[pos]:.6f} (z={z:+.2f}σ){marker}")

    # LSB analysis
    print(f"\n--- LSB region (bottom 8 bits) ---")
    for pos in range(min(8, actual_bits)):
        z = deviations[pos] / expected_std
        marker = " ***" if abs(z) > 3 else ""
        print(f"  bit[{pos}]: ratio={ratios[pos]:.6f} (z={z:+.2f}σ){marker}")

    # Plot
    fig, axes = plt.subplots(3, 1, figsize=(14, 12))

    # Full distribution
    axes[0].bar(range(actual_bits), ratios, width=1.0, color='steelblue', alpha=0.7)
    axes[0].axhline(y=0.5, color='red', linestyle='--', linewidth=1)
    axes[0].axhline(y=0.5 + sigma_3, color='orange', linestyle=':', linewidth=1, label=f'3σ = {sigma_3:.4f}')
    axes[0].axhline(y=0.5 - sigma_3, color='orange', linestyle=':', linewidth=1)
    axes[0].set_xlabel('Bit Position')
    axes[0].set_ylabel('Ratio of 1s')
    axes[0].set_title(f'RSA-{key_bits} Ciphertext Bit Distribution (N={num_samples:,})')
    axes[0].legend()

    # Deviation from 0.5
    colors = ['red' if abs(d) > sigma_3 else 'steelblue' for d in deviations]
    axes[1].bar(range(actual_bits), deviations, width=1.0, color=colors, alpha=0.7)
    axes[1].axhline(y=0, color='black', linewidth=0.5)
    axes[1].axhline(y=sigma_3, color='orange', linestyle=':', linewidth=1, label='3σ')
    axes[1].axhline(y=-sigma_3, color='orange', linestyle=':', linewidth=1)
    axes[1].set_xlabel('Bit Position')
    axes[1].set_ylabel('Deviation from 0.5')
    axes[1].set_title('Deviation from ideal 0.5 (red = exceeds 3σ)')
    axes[1].legend()

    # Z-scores
    z_scores = deviations / expected_std
    colors_z = ['red' if abs(z) > 3 else 'steelblue' for z in z_scores]
    axes[2].bar(range(actual_bits), z_scores, width=1.0, color=colors_z, alpha=0.7)
    axes[2].axhline(y=3, color='orange', linestyle=':', linewidth=1, label='±3σ')
    axes[2].axhline(y=-3, color='orange', linestyle=':', linewidth=1)
    axes[2].axhline(y=0, color='black', linewidth=0.5)
    axes[2].set_xlabel('Bit Position')
    axes[2].set_ylabel('Z-score (σ)')
    axes[2].set_title('Z-scores per bit position')
    axes[2].legend()

    plt.tight_layout()
    plt.savefig(f'/data/veil/bench/rsa_{key_bits}_bit_distribution.png', dpi=150)
    print(f"\nPlot saved: /data/veil/bench/rsa_{key_bits}_bit_distribution.png")

    return ratios, deviations, key

# --- Run ---
if __name__ == '__main__':
    # Start small, scale up
    for bits in [64, 256]:
        run_experiment(bits, num_samples=100_000)

    print("\n\n=== CONCLUSION ===")
    print("If MSB shows consistent bias across key sizes,")
    print("it's a structural property of RSA mod n (not noise).")
    print("If bias disappears at larger key sizes, it's a small-key artifact.")
