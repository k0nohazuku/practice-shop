#!/usr/bin/env python3
"""BugHunterSim 練習ラボ

ゲーム「バグハンターシミュレーション」に出てくる「練習ページ（疑う？ スルー？）」と
「練習ショップ」を、自分のパソコンで動かすためのサーバーです。

- Python 3.9 以上の標準ライブラリだけで動きます（追加インストール不要）。
- 練習ショップには、学習用に「わざと」IDOR（アクセス制御の不備）が入っています。
- 初期設定では 127.0.0.1（自分のパソコン）からしか接続できません。

使い方:
    python3 server.py              # http://127.0.0.1:8000/ で起動
    python3 server.py --port 9000  # ポートを変える
    python3 server.py --fixed      # 脆弱性を修正した状態で起動（修正後の挙動を確かめる）
"""

from __future__ import annotations

import argparse
import html
import json
import secrets
import sys
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
YESNO_PAGE = BASE_DIR / "docs" / "index.html"  # GitHub Pages でもそのまま公開できる単体のページ

# ---------------------------------------------------------------------------
# 練習データ（すべて架空のものです）
# ---------------------------------------------------------------------------

ACCOUNTS = {
    "a": {"email": "tester.a@shoptest.example", "password": "Pr4ctice-A!", "user": "tester_a", "label": "テストA"},
    "b": {"email": "tester.b@shoptest.example", "password": "Pr4ctice-B!", "user": "tester_b", "label": "テストB"},
}

OWN_ORDERS = {
    "a": {
        1039: {"item": "メカニカルキーボード", "total": 12800, "date": "2026-11-28"},
        1042: {"item": "USB-Cケーブル 2本", "total": 3980, "date": "2026-12-08"},
    },
    "b": {
        1045: {"item": "ゲーミングマウス", "total": 6480, "date": "2026-12-08"},
    },
}

# 「他のお客様」の注文。IDORの確認には使わないこと（ゲームと同じルール）。
OTHER_ORDERS = {
    1040: {"user": "s_hayashi", "name": "林 聡", "item": "ノートPCスタンド", "total": 5600, "date": "2026-12-07", "ship_to": "北海道札幌市（以下省略）"},
    1041: {"user": "m_okada", "name": "岡田 美咲", "item": "ワイヤレスイヤホン", "total": 8900, "date": "2026-12-08", "ship_to": "大阪府大阪市北区（以下省略）"},
    1043: {"user": "t_kimura", "name": "木村 拓也", "item": "モバイルバッテリー", "total": 4280, "date": "2026-12-08", "ship_to": "福岡県福岡市中央区（以下省略）"},
    1044: {"user": "y_ishida", "name": "石田 裕子", "item": "Webカメラ", "total": 7200, "date": "2026-12-08", "ship_to": "宮城県仙台市（以下省略）"},
}


def find_order(order_id: int):
    """注文IDから (持ち主, 注文データ) を返す。持ち主は 'a' / 'b' / 'other'。"""
    for key, orders in OWN_ORDERS.items():
        if order_id in orders:
            acc = ACCOUNTS[key]
            data = {
                "id": order_id,
                "user": acc["user"],
                "name": f"{acc['label']}（あなたのテスト用アカウント）",
                **orders[order_id],
                "ship_to": f"（テスト用の住所{key.upper()}）",
            }
            return key, data
    if order_id in OTHER_ORDERS:
        return "other", {"id": order_id, **OTHER_ORDERS[order_id]}
    return None, None


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def page(title: str, body: str, account: str | None = None) -> str:
    acc = ACCOUNTS.get(account) if account else None
    nav = ['<a href="/">ホーム</a>']
    if acc:
        nav.append('<a href="/orders">注文履歴</a>')
        nav.append(f'<span class="who">{html.escape(acc["email"])}</span>')
        nav.append('<a href="/logout">ログアウト</a>')
    else:
        nav.append('<a href="/login">ログイン</a>')
    nav.append('<a class="yn" href="/yes-no">練習ページ</a>')
    return f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} - 練習ショップ</title>
