# 後輩用 練習ラボ

バグハントを始めたばかりの人のために用意した練習環境です。

- **練習ページ（疑う？ スルー？）**：ブラウザだけで遊べます。→ https://k0nohazuku.github.io/bhs-practice-lab/
- **練習ショップ**：自分のパソコンにサーバーを立てて、プロキシを使って練習します。

練習ページで8問以上正解できたら、次は練習ショップです。
環境構築も練習のうちです。下の手順どおりに、1つずつ進めてください。

> **注意**
> 練習ショップには、学習用に **わざと** 脆弱性（IDOR）を入れています。
> 自分のパソコンの中だけで使い、インターネットや社内ネットワークには公開しないでください。
> ここで練習した手順を、許可のないサイトに試してはいけません。

---

## 環境構築

### 1. 必要なものを確認する

| 必要なもの | 用途 |
|---|---|
| Git | このリポジトリをダウンロード（clone）する |
| Python 3.9 以上 | 練習ショップのサーバーを動かす（追加のライブラリは不要） |
| Firefox | 練習に使うブラウザ |
| プロキシツール（Burp Suite Community Edition または OWASP ZAP） | 通信を記録・書き換える |

ターミナル（Windows は「PowerShell」、Mac は「ターミナル」）を開き、次の2行を1行ずつ実行します。

```sh
git --version
python3 --version
```

- `git version 2.xx.x` と表示されれば Git は入っています。
- `Python 3.9` 以上が表示されれば Python は入っています。
- Windows で `python3` が見つからない場合は、`py --version` も試してください。表示された場合、以降の `python3` は `py` に読み替えます。

どちらかが「見つかりません」となった場合は、次の手順で入れます。

### 2. Git と Python を入れる（入っていない場合だけ）

**Windows**

1. Git：https://git-scm.com/ の「Download for Windows」からインストーラーを入手し、初期設定のまま進めます。
2. Python：https://www.python.org/downloads/ からインストーラーを入手します。最初の画面で **「Add python.exe to PATH」にチェックを入れてから** 「Install Now」を押します。
3. PowerShell を一度閉じて開き直し、手順1のコマンドをもう一度実行します。

**Mac**

1. Git：ターミナルで `xcode-select --install` を実行し、表示された画面で「インストール」を押します。
2. Python：https://www.python.org/downloads/ から macOS 用のインストーラーを入手してインストールします。
3. ターミナルを開き直し、手順1のコマンドをもう一度実行します。

**Linux**

ディストリビューションのパッケージマネージャーで入れます。例（Ubuntu）：

```sh
sudo apt update
sudo apt install git python3
```

### 3. 練習ラボをダウンロードする

作業用のフォルダで、次を実行します。

```sh
git clone https://github.com/k0nohazuku/bhs-practice-lab.git
cd bhs-practice-lab
```

### 4. 練習ショップを起動する

```sh
python3 server.py
```

次のように表示されれば起動できています。

```
BugHunterSim 練習ラボを起動しました。
  練習ショップ : http://127.0.0.1:8000/
  練習ページ   : http://127.0.0.1:8000/yes-no
  モード       : 脆弱性あり
  テスト用アカウント:
    テストA  tester.a@shoptest.example / Pr4ctice-A!
    テストB  tester.b@shoptest.example / Pr4ctice-B!
止めるときは Ctrl+C を押してください。
```

このターミナルは開いたままにしておきます（閉じるとサーバーが止まります）。
Firefox で http://127.0.0.1:8000/ を開き、「練習ショップ」が表示されれば成功です。

### 5. プロキシツールを起動する

Burp Suite の場合：

1. Burp Suite を起動し、「Temporary project」→「Use Burp defaults」→「Start Burp」と進みます。
2. 「Proxy」タブ →「Proxy settings」で、`127.0.0.1:8080` が「Running」になっていることを確認します。
3. 「Proxy」タブ →「Intercept」で、「Intercept is off」になっていることを確認します（最初はオフで進めます）。

