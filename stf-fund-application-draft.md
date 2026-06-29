# STF Fund Application Draft

> Apply at: https://apply.sovereigntechfund.de/
> Language: English or German
> Rolling deadline, no fixed cutoff
> Timeline: ~6 months from submission to contract

---

## Project Name

**hyde-argo-plat: Open Cryptographic Infrastructure for Data Sovereignty**

## Project Summary

hyde, argo, and plat form a three-layer open-source cryptographic infrastructure stack -- all Rust, all MIT-licensed -- that solves the fundamental problem of the digital age: **how to share data for computation without surrendering control of it.**

| Layer | Crate | Role | One-liner |
|-------|-------|------|-----------|
| **Protect** | hyde | Hardware-rooted encryption via TPM 2.0 | "Copied files are useless" |
| **Prove** | argo | Zero-knowledge proofs | "Prove facts without revealing data" |
| **Compute** | plat | Multi-Key Fully Homomorphic Encryption | "Compute on encrypted data; each person keeps their own key" |

These are not three separate tools -- they are three layers of one architecture. Data enters encrypted (hyde), its properties are proven without exposure (argo), and computations run on it while it remains encrypted (plat). No central key authority. No cloud dependency. Keys belong to individuals, not institutions.

This infrastructure is already powering real applications: a privacy-preserving organ transplant matching system (Niobi), a host-unreadable database (Plum), and an encrypted web delivery layer (prome). The STF Fund proposal seeks to harden the infrastructure layer so these downstream applications -- and others built by the community -- can rely on production-grade foundations.

## The Problem

Data protection has three states. Two are solved:
- **At rest** -- BitLocker, LUKS, FileVault
- **In transit** -- TLS

The third -- **data in use** -- remains unsolved. Once decrypted for processing, data can be copied, exfiltrated, or surveilled. The $4B+ Data Loss Prevention (DLP) industry tries to "prevent copying," but this is architecturally doomed. hyde inverts the model: **copies are harmless** because decryption requires the original hardware.

But protection alone is insufficient. Real-world systems need to *prove things about* protected data (is this patient eligible?) and *compute across* protected datasets from different parties (which donor matches which recipient?) -- all without decryption. This is why hyde needs argo and plat: together they close the full lifecycle.

## Technology Description

### hyde -- Protect (TEE Abstraction Layer)

- **Key hierarchy:** One Primary Key per device in TPM NV memory; per-file Data Keys sealed under it; AES-256-GCM with post-use zeroization
- **PCR policy binding:** Platform integrity via PCR 0 + 7
- **Recovery:** Argon2id passphrase recovery (Shamir secret sharing planned)
- **Modular backends:** `hyde-tpm` (production), `hyde-software` (dev), planned: Intel TDX, AMD SEV, Secure Enclave, ARM TrustZone
- **Developer API:** `#[hyde::protect]` proc macro for zero-friction adoption
- **Status:** Phase 1 complete. 15 integration tests, CI/CD with swtpm, `hyde v0.1.0` on crates.io

### argo -- Prove (Zero-Knowledge Proof Engine)

- **Architecture:** Workspace with `argo` (public API) and `argo-core` (proof primitives)
- **4-layer input validation:** Layer 0 (IoT+TPM hardware attestation) → Layer 1 (ZKP format proof at encryption time) → Layer 2 (FHE computation) → Layer 3 (ZKP computation proof)
- **Design philosophy:** "Trust only what humans cannot alter: physics and mathematics." Acknowledges the oracle problem and bridges digital-physical gap via hyde's TPM + IoT at Layer 0
- **Production target:** Groth16/PLONK circuits with Pedersen commitments
- **Status:** Core types and API defined. Application-level ZKP logic proven in Niobi (see below)

### plat -- Compute (Multi-Key FHE Engine)

