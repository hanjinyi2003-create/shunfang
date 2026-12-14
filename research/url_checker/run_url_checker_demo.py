"""One-page demo. It never opens the URL."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import joblib

from check_url import MODEL, Guard  # noqa: F401  (pickle looks up Guard on __main__)

CHECKER = joblib.load(MODEL)

LABELS = {
    "short_link": "Short link",
    "unofficial_link": "Unofficial link",
    "normal": "Normal",
    "brand_impersonation": "Scam domain",
    "suspicious": "Suspicious",
}

PAGE = """<!doctype html>
<meta charset="utf-8">
<title>URL checker</title>
<style>
  body { font: 16px/1.5 system-ui, sans-serif; max-width: 640px; margin: 48px auto; padding: 0 16px; color: #1a1a1a; }
  h1 { font-size: 22px; font-weight: 600; margin: 0 0 16px; }
  form { display: flex; gap: 8px; }
  input { flex: 1; font: inherit; padding: 10px 12px; border: 1px solid #ccc; border-radius: 8px; }
  button { font: inherit; padding: 10px 16px; border: 0; border-radius: 8px; background: #1a1a1a; color: #fff; cursor: pointer; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 20px; }
  .chips button { background: #f2f2f2; color: #1a1a1a; }
  .card { border: 1px solid #e5e5e5; border-radius: 12px; padding: 16px 18px; display: none; }
  .card.show { display: block; }
  .tag { display: inline-block; font-weight: 600; padding: 2px 10px; border-radius: 999px; background: #f3f3f3; }
  .tag.normal { background: #e7f6ec; color: #146c2e; }
  .tag.bad { background: #fde8e8; color: #9b1c1c; }
  .meta { margin: 10px 0 0; color: #444; }
</style>
<h1>URL checker</h1>
<form id="f">
  <input id="q" placeholder="Paste a URL" autocomplete="off">
  <button type="submit">Check</button>
</form>
<div class="chips" id="chips"></div>
<div class="card" id="card">
  <div class="tag" id="tag"></div>
  <p class="meta" id="meta"></p>
</div>
<script>
const samples = [
  "https://bit.ly/3xYz",
  "https://docs.google.com/document/d/abc",
  "https://metamask-wallet.vercel.app/login",
  "https://share.google/abc",
  "http://g00gle.com/verify",
  "http://paypa1-login.xyz",
  "https://www.wikipedia.org"
];
const chips = document.getElementById("chips");
samples.forEach(url => {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = url.replace(/^https?:\\/\\//, "").split("/")[0];
  b.onclick = () => { document.getElementById("q").value = url; run(url); };
  chips.appendChild(b);
});
async function run(url) {
  const res = await fetch("/api/judge", {method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({url})});
  const row = await res.json();
  const card = document.getElementById("card");
  const tag = document.getElementById("tag");
  tag.textContent = row.label_en;
  tag.className = "tag " + (row.label === "normal" ? "normal" : "bad");
  const bits = [row.host || "unparsed host"];
  if (row.brand) bits.push("impersonates " + row.brand);
  bits.push("score " + row.score.toFixed(2));
  document.getElementById("meta").textContent = bits.join(" · ");
  card.classList.add("show");
}
document.getElementById("f").onsubmit = (e) => { e.preventDefault(); run(document.getElementById("q").value.trim()); };
</script>
"""


class UrlCheckerRequestHandler(BaseHTTPRequestUrlCheckerRequestHandler):
    def do_GET(self):
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        row = CHECKER.judge_url(str(payload.get("url", "")))
        row["label_en"] = LABELS.get(row["label"], row["label"])
        body = json.dumps(row, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        return


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8765), UrlCheckerRequestHandler)
    print("http://127.0.0.1:8765", flush=True)
    server.serve_forever()
