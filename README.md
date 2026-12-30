# Mouse Shell Lab

- **Web アプリ**: https://mouseshelllab.tokiryo.dev
- **Autodesk Fusion 用アドイン（最新リリース）**: https://github.com/tokiryo/mouse-shell-lab/releases/latest

Web 版で外殻形状・基板・意匠を調整して設定 JSON（`mouse-shell-config-v1`）を書き出し、Autodesk Fusion アドイン `MouseShellLab` から選ぶだけで、5 ボディ構成のマウスシェル（`main_R` / `main_L` / `side` / `bot` / `top`）をオフライン自動ビルドできるツールです。

---

## 対応環境・対応基板

- **対応ソフト・OS**: Autodesk Fusion（macOS / Windows）
- **対応基板テンプレート**:
  - `OP1 8k v2 (有線)`
  - `MCHOSE L7 (wh 21mm)`
  - `MCHOSE L7 (wh 23mm)`
  - `Scyrox V6`（`v2.1.0` 以降のリリースに同梱。`v2.0.0` の GitHub Release ZIP には未同梱のため、Scyrox V6 の JSON を読み込む際は [Releases](https://github.com/tokiryo/mouse-shell-lab/releases/latest) から `v2.1.0` 以降の `MouseShellLab.zip` へ更新してください）

---

## Fusion アドインのインストール手順

### 方法 A（かんたんインストール・推奨）

1. [Releases](https://github.com/tokiryo/mouse-shell-lab/releases/latest) から `MouseShellLab.zip` をダウンロードして解凍します。
2. お使いの OS に応じてインストーラーを実行します。
   - **macOS**: `install_mac.command` を実行します（初回警告時は右クリック→「開く」、またはターミナルで `bash install_mac.command` を実行してください）。
   - **Windows**: `install_win.bat` を実行します。
3. Autodesk Fusion を起動し、「ユーティリティ」→「スクリプトとアドイン（Shift+S）」→「アドイン」タブから `MouseShellLab` を選択して実行します（「起動時実行」を有効にしておくと便利です）。

### 方法 B（手動コピー）

解凍した `MouseShellLab` フォルダを、お使いの OS の以下のディレクトリへ直接コピーしてください。

- **macOS**: `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/MouseShellLab`
- **Windows**: `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\MouseShellLab`

コピー後、Fusion の「ユーティリティ」→「スクリプトとアドイン（Shift+S）」→「アドイン」から `MouseShellLab` を実行します。

---

## 使い方

1. [Mouse Shell Lab Web 版](https://mouseshelllab.tokiryo.dev) で外殻形状・基板・意匠を調整します。
2. 設定 JSON（`mouse-shell-config-v1`）を書き出します。
3. Autodesk Fusion のツールバーから `MouseShellLab` のビルドコマンドを実行します。
4. 書き出した `mouse-shell-config-v1` JSON ファイルを選択してビルドを開始します。
5. 進行状況ダイアログ（全 8 ステップ）が完了すると、5 ボディ構成（`main_R` / `main_L` / `side` / `bot` / `top`）のマウスシェルが生成されます。

---

## 補足

- Fusion 内のツールバーにある「Web 版を開く」ボタンから `https://mouseshelllab.tokiryo.dev` を直接開けます。
- 読み込むファイルは、`mouse-shape-lab-cvs-v1` ではなく Mouse Shell Lab から書き出した `mouse-shell-config-v1` JSON を選んでください。
- アドインに未同梱の基板 ID を含む JSON を選んだ場合は、事前検証でエラーが表示されます。その場合は最新リリースへ更新してください。

---

## リリース ZIP の検証と配布整合ルール（メンテナー向け）

- アドインおよび Web アプリのソース正本は `tokiryo/p1-replay` であり、GitHub Releases（`tokiryo/mouse-shell-lab`）と Web 配信（`https://mouseshelllab.tokiryo.dev/MouseShellLab.zip`）には、必ず同一ビルドから生成した同一 SHA-256・同一版番号の `MouseShellLab.zip` を配布します。
- 公開済みタグ（例: `v2.0.0`）のアセットは上書きせず、内容を変更した配布は必ず版番号を上げて新しいリリース（例: `v2.1.0`）として公開します。

### 公開前検証コマンド

```bash
python3 tools/verify_release_zip.py path/to/MouseShellLab.zip --repo-root . --expected-version 2.1.0
```

### 2 つの配布経路のバイト一致検証コマンド

GitHub Release 用 ZIP と Web 配信用 `site/MouseShellLab.zip` がバイト単位で一致することを検証します。

```bash
python3 tools/verify_release_zip.py path/to/dist/MouseShellLab.zip --compare-zip path/to/site/MouseShellLab.zip --expected-version 2.1.0 --repo-root .
```

### 回帰テストコマンド

```bash
python3 -m unittest discover -s tests -v
```

---

## ライセンス / License

詳細は [LICENSE](LICENSE) を参照してください。

- **リポジトリ文書・検証スクリプト・Mouse Shell Lab アドイン本体**: MIT License（[LICENSE](LICENSE)）
- **同梱サブディビジョン演算子（`operator_mirror.npz`, `operator_free.npz`）**: Creative Commons Attribution-ShareAlike 4.0 International（CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/）。MIT License の適用外です。
- **同梱基板 3D モデル**: 各原作者のライセンス・利用条件に従います。

---

## クレジット / Attribution

- **サブディビジョン演算子**: Scout339「Mouse Shape Tester Megapack」（https://www.printables.com/model/113133-mouse-shape-tester-megapack）、CC BY-SA 4.0（https://creativecommons.org/licenses/by-sa/4.0/）
- **`OP1 8k v2 (有線)` 基板テンプレート**: tsuiha 氏「egg op1 8k v2 pcb model」（https://www.printables.com/model/1759312-egg-op1-8k-v2-pcb-model）
- **`MCHOSE L7 (wh 21mm)`・`MCHOSE L7 (wh 23mm)` 基板テンプレート**: GMM（`u/gabesmousemods`）Reddit 記事「come get your PCB models!」（https://www.reddit.com/r/MouseModding/comments/1qbibws/come_get_your_pcb_models/）