- **World's first Rust MKFHE implementation** (1,775 lines). Standard FHE requires a shared key, defeating privacy. MKFHE (Lopez-Alt et al., STOC 2012) allows computation across ciphertexts encrypted under *different* keys -- each individual keeps their own
- **Competitive landscape:** OpenFHE (C++, Threshold only), Lattigo (Go, no MKFHE), TFHE-rs/Zama (Rust, no MKFHE). plat is the only Rust MKFHE
- **Performance:** 50.91ms/pair at production parameters (N=8192); full 13,000-patient waitlist scored in 11 minutes (48s with CUDA)
- **Implementation path:** Phase 1 = Threshold FHE (done), Phase 2 = full MKFHE (Chen-Mukherjee 2017, Kim-Park-Tibouchi 2024)
- **Status:** 53 tests passing. tfhe-rs dependency fully replaced with plat-mkfhe

## Downstream Applications (Proving the Infrastructure Works)

The infrastructure is not theoretical. Three applications already build on hyde-argo-plat:

### Niobi -- Privacy-Preserving Organ Transplant Matching

**Problem:** Hospitals cannot share patient data due to privacy law. Without shared data, combinatorial optimization for organ matching is impossible. Quantum computing alone cannot help -- if data cannot be gathered, there is nothing to compute.

**Solution using all three layers:**
1. **hyde** encrypts patient/donor data, TPM-bound to the individual's device (not the hospital)
2. **argo** proves "Donor X and Recipient Y are medically compatible" as a ZKP -- emits only a ScoreBucket (Incompatible/Low/Medium/High), never the exact score, blood type, MELD score, or identity
3. **plat** computes weighted composite scores (35% MELD + 25% GRWR + 25% ischemia + 15% waiting) homomorphically across ciphertexts under different keys
4. Quantum annealing (QUBO) optimizes multi-organ allocation across all encrypted waitlists

**Status:** All 53 tests passing. Submitted to NEDO Quantum Challenge Q-2 (deliverable June 2026, 40M JPY prize, currently 0 competing teams).

### Plum (pb) -- Host-Unreadable Database

**Problem:** Cloud databases require the hosting provider to have read access. Even with encryption at rest, the DB engine must decrypt to query.

**Solution:** Plum combines hyde (TEE-bound encryption) with encrypted Postgres, creating a database where the host literally cannot read the stored data. Queries execute inside the TEE; results leave encrypted.

**Repository:** gitlab.com/Ryujiyasu/plum

### prome -- Encrypted Web Delivery

**Problem:** Web content is delivered in plaintext HTML -- scrapable by bots, AI crawlers, and surveillance infrastructure. The web has no native content protection layer.

**Solution:** prome delivers HTML encrypted via hyde, decryptable only by verified humans (via the `human` ZKP identity layer). Combined with argo proofs of humanity, it creates a web where content is readable by humans but opaque to machines.

**Repository:** gitlab.com/Ryujiyasu/prome

### The Ecosystem Map

```
                    ┌─────────────────────────────────────┐
                    │     Applications (downstream)       │
                    │                                     │
                    │  Niobi    Plum     prome    oxi     │
                    │  (organ)  (blind   (encrypted (doc  │
                    │           DB)      web)      suite) │
                    └──────────────┬──────────────────────┘
                                   │ depends on
                    ┌──────────────▼──────────────────────┐
                    │  Infrastructure (this proposal)     │
                    │                                     │
                    │  hyde ──→ argo ──→ plat             │
                    │  Protect   Prove    Compute         │
                    │  (TEE)     (ZKP)    (MKFHE)         │
                    └─────────────────────────────────────┘
```

**This proposal funds the infrastructure layer.** Strengthening hyde-argo-plat makes all downstream applications more robust, secure, and production-ready.

## Proposed Activities

### 1. hyde: Multi-Backend TEE Support (Months 1-4) -- EUR 25,000

Extend hyde beyond TPM 2.0 to cover the full hardware security landscape:
- **Intel TDX** backend for confidential VM workloads
- **AMD SEV-SNP** backend for cloud-native encrypted computing
- **Apple Secure Enclave** backend for macOS/iOS ecosystem
- **ARM TrustZone** backend for mobile and embedded devices
- Unified attestation API across all backends
- Cross-backend integration test suite

