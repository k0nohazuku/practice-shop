// 注文詳細画面: /api/orders/{id} から中身を取得して表示する
(function () {
  const box = document.getElementById("detail");
  if (!box) return;
  const id = box.dataset.id;
  const esc = (v) => String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  fetch("/api/orders/" + encodeURIComponent(id), { credentials: "same-origin" })
    .then(async (res) => {
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        box.innerHTML = `<p><b class="code">${res.status}</b> ${esc(data.error || "")}</p>`;
        return;
      }
      box.innerHTML = `<dl>
        <dt>注文番号</dt><dd><code>#${esc(data.id)}</code></dd>
        <dt>注文者</dt><dd>${esc(data.name)}<br><code class="muted">${esc(data.user)}</code></dd>
        <dt>商品</dt><dd>${esc(data.item)}</dd>
        <dt>金額</dt><dd>¥${Number(data.total).toLocaleString("ja-JP")}</dd>
        <dt>注文日</dt><dd>${esc(data.date)}</dd>
        <dt>配送先</dt><dd>${esc(data.ship_to)}</dd></dl>`;
    })
    .catch(() => { box.innerHTML = "<p>読み込みに失敗しました。</p>"; });
})();
