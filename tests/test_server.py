"""練習ラボの動作確認（python3 -m unittest で実行）"""

import json
import sys
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server  # noqa: E402


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class LabTest(unittest.TestCase):
    fixed = False

    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server("127.0.0.1", 0, fixed=cls.fixed)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.opener = urllib.request.build_opener(NoRedirect)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def req(self, method, path, body=None, cookie=None):
        data = urllib.parse.urlencode(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method)
        if cookie:
            r.add_header("Cookie", cookie)
        try:
            with self.opener.open(r) as res:
                return res.status, dict(res.headers), res.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read().decode()

    def login(self, key):
        acc = server.ACCOUNTS[key]
        st, h, _ = self.req("POST", "/login", {"email": acc["email"], "password": acc["password"]})
        self.assertEqual(st, 302)
        self.assertEqual(h["Location"], "/orders")
        return h["Set-Cookie"].split(";")[0]

    def test_pages(self):
        for path in ("/", "/login", "/yes-no", "/static/style.css", "/static/order.js"):
            st, _, _ = self.req("GET", path)
            self.assertEqual(st, 200, path)

    def test_yesno_has_ten_questions(self):
        _, _, body = self.req("GET", "/yes-no")
        start = body.index("const Q = ") + len("const Q = ")
        q, _ = json.JSONDecoder().raw_decode(body[start:])
        self.assertEqual(len(q), 10)

    def test_static_traversal_blocked(self):
        st, _, _ = self.req("GET", "/static/../server.py")
        self.assertEqual(st, 404)

    def test_wrong_password(self):
        st, _, body = self.req("POST", "/login", {"email": "tester.a@shoptest.example", "password": "x"})
        self.assertEqual(st, 200)
        self.assertIn("メールアドレスまたはパスワードが違います", body)

    def test_requires_login(self):
        self.assertEqual(self.req("GET", "/orders")[0], 401)
        self.assertEqual(self.req("GET", "/api/orders/1042")[0], 401)

    def test_own_order(self):
        ck = self.login("a")
        st, _, body = self.req("GET", "/api/orders/1042", cookie=ck)
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["user"], "tester_a")
        self.assertEqual(self.req("GET", "/api/orders/9999", cookie=ck)[0], 404)

    def test_cross_account(self):
        ck = self.login("a")
        st, _, body = self.req("GET", "/api/orders/1045", cookie=ck)  # テストBの注文
        if self.fixed:
            self.assertEqual(st, 403)
        else:
            self.assertEqual(st, 200)
            self.assertEqual(json.loads(body)["user"], "tester_b")

    def test_logout(self):
        ck = self.login("b")
        st, h, _ = self.req("GET", "/logout", cookie=ck)
        self.assertEqual(st, 302)
        self.assertEqual(self.req("GET", "/orders", cookie=ck)[0], 401)


class FixedLabTest(LabTest):
    fixed = True


if __name__ == "__main__":
    unittest.main()