### 2. hyde: Post-Quantum Cryptography Migration (Months 3-5) -- EUR 15,000

- Hybrid PQC key encapsulation (ML-KEM-768 + X25519)
- NIST-approved PQC algorithms for data key sealing
- Backward compatibility with existing encrypted files
- Performance benchmarking across all backends
- (Note: Niobi already uses ML-KEM-768 via plat -- this activity brings hyde itself to PQC parity)

### 3. hyde: Shamir Secret Sharing Recovery (Months 4-6) -- EUR 10,000

- Threshold-based key recovery (k-of-n shares)
- Social recovery protocol for lost/damaged hardware
- Integration with existing Argon2id passphrase recovery
- Security analysis and documentation

### 4. argo: Production ZKP Circuits (Months 3-7) -- EUR 20,000

- Migrate from application-level proof logic to argo-native Groth16/PLONK circuits
- Pedersen commitment scheme for witness binding
- Verifier library for independent proof verification
- Proof composition API: combine multiple proofs (e.g., "eligible AND compatible AND human")
- Benchmark suite and gas-equivalent cost analysis

### 5. plat: MKFHE Hardening & API Stabilization (Months 4-7) -- EUR 20,000

- Implement Chen-Mukherjee 2017 optimizations for key-switching efficiency
- CUDA acceleration layer (currently 48s vs 11min for 13K-patient workload)
- Formal API stabilization and semantic versioning
- Cross-crate integration: `plat::encrypt` accepts `hyde::SealedData` natively
- Comprehensive benchmarks vs OpenFHE/Lattigo/TFHE-rs

### 6. Ecosystem Integration & Security Audit Prep (Months 6-9) -- EUR 10,000

- End-to-end integration test suite across hyde→argo→plat pipeline
- Threat model documentation for the full stack
- API documentation and developer guides for each crate
- Preparation materials for external security audit
- Community engagement: examples, tutorials, reference architectures

## Total Budget: EUR 100,000

| Activity | Crate | Budget | Timeline |
|----------|-------|--------|----------|
| Multi-Backend TEE Support | hyde | EUR 25,000 | Months 1-4 |
| Post-Quantum Cryptography | hyde | EUR 15,000 | Months 3-5 |
| Shamir Secret Sharing Recovery | hyde | EUR 10,000 | Months 4-6 |
| Production ZKP Circuits | argo | EUR 20,000 | Months 3-7 |
| MKFHE Hardening & API Stabilization | plat | EUR 20,000 | Months 4-7 |
| Ecosystem Integration & Audit Prep | all | EUR 10,000 | Months 6-9 |
| **Total** | | **EUR 100,000** | **9 months** |

## Evaluation Criteria Alignment

### Prevalence

hyde-argo-plat is **base-layer cryptographic infrastructure** designed to be embedded in other technologies. Any Rust application needing hardware-rooted encryption, zero-knowledge proofs, or homomorphic computation can depend on these crates. Five downstream applications already exist:

| Application | Uses | Domain |
|-------------|------|--------|
| Niobi | hyde + argo + plat | Medical/organ matching |
| Plum | hyde | Databases |
| prome | hyde + argo | Web delivery |
| oxi | hyde | Document processing |
| human | argo | Identity/proof of humanity |

No existing OSS project provides this combination. Developers currently face: proprietary DLP (Microsoft Purview), C++ FHE (OpenFHE), or building custom TPM integrations from scratch. hyde-argo-plat offers a unified, Rust-native, MIT-licensed alternative.

### Relevance

| Sector | How hyde-argo-plat applies |
|--------|---------------------------|
| **Healthcare** | Niobi: organ transplant matching on encrypted patient data (GDPR/HIPAA compliant by design) |
| **Government** | Phase 1 architecture: citizens own data via hyde, government sees only FHE aggregates via plat |
| **Energy/Climate** | Scope 3 carbon accounting: companies share emissions data for computation without revealing proprietary figures |
| **Journalism** | prome: source documents bound to journalist's hardware, unreadable even with server access |
| **Finance** | AML: cross-institutional transaction analysis via MKFHE without sharing customer records |

