# README.md 更新パッチ

今日の議論で明確になった内容をREADMEに反映する。
既存の記述を**修正・追記**する箇所を示す。

---

## 1. Why hyde? セクションの修正

### 現在（不正確）

```
In use / 実行時 | Memory access, cloud admin | Unsolved ← hyde
```

### 修正後

```markdown
| State / 状態 | Threat / 脅威 | Solution / 解決策 |
|---|---|---|
| At rest / 保存時 | Disk theft | BitLocker / FileVault |
| In transit / 通信時 | Interception | HTTPS / TLS |
| In use / 実行時（物理） | Memory sniff, SPI bus attack | hyde Phase 1 (TPM) |
| In use / 実行時（クラウド） | Cloud admin, hypervisor | hyde Phase 2 (TDX/SEV-SNP) |
| In use / 実行時（AI） | Model theft, prompt leak | hyde Phase 4 (H100 CC) |
```

> **Note**: Phase 1のTPMはディスク盗難・物理攻撃から守ります。
> クラウドAdmin脅威はPhase 2（TDX/SEV-SNP）で解決されます。
> これはBitLockerと同じ設計上の制約です。

---

## 2. Key Design セクションへの追記

### 追記内容（BitLockerパターンの説明を強化）

```markdown
## Key Design: BitLocker Pattern / BitLockerパターン

hydeはBitLockerが15年間、数十億台のWindowsデバイスで
実証してきた鍵管理パターンを踏襲します。

### 鍵階層

```
Primary Key (TPMに1スロット)
  └── seals → Data Key (protect()ごとに生成)
                  └── encrypts → data
```

**BitLockerとの対応：**

| BitLocker | hyde | 役割 |
|---|---|---|
| VMK (Volume Master Key) | dk (decapsulation key) | 中間鍵 |
| FVEK (Full Volume Encryption Key) | DataKey | データ暗号化鍵 |
| Key Protector | TPMシール済みblob | 鍵の保護手段 |

### なぜこの設計か

- **DataKeyは毎回生成** → Forward Secrecy（DataKey_Aが漏れてもBは安全）
- **dkは1デバイス1鍵** → PQCチップ移行時のre-sealが1回で済む
- **dkはディスク上に保存（TPMシール）** → TPM NV枯渇を防ぐ

### Key Rotation / 鍵ローテーション

```rust
ctx.rotate_key()?;
// 内部動作：
//   1. 新しいdk生成
//   2. 全DataKeyを新dkでre-seal
//   3. データ本体は一切触らない（BitLockerのre-keying設計）
```

PQCチップ移行時もこのAPIを使います。
dkのre-sealだけでデータ本体の再暗号化は不要です。
```

---

## 3. Security Model セクションの追加（新規）

```markdown
## Security Model / セキュリティモデル

### Threat: SPI Bus Sniffing

dTPM（外付けTPMチップ）を使用する場合、
TPM-onlyモードはSPIバス盗聴攻撃に対して脆弱です。

```
攻撃コスト：約$300のロジックアナライザー + 10分の物理アクセス
攻撃結果：dkが平文で取得可能
```

**対策（v0.3予定）: PersonBinding**

```rust
// TPM-only（現在）: デバイス縛りのみ
let ctx = hyde::auto_detect(FallbackPolicy::Deny)?;

// TPM + PIN（v0.3予定）: デバイス + 人物縛り
let ctx = hyde::auto_detect(FallbackPolicy::Deny)?
    .with_person_binding(PersonBinding::Pin)?;
```

PINを追加することで、SPIバスを傍受しても
PIBなしではdkを復号できなくなります。

### fTPM vs dTPM

| TPM種別 | SPI傍受 | 攻撃難易度 |
|---|---|---|
| dTPM（外付けチップ） | 可能・$300・10分 | 低 |
| fTPM（CPU内蔵: Intel PTT, AMD fTPM） | 不可能 | 中（faulTPM攻撃は数時間必要） |

**推奨**: fTPM環境ではTPM-onlyでも中程度のセキュリティ。
dTPM環境ではPersonBindingを強く推奨。

`ctx.backend_kind()`でTPM種別を確認できます（v0.2予定）。
```

---

## 4. FallbackPolicy セクションの修正

```markdown
## FallbackPolicy

```rust
pub enum FallbackPolicy {
    /// 本番用: TPMなし → エラー
    Deny,

    /// CI/CD・テスト用: TPMなし → SoftwareBackend
    /// ⚠️  本番環境では絶対に使用しないこと
    /// ctx.backend_kind() == BackendKind::SoftwareOnly になります
    AllowForTesting,
}
```

### 本番環境での防御

```rust
let ctx = hyde::auto_detect(FallbackPolicy::Deny)?;

// 本番コードでのアサーション
assert_eq!(
    ctx.backend_kind(),
    BackendKind::Tpm,
    "本番環境ではTPMが必須です"
);
```

> **v0.1からの変更**: `FallbackPolicy::Allow` は
> `FallbackPolicy::AllowForTesting` に改名されました。
> サイレントなセキュリティ劣化を防ぐためです。
```

---

## 5. The Hyde Ecosystem セクションの更新

```markdown
## The Hyde Ecosystem / Hydeエコシステム

hydeは「データを一切公開せずに社会的な信頼を構築する」
ための3モジュール暗号エコシステムです。

| Module | Technology | Purpose |
|---|---|---|
| **hyde** | TPM + PQC | 守る: 暗号化・デバイスバインド・量子耐性 |
| **argo** | ZKP | 証明する: データを見せずに条件を証明 |
| **plat** | FHE / GPU TEE | 計算する: データを見せずに計算させる |

```
守る            証明する        計算する
┌─────────┐    ┌─────────┐    ┌──────────┐
│  hyde   │───▶│  argo   │───▶│   plat   │
│ TPM+PQC │    │   ZKP   │    │ FHE/H100 │
└─────────┘    └─────────┘    └──────────┘
  守る            証明する        計算する
```

### 医療AIシナリオ（エコシステムの統合例）

```rust
// 1. hyde: 患者の遺伝子データを暗号化・デバイス紐付け
let encrypted_genome = ctx.protect(&genome_data)?;

// 2. plat: 暗号化したままAIで癌リスク計算（データはAIに見えない）
let encrypted_result = plat::compute(
    &encrypted_genome,
    model: "cancer_risk_v3",
)?;

// 3. hyde: 患者本人だけが復号
let diagnosis = ctx.unprotect(&encrypted_result)?;

// 4. argo: 「リスク低」という事実だけを保険会社に証明
//    （実際の数値は見せない）
let proof = argo::prove_threshold(
    &diagnosis,
    condition: "risk_score < 0.3",
)?;
```

**遺伝子データは誰にも見えていない。
医療AIも、保険会社も、クラウド事業者も。**

### ZKPの社会実装について

ZKPはブロックチェーン領域では実用段階にありますが、
政府・公共領域への社会実装は空白地帯です。

**空白の理由：信頼の根拠がない。**

argoはhydeのTPM信頼チェーンを根拠にすることで、
この問題を解決します。

想定ユースケース：
- マイナンバー（番号を見せずに日本国民と証明）
- 年齢確認（生年月日を見せずに20歳以上と証明）
- 所得証明（正確な金額を見せずに範囲内と証明）
- 医療資格（個人情報を見せずに医師免許保有を証明）
```
