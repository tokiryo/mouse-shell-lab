# Mouse Shell Lab

- **Web アプリ**: https://mouseshelllab.tokiryo.dev
- **Autodesk Fusion 用アドイン（最新リリース）**: https://github.com/tokiryo/mouse-shell-lab/releases/latest

Mouse Shell Lab は、Web 版（https://mouseshelllab.tokiryo.dev ）でマウスの外殻形状・基板・意匠を調整して設定 JSON（`mouse-shell-config-v1`）を書き出し、Autodesk Fusion アドイン `MouseShellLab` からその JSON を選ぶだけで 5 ボディ構成のマウスシェル（`main_R` / `main_L` / `side` / `bot` / `top`）を自動ビルドできるツールです。

ローカルサーバー不要・完全オフラインで動作し、対応基板テンプレートと標準外殻の `.f3d` をアドイン内に同梱しています。

## 対応環境・対応基板

- **対応ソフト・OS**: Autodesk Fusion（macOS / Windows）
- **対応基板テンプレート**:
  - `OP1 8k v2 (有線)`
  - `MCHOSE L7 (wh 21mm)`
  - `MCHOSE L7 (wh 23mm)`
  - `Scyrox V6`（`v2.0.0` より後の対応リリースに同梱。Web 版で新しく追加された基板の JSON を読み込む際は、[Releases](https://github.com/tokiryo/mouse-shell-lab/releases/latest) から最新の `MouseShellLab.zip` へ更新してください）

## Fusion アドインのインストール手順

まず [Releases](https://github.com/tokiryo/mouse-shell-lab/releases/latest) から `MouseShellLab.zip` をダウンロードして解凍します。

### 方法 A（かんたんインストール・推奨）

1. 解凍した `MouseShellLab` フォルダ内のインストーラーを実行します。
   - **macOS**: `install_mac.command` をダブルクリック（初回に警告が出る場合は右クリック→「開く」、またはターミナルで `bash install_mac.command`）
   - **Windows**: `install_win.bat` をダブルクリック
2. Autodesk Fusion で「ユーティリティ」タブ →「スクリプトとアドイン（Shift+S）」→「アドイン」タブを開き、`MouseShellLab` を選んで「実行」をクリックします（初回から起動時実行が有効になっており、次回以降は自動でツールバーに表示されます）。

### 方法 B（手動コピー）

`MouseShellLab` フォルダをそのまま Fusion の `AddIns` フォルダへ配置します。

- **macOS**: `~/Library/Application Support/Autodesk/Autodesk Fusion 360/API/AddIns/MouseShellLab`
- **Windows**: `%APPDATA%\Autodesk\Autodesk Fusion 360\API\AddIns\MouseShellLab`

## 使い方

1. Mouse Shell Lab Web 版（https://mouseshelllab.tokiryo.dev ）で外殻・基板・意匠を調整し、「書き出し」→「JSON を保存」で `.json` ファイルをダウンロードします。
2. Fusion のデザイン作業スペースで、ソリッドタブの「Mouse Shell Lab」パネルにある「JSON からビルド」をクリックします（「ユーティリティ」→「アドイン」からも実行可能です）。
3. 「JSON を選択…」からダウンロードした `.json` ファイルを選ぶと、設定名・基板・外殻・壁厚などの概要がダイアログに表示されます。
4. ビルド先（「新しいドキュメントに作成（推奨）」または「現在のドキュメントに上書き」）を確認して「ビルド開始」を押します。
5. 進行状況ダイアログ（全 8 ステップ）が表示され、完了後に生成ボディの体積・干渉チェック結果のサマリーが表示されます。

## 補足

- ツールバーの「Web 版を開く」からブラウザで https://mouseshelllab.tokiryo.dev を直接開けます。
- Mouse Shape Lab の形状データ（`mouse-shape-lab-cvs-v1`）を直接選ぶのではなく、一度 Mouse Shell Lab に読み込んで書き出した `mouse-shell-config-v1` JSON を選択してください。
- お使いのアドインに未同梱の基板 ID を含む JSON を選択した場合は、事前検証でエラーが表示されます。[Releases](https://github.com/tokiryo/mouse-shell-lab/releases/latest) から最新の `MouseShellLab.zip` をダウンロードしてアドインを更新してください。

## リリース ZIP の検証（メンテナー向け）

配布用 `MouseShellLab.zip` の公開前検証（同梱基板・事前検証の型安全性・`fireCustomEvent` 失敗時の `_busy` 解除・`MouseShellLab.manifest` の ZIP パーミッション `0o100644`・同梱 `README.md` / `LICENSE` / `ATTRIBUTION.txt` の整合チェック）は、リポジトリ同梱の検証スクリプトで実行できます。

```bash
python3 tools/verify_release_zip.py path/to/MouseShellLab.zip
```

回帰テスト:

```bash
python3 -m unittest discover -s tests -v
```

## ライセンス / License

詳細はリポジトリルートの [LICENSE](LICENSE) を参照してください。

- **リポジトリ文書・検証スクリプト・Mouse Shell Lab アドイン本体**: MIT License（[LICENSE](LICENSE)）
- **同梱サブディビジョン演算子（`operator_mirror.npz`, `operator_free.npz`）**: Creative Commons Attribution-ShareAlike 4.0 International（CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/ ）。MIT License の適用外であり、再配布・改変時は CC BY-SA 4.0（クレジット表示および同一ライセンスでの継承）に従う必要があります。
- **同梱基板 3D モデル**: 各原作者のライセンス・利用条件に従います（下記「クレジット / Attribution」参照）。

## クレジット / Attribution

### サブディビジョン演算子

アドイン同梱のサブディビジョン演算子（`operator_mirror.npz`, `operator_free.npz`）は Scout339 による「Mouse Shape Tester Megapack」（https://www.printables.com/model/113133-mouse-shape-tester-megapack ）に由来し、Creative Commons Attribution-ShareAlike 4.0 International（CC BY-SA 4.0: https://creativecommons.org/licenses/by-sa/4.0/ ）の下で提供されています。

### 基板 3D モデル

- **`OP1 8k v2 (有線)` 基板テンプレート**: tsuiha 氏による「egg op1 8k v2 pcb model」（https://www.printables.com/model/1759312-egg-op1-8k-v2-pcb-model ）
- **`MCHOSE L7 (wh 21mm)`・`MCHOSE L7 (wh 23mm)` 基板テンプレート**: GMM（`u/gabesmousemods`）による Reddit 記事「come get your PCB models!」（https://www.reddit.com/r/MouseModding/comments/1qbibws/come_get_your_pcb_models/ ）