### Vulnerability

- **Unique capability gap:** No existing OSS combines TEE + ZKP + MKFHE in a unified Rust stack
- **Solo maintainer:** Ryuji Yasukochi maintains all three crates without corporate backing. Classic "critical digital infrastructure sustained by volunteer effort"
- **Cryptographic maintenance burden:** CVE response, algorithm transitions (PQC), side-channel mitigations -- these require sustained funding that volunteer effort cannot guarantee
- **Strategic importance:** As the only Rust MKFHE implementation, plat's abandonment would leave the ecosystem without a viable alternative for years

### Public Interest

- **Data sovereignty:** Individuals control their own encryption keys -- no cloud provider, government, or institution holds them
- **Post-quantum readiness:** Proactive PQC migration before quantum threats materialize
- **Regulatory enablement:** Hardware-level "data protection by design" for GDPR, HIPAA, and emerging AI regulation
- **Open alternative:** MIT-licensed stack replacing proprietary DLP ($4B+ market), removing vendor lock-in
- **Life-saving potential:** Niobi demonstrates that this infrastructure can directly improve organ transplant outcomes -- a problem where data silos literally cost lives

### Expertise

- **Ryuji Yasukochi** -- CTO of M2Labo Inc.
- **IPA Mitou Program graduate** -- Japan's elite technology talent identification program (<4% acceptance rate), administered by Japan's Information-technology Promotion Agency
- **Published security researcher:** Conducted security audit of modified Claude Code builds, identified trojan distribution with 1,239+ downloads (2026-03-31)
- **Cryptographic systems author:** plat (world's first Rust MKFHE), hyde (TEE abstraction), argo (ZKP engine), plus downstream applications
- **Active crates.io publisher** with production-quality Rust code and CI/CD pipelines
- **Current grant portfolio:** IPA Mitou Advanced (oxi, under review), NLnet Commons Fund (oxi+hyde, under review), NEDO Quantum Challenge Q-2 (Niobi, deliverable June 2026)

## Licensing

- **All code:** MIT License (OSI-approved)
- **All documentation:** CC-BY-4.0

## Existing Funding

| Program | Scope | Status | Overlap with this proposal |
|---------|-------|--------|---------------------------|
| NLnet Commons Fund | oxi + hyde document integration | Under review (results ~July 2026) | None -- NLnet funds the application layer (oxi), this proposal funds infrastructure |
| IPA Mitou Advanced | oxi document suite | Under review (results ~May 2026) | None -- Mitou funds oxi, not hyde/argo/plat |
| NEDO Q-2 | Niobi organ matching | Deliverable June 2026 | None -- NEDO funds the application (Niobi), this proposal funds the underlying infrastructure |

**The distinction is clear:** other funding targets *applications built on* the infrastructure. This proposal targets *the infrastructure itself* -- making hyde, argo, and plat robust enough that any developer can build on them with confidence.

## Links

- hyde: https://gitlab.com/Ryujiyasu/hyde | https://crates.io/crates/hyde-tee
- argo: https://gitlab.com/Ryujiyasu/argo
- plat: https://gitlab.com/Ryujiyasu/plat
- Niobi: https://github.com/Ryujiyasu/niobi
- Plum: https://gitlab.com/Ryujiyasu/plum
- prome: https://gitlab.com/Ryujiyasu/prome

---

## Notes for Form Submission

- Submit in **English**
- The online form at apply.sovereigntechfund.de may have specific field lengths/formats -- adapt sections above to fit
- Do NOT send supplementary materials via email
- After submission, expect ~10 weeks for initial screening, then scoping phase with a programme manager
- The ecosystem diagram and application table are strong visual elements -- include them if the form allows free-text formatting
