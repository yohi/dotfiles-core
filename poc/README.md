# dotfiles 構成管理 PoC

状態: IMPLEMENTED_STARTER / NOT_EXECUTED。比較結果は未取得。既存のルート Makefile や子リポジトリを変更しない。

## 目的
現行 Make/vcstool と Ansible/vcs2l、mise の置換可能範囲を同じ受入契約で判断する。Polyrepo、Bitwarden、Brewfile、dotfiles-ai/APM、ハードウェア専用処理は維持を初期仮説とする。

基準 core: 69dc2f744cf58739343825dfc461e02d4d015710。子8件の master は repos.lock.yaml に取得時の SHA を保存。HTTPS は公開ソースの検証用であり、本番の SSH 設定を変更しない。

## 実行（AI Agent PC / x86_64）

1. Docker が利用可能なこと、空き容量、既存ワークロードへの影響を確認。ホストへの追加インストールや rootful/rootless 切替は本タスク外。
2. Ubuntu 26.04 イメージの実際の digest を確認する。24.04 は補足。候補ツールの初期比較バージョンは tool-versions.mk に公式リリース情報に基づいて固定済み。インストール可否・CLI 互換性は実行で確認する。
3. BASE_IMAGE を digest 付き参照で指定する。候補バージョンを変更する場合は変更理由、公式出典、実際のバージョンを記録する。mise のバイナリを変更する場合は SHA256 も同時に変更する。
4. 以下を実行する。build は依存取得のためネットワークを使用する。test はネットワークなし・ホストマウントなしで実行。snapshot は公開8リポジトリの取得のみ。

```sh
make -C poc build BASE_IMAGE=ubuntu@sha256:<確認済みのdigest>
make -C poc test
make -C poc snapshot
```

結果を保存する際は pipefail を使用して終了コードを保持し、ログに秘密がないことを確認。実行時の Docker image ID、OS、各ツールのバージョン、コマンド、exit code、pytest の失敗内訳を記録する。apt/pip の推移依存は完全固定されていないため、image ID も証拠とする。Dockerfile は x86_64 のみ。

## 実証の範囲と制約

- tests/test_contract.py: 使い捨て Git origin/checkout、シンボリックリンク、ディレクトリ、競合、欠損、dry-run、再適用、固定 SHA、作業保護。
- baseline ファイル試験は dotfiles-vim の ln -sfn を抽出した最小レシピであり、本物の全構築ではない。
- snapshot.py は実際の8リポジトリの HEAD を検証するが、設定を適用しない。
- 共通試験で競合を厳密に拒否する契約を採用。意図的にバックアップする既存処理などは別途挙動を評価し、単純に破壊と同一視しない。
- 候補の失敗は実証結果。候補ごとの期待値を緩めない。セットアップ・依存不足は BLOCKED、未実行は NOT_RUN、観測した契約違反は FAIL。
- Docker 実証は非 root、cap-drop ALL、ホストマウントなし。Docker socket、SSH agent、Bitwarden、GitHub token、実 HOME を渡さない。実機の make setup/clean は禁止。

## 引継ぎで追加する実証

優先順:
1. build の実行、テスト環境の適合確認、共通試験の実測。候補の CLI 差異などハーネス不備だけを限定修正。CI は実証用の固定入力と失敗の分類が確認できてから追加する（現時点では既存ワークフローを変更しない）。baseline の失敗は修正しない。
2. 固定 core/子リポジトリを隔離環境に展開し、実物の vim/zsh/git のファイル配備を同じ契約で比較する。core の共通マクロは既存の注入経路を利用し、既存コンポーネントの install/setup 呼び出し漏れも記録。
3. Git の複数リポジトリ部分失敗・オフライン再適用・ignored ファイル・宣言対象外の保護、permission denied、並行実行を追加。mise と vcs2l の status/diff/export の適合を計測する。
4. KVM/QEMU の可否を読み取り専用確認。利用可能なら使い捨て VM で APT、Brewfile の代表部分、systemd、ロケール、タイムゾーン、再起動・drift 修復を比較。GUI/gnome は実セッションがある VM のみ。VM 作成ができない場合は BLOCKED。ホストの仮想化設定変更やパッケージ導入は別承認。
5. mise の Node/Python/Go/uv/Terraform のうち代表2〜3件で PATH・固定版・再現を検証。既存管理者との衝突を記録。APM/OpenCode は既存テストとダミー認証情報で共存確認。
6. Desktop/AI Agent の代表プロファイルと Gateway/VPS の計画を比較。実測時間、変更件数、コード/設定量、手動操作数を記録。外部依存は同条件に揃える。

## 判定
安全性（データ保護、権限、秘密、競合検出）が必須ゲート。FAIL を隠さない。候補が合格しないことも有効な結果。未実施項目は合格扱いしない。実測に基づき Ansible/vcs2l/mise の採用・部分採用・不採用を提案する。調査や修正を無限に繰り返さない。実証済み項目と未実施項目を分けて Human Owner Decision で停止。

## 公式仕様
- https://mise.jdx.dev/bootstrap/repos.html
- https://mise.jdx.dev/dotfiles/managed.html
- https://mise.jdx.dev/cli/bootstrap/repos
- https://github.com/ros-infrastructure/vcs2l
- https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html
- https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html