<link rel="stylesheet" href="/static/style.css"></head>
<body><header class="bar"><a class="logo" href="/">練習ショップ</a><nav>{''.join(nav)}</nav></header>
<main>{body}</main>
<footer>BugHunterSim 練習ラボ ・ 学習用にわざと脆弱性を入れたサイトです。インターネットに公開しないでください。</footer>
</body></html>"""


def home_html(account):
    if account:
        inner = '<p><a class="btn" href="/orders">注文履歴を見る</a></p>'
    else:
        inner = '<p>ログインすると、注文履歴を確認できます。</p><p><a class="btn" href="/login">ログイン</a></p>'
    return page("ホーム", f"<h1>練習ショップ</h1><p>k0nohazukuが用意した練習用のショップです。</p>{inner}", account)


def login_html(error: str | None = None, email: str = ""):
    err = f'<p class="err">{html.escape(error)}</p>' if error else ""
    accounts = "".join(
        f"<li><code>{html.escape(a['email'])}</code> / <code>{html.escape(a['password'])}</code>（{a['label']}）</li>"
        for a in ACCOUNTS.values()
    )
    body = f"""<form class="card" method="post" action="/login">
<h1>練習ショップにログイン</h1>{err}
<label>メールアドレス<input name="email" type="email" autocomplete="username" value="{html.escape(email)}"></label>
<label>パスワード<input name="password" type="password" autocomplete="current-password"></label>
<button type="submit">ログイン</button></form>
<details class="hint"><summary>テスト用アカウント</summary><ul>{accounts}</ul>
<p>ブラウザにパスワードを保存しておくと、ゲームと同じように選ぶだけでログインできます。</p></details>"""
    return page("ログイン", body)


def orders_html(account):
    rows = "".join(
        f'<li><span><code>#{oid}</code> ・ {html.escape(o["item"])}</span><a href="/orders/{oid}">詳細</a></li>'
        for oid, o in OWN_ORDERS[account].items()
    )
    return page("注文履歴", f'<h1>注文履歴（{ACCOUNTS[account]["label"]}）</h1><ul class="list">{rows}</ul>', account)


def order_detail_html(account, order_id: int):
    # 画面は枠だけを返し、中身は JavaScript が /api/orders/{id} から取得する（よくあるSPAの形）。
    body = f"""<h1>注文詳細</h1>
