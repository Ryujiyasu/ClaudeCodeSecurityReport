# STF Fund Form Answers -- Scope of Work Page

---

## What do you plan to implement with the support from Sovereign Tech Fund? (max 900 words)

The proposed work hardens the hyde-argo-plat cryptographic infrastructure stack across six objectives, each with concrete deliverables. Every objective directly improves the security, resilience, or accessibility of the stack for downstream applications and the broader open-source ecosystem.


**Objective 1: hyde Multi-Backend TEE Support (Months 1-4)**

Currently, hyde only supports TPM 2.0 — limiting it to desktop/server Linux environments. This objective extends hyde to the full hardware security landscape:

- **Intel TDX backend:** Enables hyde encryption inside Confidential VMs. Developers deploying to cloud environments (Azure, GCP, AWS) can use hardware-rooted encryption without requiring physical TPM access. Deliverables: `hyde-tdx` crate, attestation quote verification, integration tests against TDX emulator.
- **AMD SEV-SNP backend:** Provides the same capability for AMD-based cloud infrastructure. Deliverables: `hyde-sev` crate, SNP attestation report parsing, cross-backend compatibility tests.
- **Apple Secure Enclave backend:** Brings hyde to macOS and iOS devices, covering the large Apple developer ecosystem. Deliverables: `hyde-enclave` crate, Keychain Services integration, biometric (Touch ID/Face ID) key release.
- **ARM TrustZone backend:** Enables hyde on mobile and embedded/IoT devices. Deliverables: `hyde-trustzone` crate, OP-TEE integration, testing on Raspberry Pi 4 and Android reference hardware.
- **Unified attestation API:** A common `hyde::attest()` interface that returns a platform-independent attestation report regardless of backend. This is critical for applications that need to verify data provenance across heterogeneous hardware.
- **Cross-backend test suite:** CI/CD pipeline testing all backends against a shared conformance test suite, ensuring consistent behavior.

*Security/resilience impact:* Eliminates the single-platform dependency. If a vulnerability is found in one TEE implementation, applications can fall back to another backend without code changes.


**Objective 2: hyde Post-Quantum Cryptography Migration (Months 3-5)**

Quantum computers threaten all currently deployed public-key cryptography. This objective migrates hyde's key hierarchy to quantum-resistant algorithms:

- **Hybrid key encapsulation:** ML-KEM-768 (NIST FIPS 203) combined with X25519 for defense-in-depth. If either algorithm is broken, the other still protects.
- **PQC data key sealing:** Redesign the TPM sealing protocol to use ML-KEM for key transport between backends.
- **Backward compatibility:** Existing files encrypted with classical algorithms remain decryptable. New files use hybrid PQC by default.
- **Performance benchmarks:** Measure PQC overhead across all backends. Publish results for community review.

*Security/resilience impact:* Protects all downstream applications against "harvest now, decrypt later" attacks. Niobi's medical data, Plum's database contents, and prome's web content all inherit PQC protection automatically.


**Objective 3: hyde Shamir Secret Sharing Recovery (Months 4-6)**

Hardware-bound encryption creates a critical risk: if the TPM is destroyed, data is permanently lost. This objective implements social recovery:

- **Threshold scheme:** k-of-n Shamir secret sharing for the device Primary Key. For example, 3-of-5 trusted parties can reconstruct the key to migrate to new hardware.
- **Share distribution protocol:** Secure share delivery using each trustee's own hyde-protected channel.
- **Integration with Argon2id:** Existing passphrase recovery remains available. Shamir adds a complementary recovery path for organizational use cases.
- **Security analysis:** Formal documentation of the recovery threat model, including share compromise scenarios.

*Security/resilience impact:* Prevents catastrophic data loss from hardware failure — a critical adoption barrier for organizations considering hyde for production use.


**Objective 4: argo Production ZKP Circuits (Months 3-7)**

argo's ZKP logic is currently implemented at the application level (validated in Niobi). This objective moves it into argo-native, auditable circuits:

- **Groth16/PLONK circuits:** Implement production-grade SNARK circuits using the arkworks backend. Deliverables: `argo-circuits` crate with pre-built circuit templates for common proofs (range proofs, set membership, format validation).
- **Pedersen commitment scheme:** Cryptographic witness binding so proofs cannot be replayed or forged.
- **Verifier library:** Standalone `argo-verify` crate that allows any third party to verify proofs without trusting the prover's software. Critical for regulatory acceptance.
- **Proof composition API:** Combine multiple proofs into a single verification (e.g., "this person is human AND eligible AND the data is well-formed"). Reduces verification overhead for complex applications.
- **Benchmarks:** Proof generation and verification time across different circuit sizes. Gas-equivalent cost analysis for comparison with on-chain ZKP systems.

