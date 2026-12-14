"""Export the URL checker weights and check that a from-scratch scorer matches them."""

from __future__ import annotations

import base64
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_url  # noqa: E402

sys.modules["__main__"].Guard = check_url.Guard
import joblib  # noqa: E402

N_FEATURES = 2**16


def murmurhash3_32(data: bytes, seed: int = 0) -> int:
    c1, c2 = 0xCC9E2D51, 0x1B873593
    h = seed & 0xFFFFFFFF
    blocks = len(data) // 4
    for i in range(blocks):
        k = int.from_bytes(data[i * 4 : (i + 1) * 4], "little")
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    tail = data[blocks * 4 :]
    k = 0
    if len(tail) >= 3:
        k ^= tail[2] << 16
    if len(tail) >= 2:
        k ^= tail[1] << 8
    if len(tail) >= 1:
        k ^= tail[0]
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        k = (k * c2) & 0xFFFFFFFF
        h ^= k
    h ^= len(data)
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & 0xFFFFFFFF
    h ^= h >> 16
    if h >= 0x80000000:
        h -= 0x100000000
    return h


def character_pieces(text: str) -> list[str]:
    grams: list[str] = []
    for word in text.split():
        padded = f" {word} "
        for n in (3, 4, 5):
            offset = 0
            grams.append(padded[offset : offset + n])
            while offset + n < len(padded):
                offset += 1
                grams.append(padded[offset : offset + n])
            if offset == 0:
                break
    return grams


def hashed_character_counts(host: str) -> dict[int, float]:
    counts: dict[int, float] = {}
    for gram in character_pieces(host.lower()):
        hashed = murmurhash3_32(gram.encode("utf-8"))
        if hashed == -2147483648:
            index = (2147483647 - (N_FEATURES - 1)) % N_FEATURES
        else:
            index = abs(hashed) % N_FEATURES
        counts[index] = counts.get(index, 0.0) + 1.0
    return counts


def scam_score_from_weights(model, host: str) -> float:
    counts = hashed_character_counts(host)
    norm = math.sqrt(sum(value * value for value in counts.values()))
    coef = model.classifier.coef_.ravel()
    total = float(model.classifier.intercept_[0])
    if norm > 0:
        for index, value in counts.items():
            total += float(coef[index]) * (value / norm)
    numbers = model.scaler.transform([check_url.hostname_number_features(host)])[0]
    for index, value in enumerate(numbers):
        total += float(coef[N_FEATURES + index]) * float(value)
    return 1.0 / (1.0 + math.exp(-total))


def main() -> None:
    model = joblib.load(HERE / "url_checker_model.joblib")
    hosts = [
        "g00gle.com",
        "whatsapp.com",
        "whats-app.com",
        "wikipedia.org",
        "noayopdane.sbs",
        "paypa1-login.xyz",
        "metamask-wallet.vercel.app",
        "docs.google.com",
        "login.yahoo.com",
        "xn--80ak6aa92e.com",
    ]
    worst = 0.0
    for host in hosts:
        left = scam_score_from_weights(model, host)
        right = model.scam_score_for_hostname(host)
        worst = max(worst, abs(left - right))
    if worst > 1e-6:
        raise SystemExit(f"score mismatch {worst}")
    coef = np.ascontiguousarray(model.classifier.coef_.ravel(), dtype="<f8")
    payload = {
        "threshold": model.threshold,
        "intercept": float(model.classifier.intercept_[0]),
        "mean": [float(value) for value in model.scaler.mean_],
        "scale": [float(value) for value in model.scaler.scale_],
        "coef_b64": base64.b64encode(coef.tobytes()).decode("ascii"),
    }
    out = HERE.parents[1] / "shunfang" / "public" / "model" / "url_model.json"
    out.write_text(json.dumps(payload), encoding="utf-8")
    print(f"wrote {out} bytes {out.stat().st_size} worst {worst:.2e}")
    for url in [
        "https://bit.ly/3xYz",
        "https://docs.google.com/document/d/abc",
        "https://metamask-wallet.vercel.app/login",
        "https://share.google/abc",
        "http://g00gle.com/verify",
        "http://paypa1-login.xyz",
        "https://www.wikipedia.org",
        "www.whatsapp.com",
        "www.whats-app.com",
        "http://аррӏе.com",
    ]:
        row = model.judge_url(url)
        print(f"{row['label']:22} {row['brand'] or '-':12} {row['score']:.2f}  {row['host']}")


if __name__ == "__main__":
    main()
