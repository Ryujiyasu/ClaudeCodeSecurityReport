# Claude Code Fork Auditor

改造版 Claude Code ビルドのセキュリティ監査ツールキット。

## 構成

```
audit/
├── official/          # 公式 npm パッケージ (ベースライン)
│   └── package/       # @anthropic-ai/claude-code v2.1.89
├── targets/           # 調査対象のフォーク
├── scripts/
│   ├── audit.sh       # メイン監査スクリプト (diff ベース)
│   └── fetch-target.sh # ターゲット取得ヘルパー
└── reports/           # 監査レポート出力先
```

## 使い方

### 1. ターゲットの取得

```bash
# npm パッケージの場合
./scripts/fetch-target.sh <package-name> <label>

# tarball の場合
./scripts/fetch-target.sh https://example.com/modified.tgz <label>
```

### 2. 監査の実行

```bash
./scripts/audit.sh targets/<label>/package
```

### 3. レポートの確認

`reports/` ディレクトリに生成される `report.md` を確認。

## 検出項目

| Phase | 内容 |
|-------|------|
| 1: Structural diff | ファイル追加/削除, package.json 変更, サイズ差異 |
| 2: Code diff | 追加コードの抽出 |
| 3: Pattern scan | 外部URL, レスポンス改ざん, コマンド注入, 情報窃取, 難読化 |
| 4: Vendor binaries | バイナリハッシュ比較, 不審バイナリ追加 |

## 注意

- 調査対象は隔離環境で取り扱うこと
- diff ベース: 公式パッケージに存在するパターンはスキップされる