*Security/resilience impact:* Moves ZKP logic from application-specific code into a reusable, auditable library. Reduces the risk of proof-system bugs in downstream applications.


**Objective 5: plat MKFHE Hardening & API Stabilization (Months 4-7)**

plat is functional (53 tests passing) but needs hardening for production use:

- **Chen-Mukherjee 2017 optimizations:** Improve key-switching efficiency, reducing per-operation overhead by an estimated 30-40%.
- **CUDA acceleration:** GPU-accelerated NTT (Number Theoretic Transform) and polynomial operations. Current benchmark: 11 minutes for 13,000-patient workload on CPU, 48 seconds with CUDA. Goal: make CUDA the default for server deployments.
- **API stabilization:** Semantic versioning (1.0.0 release), comprehensive documentation, migration guide from tfhe-rs.
- **Cross-crate integration:** `plat::encrypt()` natively accepts `hyde::SealedData`, eliminating boilerplate for the common hyde→plat pipeline.
- **Comparative benchmarks:** Published benchmarks against OpenFHE, Lattigo, and TFHE-rs on standardized workloads.

*Security/resilience impact:* API stability gives downstream projects (Niobi, future community projects) a reliable foundation. CUDA acceleration makes MKFHE practical for real-world workloads beyond research.


**Objective 6: Ecosystem Integration & Security Audit Preparation (Months 6-9)**

- **End-to-end integration tests:** Full pipeline tests: hyde-encrypt → argo-prove → plat-compute → verify → decrypt. Ensures the three layers work together correctly across version updates.
- **Threat model documentation:** Formal threat model for the complete stack, covering side-channel attacks, key compromise scenarios, and trust assumptions.
- **API documentation:** Comprehensive docs for all public APIs across hyde, argo, and plat. Developer guides with worked examples.
- **Security audit preparation:** Structured codebase documentation, architecture decision records, and test coverage reports — everything an external auditor (Trail of Bits, NCC Group) needs to begin a professional audit efficiently.
- **Community engagement:** Reference architectures, tutorials, and example applications to lower the adoption barrier.

*Security/resilience impact:* Directly prepares the stack for external security audit. The threat model and documentation reduce audit cost and increase audit quality.

---

## How many hours do you estimate for these activities?

1200

---

## Estimate the cost of the work described in your application in numbers only (EUR).

100000

---

## In how many months will you perform the activities?

9

---

## Who would be most qualified to implement this work/receive the support and why? (max 300 words)

**Ryuji Yasukochi** — sole author and maintainer of hyde, argo, and plat — is the most qualified person to implement this work, for the following reasons:

**Deep domain expertise across all three layers:**
Ryuji designed and implemented the complete stack from first principles. hyde's TPM 2.0 integration, argo's 4-layer validation architecture, and plat's MKFHE engine (the world's first Rust implementation) were all built by him. No other developer has comparable context across TEE abstraction, zero-knowledge proofs, and homomorphic encryption in the Rust ecosystem.

**Proven implementation track record:**
- Published 8 crates on crates.io (hyde-tee, hyde-core, hyde-tpm, hyde-macros, hyde-software, hyde-plat, plat-core, plat-mkfhe)
- Built Niobi, a working privacy-preserving organ transplant matching system integrating all three layers, with 53 tests passing
- Replaced an external FHE dependency (tfhe-rs) with a from-scratch Rust MKFHE implementation to ensure memory safety and licensing consistency
- All projects include CI/CD pipelines and automated testing

**Recognized technical talent:**
- Graduate of Japan's IPA Mitou Program — an elite technology talent identification program with less than 4% acceptance rate, administered by Japan's Information-technology Promotion Agency
- CTO of M2Labo Inc.
- Published security researcher: conducted a security audit of modified Claude Code builds, identifying a trojan distribution with 1,239+ downloads (March 2026)

**Academic grounding in cryptography:**
plat's MKFHE implementation is based on peer-reviewed research (Lopez-Alt et al. STOC 2012, Chen-Mukherjee 2017, Kim-Park-Tibouchi 2024). Ryuji has the mathematical background to implement, optimize, and maintain these algorithms correctly — a critical requirement for cryptographic infrastructure.

**Organizational capacity:**
As CTO of M2Labo, Ryuji can sign contracts, manage invoicing, and deliver milestone-based reports. M2Labo is a registered Japanese corporation with existing experience managing funded development projects.

The proposed work is a natural continuation of Ryuji's existing efforts, transforming volunteer-maintained infrastructure into professionally sustained open-source cryptographic foundations.
