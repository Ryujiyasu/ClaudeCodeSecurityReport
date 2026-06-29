# STF Fund Form Answers -- Project Description Page

Copy-paste each answer into the corresponding field.

---

## Project title

hyde-argo-plat: Open Cryptographic Infrastructure for Data Sovereignty

---

## Describe your project in a sentence. (max 100 words)

hyde-argo-plat is a three-layer Rust cryptographic infrastructure stack — hyde (hardware-rooted encryption via TPM), argo (zero-knowledge proofs), and plat (the world's first Rust Multi-Key Fully Homomorphic Encryption engine) — that enables applications to protect, prove facts about, and compute on sensitive data without ever decrypting it. All MIT-licensed, all on crates.io, already powering a privacy-preserving organ transplant matching system, a host-unreadable database, and an encrypted web delivery layer.

---

## Describe your project more in-depth. Why is it critical? (max 300 words)

Data protection has three states: at rest (solved by BitLocker/LUKS), in transit (solved by TLS), and in use — still unsolved. Once data is decrypted for processing, it can be copied, exfiltrated, or surveilled. The $4B+ Data Loss Prevention industry tries to prevent copying, but this approach is architecturally doomed.

hyde-argo-plat takes a fundamentally different approach:

**hyde (Protect):** Binds data to a specific device and person via TPM 2.0. Copied files are useless — decryption requires the original hardware. Key hierarchy uses AES-256-GCM with per-file Data Keys sealed under a device Primary Key. Post-use zeroization ensures keys never linger in memory.

**argo (Prove):** Zero-knowledge proof engine that proves facts about encrypted data without revealing it. A 4-layer validation architecture bridges the digital-physical gap: hardware attestation (Layer 0), format proofs at encryption time (Layer 1), FHE computation (Layer 2), and computation proofs (Layer 3).

**plat (Compute):** Multi-Key FHE engine implementing Lopez-Alt et al. (STOC 2012). Unlike standard FHE which requires a shared key (defeating privacy), MKFHE allows computation across ciphertexts encrypted under different keys — each individual keeps their own. No existing Rust library offers this capability. Performance: 50.91ms/pair at production parameters.

These three layers form a complete lifecycle: data enters encrypted (hyde), its properties are proven without exposure (argo), and computations run while it remains encrypted (plat). No central key authority. No cloud dependency.

This is critical because the open-source ecosystem currently lacks production-grade infrastructure for "data in use" protection. Developers must choose between proprietary solutions (Microsoft Purview), C++ libraries (OpenFHE), or building custom TPM integrations. hyde-argo-plat provides a unified, Rust-native, MIT-licensed foundation that any application can build on.

---

## Link to project repository

https://gitlab.com/Ryujiyasu/hyde

---

## Link to project website

https://crates.io/crates/hyde-tee

---

## Provide a brief overview over your project's own, most important, dependencies. (max 300 words)

hyde-argo-plat is designed with minimal, carefully chosen dependencies to reduce supply-chain risk:

**hyde dependencies:**
- `tss-esapi` — Rust bindings for the TPM 2.0 Software Stack (TSS). This is the primary interface to TPM hardware, maintained by the Trusted Computing Group ecosystem. Essential and irreplaceable.
- `aes-gcm` / `aead` — From the RustCrypto project. Provides AES-256-GCM authenticated encryption. Well-audited, widely used across the Rust ecosystem.
- `argon2` — From RustCrypto. Password-based key derivation for passphrase recovery. OWASP-recommended algorithm.
- `zeroize` — Secure memory wiping. Critical for cryptographic implementations to prevent key material from lingering in memory.

**argo dependencies:**
- Minimal at this stage. Core proof types are self-contained. Production ZKP circuits will depend on `ark-groth16` / `ark-plonk` from the arkworks ecosystem — the most mature Rust ZKP library suite.

**plat dependencies:**
- `num-bigint` / `num-traits` — Arbitrary-precision arithmetic for lattice-based cryptography. Fundamental mathematical building blocks.
- `rand` / `rand_chacha` — Cryptographically secure random number generation. Standard across Rust cryptographic projects.
- `rayon` — Data parallelism for FHE operations. Enables multi-core utilization during homomorphic computation.

**Shared across the stack:**
- `serde` — Serialization framework for encrypted data interchange between layers.
- `tokio` — Async runtime for network-facing components.

All dependencies are well-maintained, widely-used Rust crates with active security response processes. The stack deliberately avoids C/C++ FFI bindings (plat replaced its tfhe-rs dependency entirely) to maintain Rust's memory safety guarantees throughout. No dependency on cloud services or proprietary APIs.

---

## Provide a brief overview of projects that depend on your technology. (max 300 words)

Five downstream applications currently depend on hyde-argo-plat infrastructure:

**Niobi — Privacy-Preserving Organ Transplant Matching**
Uses all three layers. hyde encrypts patient/donor data TPM-bound to individuals (not hospitals). argo proves medical compatibility as a zero-knowledge proof — emitting only a score bucket (Low/Medium/High), never the actual blood type, MELD score, or identity. plat computes weighted matching scores homomorphically across ciphertexts under different keys. Currently submitted to Japan's NEDO Quantum Challenge with 53 tests passing.
Repository: github.com/Ryujiyasu/niobi

**Plum (pb) — Host-Unreadable Database**
Combines hyde's TEE-bound encryption with Postgres, creating a database where the hosting provider literally cannot read stored data. Queries execute inside the TEE; results leave encrypted. Enables truly sovereign cloud database deployment.
Repository: gitlab.com/Ryujiyasu/plum

**prome — Encrypted Web Delivery**
Delivers HTML encrypted via hyde, decryptable only by verified humans (via argo proofs of humanity). Creates a web where content is readable by people but opaque to bots, AI crawlers, and surveillance infrastructure. Addresses the growing crisis of automated web scraping.
Repository: gitlab.com/Ryujiyasu/prome

**oxi — Open-Source Document Suite**
Office-compatible document suite where files are inherently hardware-protected via hyde. Documents are readable only by authorized persons on authorized devices. Currently under review at NLnet Commons Fund and IPA Mitou Advanced.

**human — Proof of Humanity**
Uses argo to prove a user is human via biometric noise patterns, without revealing biometric data itself. A ZKP-based alternative to CAPTCHAs and centralized identity providers.
Repository: gitlab.com/Ryujiyasu/human

These five applications span healthcare, databases, web infrastructure, document processing, and identity — demonstrating that hyde-argo-plat serves as genuine base-layer infrastructure, not a single-purpose tool.

---

## Which target groups does your project address (who are its users?) and how would they benefit from the activities proposed? (max 300 words)

**Primary: Developers building privacy-preserving systems**
Software engineers who need hardware-rooted encryption, zero-knowledge proofs, or homomorphic computation in Rust applications. Currently they must use C++ libraries (OpenFHE), proprietary solutions (Microsoft Purview), or build custom TPM integrations from scratch. hyde-argo-plat provides a unified, idiomatic Rust API with `cargo add hyde-tee argo plat`. The proposed activities — multi-backend TEE support, production ZKP circuits, and MKFHE API stabilization — directly lower the barrier to building sovereign data systems.

**Secondary: Organizations handling sensitive cross-party data**
Healthcare institutions needing to share patient data for research without violating GDPR/HIPAA. Financial institutions performing cross-bank AML analysis without exposing customer records. Supply chain partners computing Scope 3 emissions without revealing proprietary data. Government agencies aggregating citizen data for policy while citizens retain key ownership. These organizations benefit indirectly — they adopt applications (like Niobi) built on the infrastructure.

**Tertiary: End users whose data flows through these systems**
Organ transplant patients whose medical records are computed on but never exposed. Citizens whose government data is aggregated via FHE but never centrally decrypted. Journalists whose source documents are hardware-bound and unreadable even with server access. Web users whose browsing is protected from automated surveillance.

**How they benefit from the proposed activities specifically:**
- Multi-backend TEE (Intel TDX, AMD SEV, ARM TrustZone, Secure Enclave) means hyde works on cloud VMs, mobile devices, and IoT — not just desktop TPMs
- Post-quantum cryptography migration protects all downstream users against future quantum threats
- Shamir secret sharing recovery prevents catastrophic data loss when hardware fails
- Production ZKP circuits in argo enable verifiable proofs that any third party can check
- MKFHE hardening in plat makes cross-party encrypted computation practical at scale

---

## Describe a specific scenario for the use of your technology and how this meets the needs of your target groups. (max 300 words)

**Scenario: Cross-Hospital Organ Transplant Matching in Japan**

A 54-year-old patient with end-stage liver disease is registered at Hospital A in Tokyo. A deceased donor becomes available at Hospital B in Osaka. Under current systems, matching requires Hospital B to transmit the donor's blood type, liver volume, body weight, and location to a central database — violating Japan's Act on Protection of Personal Information and creating a high-value target for data breaches.

**How hyde-argo-plat solves this:**

1. **hyde (Protect):** The donor's medical data is encrypted on Hospital B's device and sealed to its TPM. Even if the network is compromised, the ciphertext is useless without Hospital B's physical hardware. The patient's data at Hospital A is similarly TPM-bound.

2. **argo (Prove):** Before any computation, argo generates a zero-knowledge proof that the donor data meets format requirements (valid blood type, positive liver volume, etc.) and that the patient's MELD score falls within a legitimate range. The proof reveals nothing about the actual values — only that they are well-formed.

3. **plat (Compute):** plat's MKFHE engine computes a weighted compatibility score (35% MELD + 25% graft-to-recipient weight ratio + 25% ischemia time + 15% waiting time) across both hospitals' ciphertexts — each encrypted under their own independent key. No shared key authority exists. The result is a ScoreBucket (High/Medium/Low), not the raw score.

4. **Allocation:** The matching coordinator sees only "Patient at Hospital A: High compatibility with Donor at Hospital B" — enough to initiate the transplant protocol, without ever learning any medical details.

**Result:** Optimal organ matching across Japan's 13,000-patient waitlist becomes possible without any hospital surrendering patient data. The infrastructure processes the full waitlist in under 11 minutes. The same architecture applies to clinical trials, AML compliance, and carbon accounting.

---

## How was the work on the project made possible so far? (max 300 words)

The work has been entirely self-funded and volunteer-driven by Ryuji Yasukochi (sole maintainer), operating as CTO of M2Labo Inc., a small technology company in Japan.

**Development timeline:**
- hyde: Developed over 6+ months of evenings and weekends alongside commercial consulting work. Phase 1 (TPM 2.0 integration, core API, CI/CD pipeline, crates.io publication) completed through personal effort with no external funding.
- plat: The MKFHE engine (1,775 lines of pure Rust) was developed from academic papers (Lopez-Alt 2012, Chen-Mukherjee 2017, Kim-Park-Tibouchi 2024) without institutional affiliation or research funding. The complete replacement of the tfhe-rs dependency with a native implementation was done to ensure full Rust memory safety and MIT licensing consistency.
- argo: Core architecture and API designed in parallel with Niobi development. ZKP proof logic validated through the organ matching application.

**Current funding applications (non-overlapping scope):**
- NLnet Commons Fund (April 2026): Applied for oxi + hyde document-layer integration. Under review. Funds application development, not infrastructure.
- IPA Mitou Advanced: Applied for oxi document suite. Under review. No overlap with hyde/argo/plat infrastructure work.
- NEDO Quantum Challenge Q-2: Funds Niobi (organ matching application), not the underlying infrastructure. Deliverable June 2026.

**Structural challenges:**
The current volunteer model is unsustainable for cryptographic infrastructure. Security-critical code requires dedicated time for CVE monitoring, side-channel analysis, algorithm transition planning (PQC), and formal verification preparation. These cannot be done reliably in weekend hours between consulting contracts.

M2Labo is a small company without venture capital or institutional backing. The entire ecosystem — hyde, argo, plat, and five downstream applications — depends on a single maintainer's available time. STF funding would transform this from fragile volunteer infrastructure into a sustainable, professionally maintained cryptographic foundation.

---

## What are the challenges you currently face in the maintenance of the technology? (max 300 words)

**Solo maintainer bottleneck:** All three crates (hyde, argo, plat) plus five downstream applications are maintained by one person. Security-critical cryptographic code demands careful review, but there is no second pair of eyes. A single illness or personal emergency halts all development and security response.

**Security vulnerability response:** Cryptographic libraries require rapid CVE response. If a side-channel vulnerability is discovered in the AES-GCM implementation or a flaw in the MKFHE key-switching logic, the current volunteer structure cannot guarantee timely patches. This is the exact "vulnerability" scenario STF was created to address.

**Post-quantum transition pressure:** The NIST PQC standardization is complete (ML-KEM, ML-DSA), but migrating hyde's key hierarchy from classical to hybrid PQC requires significant engineering effort — redesigning the TPM sealing protocol, ensuring backward compatibility, and benchmarking across all backends. This cannot be done incrementally in spare hours.

**Hardware backend fragmentation:** hyde currently supports only TPM 2.0. Users on Apple Silicon (Secure Enclave), ARM embedded devices (TrustZone), or cloud VMs (Intel TDX, AMD SEV) cannot use it. Each backend requires deep platform-specific knowledge and dedicated testing infrastructure that a volunteer cannot maintain.

**No security audit:** Production cryptographic code should be externally audited. The cost of a professional audit (Trail of Bits, NCC Group) starts at $50,000+. Without funding, the code remains self-reviewed only — a significant trust barrier for adoption.

**API stability vs. rapid iteration:** plat's MKFHE API is functional (53 tests passing) but not yet stabilized. Downstream projects (Niobi, future community projects) need semantic versioning guarantees. Stabilizing an API for a novel cryptographic primitive requires dedicated design time and community feedback cycles that volunteer capacity cannot support.

**Dependency management:** Keeping RustCrypto dependencies current, monitoring upstream security advisories, and testing compatibility across Rust compiler versions requires ongoing, unglamorous maintenance work.

---

## What are possible alternatives to your project and how does your project compare to them? (max 300 words)

**For hardware-rooted encryption (hyde alternatives):**
- **Microsoft Purview / Azure Information Protection:** Proprietary, cloud-dependent, no TPM binding, no post-quantum cryptography. Requires Microsoft ecosystem lock-in. hyde is open-source, offline-capable, and hardware-bound.
- **Linux LUKS / dm-crypt:** Full-disk encryption only. Cannot provide per-file, per-person protection. hyde offers granular file-level encryption with individual key ownership.
- **age / gpg:** Software-only encryption. No hardware trust root. Keys are files that can be copied. hyde's keys are physically bound to TPM hardware.

**For zero-knowledge proofs (argo alternatives):**
- **circom / snarkjs (JavaScript):** Mature ZKP tooling but JavaScript-only, not suitable for systems programming or TEE integration. argo is Rust-native and designed to interoperate with hyde's hardware attestation layer.
- **arkworks (Rust):** Excellent low-level ZKP primitives. argo builds on arkworks but adds the application-level 4-layer validation architecture that bridges hardware attestation to computation proofs — something arkworks does not provide.

**For homomorphic encryption (plat alternatives):**
- **OpenFHE (C++):** Most comprehensive FHE library. Supports Threshold FHE but not Multi-Key FHE. C++ only, with memory safety risks. plat is the only Rust MKFHE implementation.
- **TFHE-rs / Zama (Rust):** Excellent Boolean/integer FHE. No MKFHE support — requires a shared key, which defeats privacy in multi-party scenarios. plat allows each participant to keep their own independent key.
- **Lattigo (Go):** Multiparty FHE in Go. Not usable from Rust without FFI. No MKFHE.

**For the full stack:**
No existing open-source project combines TEE abstraction + ZKP + MKFHE in a unified stack. The closest commercial equivalent would be assembling Microsoft Purview + a ZKP service + a managed FHE provider — costing hundreds of thousands annually, with vendor lock-in and no interoperability guarantees. hyde-argo-plat provides this as MIT-licensed infrastructure for free.