OWASP ZAP の場合も、初期設定で `127.0.0.1:8080` で待ち受けています。

### 6. Firefox の通信をプロキシに通す

1. Firefox の「設定」を開き、一番下の「ネットワーク設定」の「接続設定」を押します。
2. 「手動でプロキシーを設定する」を選び、「HTTP プロキシー」に `127.0.0.1`、「ポート」に `8080` を入れます。
3. 「このプロキシーを HTTPS でも使用する」にチェックを入れ、「OK」を押します。
4. アドレス欄に `about:config` と入力して開き、「危険性を承知の上で使用する」を押します。
5. 検索欄に `network.proxy.allow_hijacking_localhost` と入力し、値を `true` に切り替えます。

**手順5が必要な理由**：Firefox は初期設定では、自分のパソコン（127.0.0.1 や localhost）への通信をプロキシに通しません。この設定を `true` にすると、練習ショップの通信もプロキシに記録されるようになります。

練習が終わったら、手順2で「プロキシーを使用しない」に戻し、手順5の値を `false` に戻してください。

### 7. 動作を確認する

Firefox で http://127.0.0.1:8000/ を開き直します。
プロキシツールの「HTTP history」（ZAP では「History」）に `GET /` が記録されていれば、環境構築は完了です。

---

## 練習の流れ

1. 練習ショップの「ログイン」を押し、テストAでログインする
2. 注文履歴から注文の「詳細」を開き、プロキシの履歴で `GET /api/orders/1042` を確認する
3. 「ログアウト」を押し、テストBでログインし直して、Bの注文番号（1045）を控える
4. 「ログアウト」を押し、テストAでログインし直す
5. プロキシの Intercept をオンにして、Aの注文の「詳細」を開く。止まった `GET /api/orders/1042` の数字を `1045` に書き換えて送る
6. テストAのまま、テストBの注文が表示されたら IDOR です
7. Repeater（ZAP では「Requester」）で、存在しないID（9999）を送ると 404 が返ることも確かめる
8. サーバーを `Ctrl+C` で止め、`python3 server.py --fixed` で起動し直す。同じ操作で 403 が返る（修正された）ことを確かめる

確認は、必ず **自分の2つのテスト用アカウントの間** で行ってください。
1040・1041・1043・1044 は「他のお客様」の注文という設定です（すべて架空のデータです）。本番のプログラムでは、他人のデータに触れるとルール違反になることがあります。

---

## うまくいかないとき

| 症状 | 確認すること |
|---|---|
| `python3` が見つからない | Windows では `py server.py` を試す。Python を入れた直後なら、ターミナルを開き直す |
| `Address already in use` と出る | 別のプログラムがポート8000を使っています。`python3 server.py --port 8001` のように番号を変えて起動します |
| ページは開けるが、プロキシの履歴に何も出ない | 手順6の5（`network.proxy.allow_hijacking_localhost`）を確認します |
| ページが開けなくなった | プロキシツールが止まっていないか、Intercept がオンのまま止まっていないかを確認します |
| ログインできない | メールアドレスとパスワードは、サーバーを起動したターミナルに表示されています |

## 起動オプション

| オプション | 内容 |
|---|---|
| `--port 8001` | ポート番号を変える（初期値 8000） |
| `--fixed` | IDOR を修正した状態で起動する。他のアカウントの注文には 403 が返る |
| `--host` | 待ち受けるアドレス（初期値 127.0.0.1）。変更は勧めません |

## ファイル構成

```
server.py          練習ショップのサーバー（Python の標準ライブラリのみ）
static/            練習ショップの CSS・JavaScript
docs/index.html    練習ページ（1ファイルで完結。GitHub Pages で公開）
tests/             動作確認（python3 -m unittest discover -s tests）
```

## ライセンス

MIT License（`LICENSE` を参照）