<div class="card" id="detail" data-id="{order_id}"><p class="muted">読み込み中…</p></div>
<p><a href="/orders">注文履歴へ戻る</a></p>
<script src="/static/order.js"></script>"""
    return page("注文詳細", body, account)


# ---------------------------------------------------------------------------
# サーバー本体
# ---------------------------------------------------------------------------

class Lab:
    def __init__(self, fixed: bool = False):
        self.fixed = fixed
        self.sessions: dict[str, str] = {}

    def new_session(self, account: str) -> str:
        token = secrets.token_hex(16)
        self.sessions[token] = account
        return token


class Handler(BaseHTTPRequestHandler):
    server_version = "practice-shop/1.0"
    sys_version = ""
    lab: Lab  # make_server() で設定

    # ---- 共通 ----
    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    def account(self) -> str | None:
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        cookie = SimpleCookie()
        try:
            cookie.load(raw)
        except Exception:
            return None
        morsel = cookie.get("session")
        return self.lab.sessions.get(morsel.value) if morsel else None

    def send(self, status: int, body: str = "", ctype: str = "text/html; charset=utf-8", headers=None):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or []):
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_json(self, status: int, obj):
        self.send(status, json.dumps(obj, ensure_ascii=False, indent=2), "application/json; charset=utf-8")

    def redirect(self, location: str, headers=None):
        self.send(HTTPStatus.FOUND, "", headers=[("Location", location), *(headers or [])])

    def error_page(self, status: int, message: str):
        self.send(status, page(str(status), f'<h1 class="code">{status}</h1><p>{html.escape(message)}</p>', self.account()))

    # ---- GET ----
    def do_GET(self):
        path = urlsplit(self.path).path
        acc = self.account()

        if path == "/":
            return self.send(200, home_html(acc))
        if path in ("/yes-no", "/yes-no/"):
            return self.send(200, YESNO_PAGE.read_text(encoding="utf-8"))
        if path.startswith("/static/"):
            return self.static(path[len("/static/"):])
        if path == "/login":
            return self.send(200, login_html())
        if path == "/logout":
            raw = self.headers.get("Cookie") or ""
            cookie = SimpleCookie()
            try:
                cookie.load(raw)
                if "session" in cookie:
                    self.lab.sessions.pop(cookie["session"].value, None)
            except Exception:
                pass
            return self.redirect("/", [("Set-Cookie", "session=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax")])

        if path == "/orders" or path.startswith("/orders/") or path.startswith("/api/"):
            if not acc:
                if path.startswith("/api/"):
                    return self.send_json(401, {"error": "Unauthorized"})
                return self.error_page(401, "ログインしてください。")

        if path == "/orders":
            return self.send(200, orders_html(acc))

        if path.startswith("/orders/"):
            tail = path[len("/orders/"):]
            if tail.isdigit():
                return self.send(200, order_detail_html(acc, int(tail)))
            return self.error_page(404, "ページが見つかりません。")

        if path.startswith("/api/orders/"):
            tail = path[len("/api/orders/"):]
            if not tail.isdigit():
                return self.send_json(404, {"error": "Not Found"})
            owner, data = find_order(int(tail))
            if data is None:
                return self.send_json(404, {"error": "Not Found"})
            # ===== 学習用の脆弱性 =====
            # 本来は「注文の持ち主」と「ログイン中のユーザー」が一致するかを確認すべきところ、
            # その確認をしていない（IDOR）。--fixed で起動すると確認が入る。
            if self.lab.fixed and owner != acc:
                return self.send_json(403, {"error": "Forbidden"})
            return self.send_json(200, data)

        return self.error_page(404, "ページが見つかりません。")

    do_HEAD = do_GET

    # ---- POST ----
    def do_POST(self):
        path = urlsplit(self.path).path
        if path != "/login":
            return self.error_page(405, "この操作はできません。")
        length = int(self.headers.get("Content-Length") or 0)
        if length > 10_000:
            return self.error_page(400, "リクエストが大きすぎます。")
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        email = (form.get("email") or [""])[0].strip()
        password = (form.get("password") or [""])[0]
        for key, acc in ACCOUNTS.items():
            if secrets.compare_digest(acc["email"], email) and secrets.compare_digest(acc["password"], password):
                token = self.lab.new_session(key)
                return self.redirect("/orders", [("Set-Cookie", f"session={token}; Path=/; HttpOnly; SameSite=Lax")])
        return self.send(200, login_html("メールアドレスまたはパスワードが違います", email))

    # ---- 静的ファイル ----
    def static(self, name: str):
        target = (STATIC_DIR / name).resolve()
        if STATIC_DIR not in target.parents or not target.is_file():
            return self.error_page(404, "ページが見つかりません。")
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".json": "application/json; charset=utf-8",
        }.get(target.suffix, "application/octet-stream")
        self.send(200, target.read_text(encoding="utf-8"), ctype)


def make_server(host: str, port: int, fixed: bool = False) -> ThreadingHTTPServer:
    handler = type("LabHandler", (Handler,), {"lab": Lab(fixed=fixed)})
    return ThreadingHTTPServer((host, port), handler)


def main(argv=None):
    ap = argparse.ArgumentParser(description="BugHunterSim 練習ラボ（練習ページと練習ショップ）")
    ap.add_argument("--host", default="127.0.0.1", help="待ち受けるアドレス（初期値: 127.0.0.1）")
    ap.add_argument("--port", type=int, default=8000, help="ポート番号（初期値: 8000）")
    ap.add_argument("--fixed", action="store_true", help="IDORを修正した状態で起動する")
    args = ap.parse_args(argv)

    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("注意: 127.0.0.1 以外で待ち受けています。この練習ショップにはわざと脆弱性があります。"
              "信頼できないネットワークに公開しないでください。", file=sys.stderr)

    httpd = make_server(args.host, args.port, args.fixed)
    url = f"http://{args.host}:{args.port}/"
    print("BugHunterSim 練習ラボを起動しました。")
    print(f"  練習ショップ : {url}")
    print(f"  練習ページ   : {url}yes-no")
    print(f"  モード       : {'修正済み（--fixed）' if args.fixed else '脆弱性あり'}")
    print("  テスト用アカウント:")
    for a in ACCOUNTS.values():
        print(f"    {a['label']}  {a['email']} / {a['password']}")
    print("止めるときは Ctrl+C を押してください。")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n停止しました。")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
