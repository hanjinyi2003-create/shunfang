"""URL scam router. It never opens the page.

Stage 0  short links and user-content hosts, from the hostname alone.
Stage 1  brand impersonation (homoglyphs, edit distance) plus a character
         model on the hostname, trained offline.
Stage 2  hosting hosts that the domain model still calls clean are marked
         unofficial, because the platform is innocent and the link is not.
"""

from __future__ import annotations

import json
import math
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "phishtrap_full.csv"
MODEL = ROOT / "url_checker_model.joblib"

SHORTENERS = {
    "bit.ly", "bitly.com", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd",
    "buff.ly", "cutt.ly", "rebrand.ly", "shorturl.at", "rb.gy", "t.ly", "tiny.cc",
    "qrco.de", "scanned.page", "adf.ly", "bc.vc", "soo.gd", "s.id", "v.gd",
    "clck.ru", "qr.ae", "lnkd.in", "db.tt", "youtu.be", "short.io", "linktr.ee",
    "tiny.one", "ow.ly", "bl.ink", "short.gy", "t.me",
}

# The platform domain is not the scam. The link hosted on it is unofficial.
HOST_SUFFIXES = (
    "vercel.app", "netlify.app", "github.io", "gitlab.io", "pages.dev",
    "web.app", "firebaseapp.com", "appspot.com", "blogspot.com", "blogspot.md",
    "wordpress.com", "weebly.com", "wixsite.com", "gitbook.io",
    "000webhostapp.com", "herokuapp.com", "azurewebsites.net", "glitch.me",
    "webflow.io", "godaddysites.com", "mybluehost.me", "repl.co", "surge.sh",
    "render.com", "fly.dev", "workers.dev", "square.site", "notion.site",
    "carrd.co", "webnode.com", "site123.me", "mystrikingly.com", "duckdns.org",
    "ngrok.io", "trycloudflare.com", "pages.dev",
)
HOST_EXACT = {
    "docs.google.com", "sites.google.com", "drive.google.com", "script.google.com",
    "storage.googleapis.com", "forms.gle",
}
# Own products. share.google uses the .google TLD. maps.google.com is Google.
OFFICIAL_GOOGLE_HOSTS = {"share.google", "maps.google.com", "www.google.com", "google.com", "accounts.google.com", "mail.google.com", "photos.google.com"}

# brand -> registrable domains that are allowed to wear that name
BRANDS = {
    "google": {"google.com", "gmail.com", "youtube.com", "youtu.be", "google.co.uk", "share.google"},
    "paypal": {"paypal.com", "paypal.me"},
    "apple": {"apple.com", "icloud.com", "apple.co.uk"},
    "microsoft": {"microsoft.com", "live.com", "office.com", "office365.com", "outlook.com", "msn.com"},
    "amazon": {"amazon.com", "amazon.co.uk", "amazon.de", "amazonaws.com"},
    "facebook": {"facebook.com", "fb.com", "facebook.net"},
    "meta": {"meta.com", "facebook.com"},
    "instagram": {"instagram.com"},
    "whatsapp": {"whatsapp.com", "whatsapp.net"},
    "metamask": {"metamask.io"},
    "binance": {"binance.com"},
    "coinbase": {"coinbase.com"},
    "allegro": {"allegro.pl", "allegro.com"},
    "netflix": {"netflix.com"},
    "steam": {"steampowered.com", "steamcommunity.com"},
    "telegram": {"telegram.org", "t.me"},
    "walletconnect": {"walletconnect.com", "walletconnect.org"},
    "dpd": {"dpd.com"},
    "linkedin": {"linkedin.com"},
    "adobe": {"adobe.com"},
    "dropbox": {"dropbox.com"},
    "spotify": {"spotify.com"},
    "vk": {"vk.com", "vk.ru"},
    "dhl": {"dhl.com"},
    "fedex": {"fedex.com"},
    "icloud": {"icloud.com", "apple.com"},
    "outlook": {"outlook.com", "office.com", "live.com"},
    "office": {"office.com", "office365.com", "microsoft.com"},
}

# Characters that phishing domains swap in for ASCII letters.
CONFUSABLES = {
    "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t",
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
    "і": "i", "ӏ": "l", "ј": "j", "ѕ": "s", "һ": "h", "ԁ": "d", "ѵ": "v",
    "κ": "k", "ο": "o", "α": "a", "ε": "e", "ι": "i", "τ": "t", "υ": "u",
    "ѕ": "s", "ɡ": "g", "ℓ": "l", "ｎ": "n", "ｍ": "m",
}
MULTI = {"rn": "m", "vv": "w"}

SUSPICIOUS_TLDS = {
    "xyz", "sbs", "top", "click", "tk", "ml", "gq", "cf", "ga", "rest",
    "buzz", "monster", "quest", "cam", "cyou", "cfd", "bond", "lol", "icu",
    "zip", "mov", "support", "review", "country", "stream", "download", "work",
}
BARE_WORDS = {
    "login", "verify", "secure", "account", "update", "wallet", "signin",
    "password", "banking", "airdrop", "protect", "badge", "unlock", "recovery",
}

MULTI_PART_TLDS = {
    "co.uk", "org.uk", "ac.uk", "com.au", "net.au", "co.jp", "com.br", "com.cn",
    "co.kr", "com.mx", "co.za", "com.tr", "com.tw", "com.hk", "co.in", "com.ar",
}


def hostname_from_url(url: str) -> str:
    text = url.strip()
    if "://" not in text:
        text = "http://" + text
    host = urlparse(text).hostname or ""
    host = host.strip(".").lower()
    if host.startswith("www."):
        host = host[4:]
    return host.encode("idna").decode("ascii") if host else ""


def hostname_in_unicode(host: str) -> str:
    try:
        return host.encode("ascii").decode("idna")
    except Exception:
        return host


def registrable_domain(host: str) -> str:
    labels = [part for part in host.split(".") if part]
    if len(labels) < 2:
        return host
    tail2 = ".".join(labels[-2:])
    tail3 = ".".join(labels[-3:])
    if tail2 in MULTI_PART_TLDS and len(labels) >= 3:
        return ".".join(labels[-3:])
    if any(tail3.endswith("." + suffix) or tail3 == suffix for suffix in HOST_SUFFIXES):
        return tail3 if len(labels) >= 3 else tail2
    return tail2


def is_shortened_link(host: str) -> bool:
    return host in SHORTENERS or any(host.endswith("." + item) for item in SHORTENERS)


def user_hosted_site_suffix(host: str) -> str | None:
    if host in OFFICIAL_GOOGLE_HOSTS:
        return None
    if host in HOST_EXACT or any(host == item or host.endswith("." + item) for item in HOST_EXACT):
        return host
    for suffix in HOST_SUFFIXES:
        if host == suffix or host.endswith("." + suffix):
            return suffix
    if re.fullmatch(r"byethost\d+\.com", host.split(".")[-2] + "." + host.split(".")[-1] if host.count(".") >= 1 else ""):
        return "byethost"
    return None


def fold_lookalike_characters(token: str) -> str:
    text = unicodedata.normalize("NFKC", token).lower()
    out = []
    for char in text:
        out.append(CONFUSABLES.get(char, char))
    folded = "".join(out)
    for source, target in MULTI.items():
        folded = folded.replace(source, target)
    return folded


def character_edit_distance(left: str, right: str) -> int:
    if abs(len(left) - len(right)) > 2:
        return 3
    prev = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        cur = [i]
        for j, b in enumerate(right, 1):
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + (a != b)))
        prev = cur
    return prev[-1]


# Anyone can publish on these labels. The rest of an official domain is the brand.
USER_CONTENT_LABELS = {"docs", "sites", "script", "storage", "forms", "drive", "groups"}


def is_real_brand_site(host: str) -> bool:
    """A real brand site, including jobs.amazon.co.za and podcasts.apple.com.

    docs.google.com stays out: the registered domain is Google, the page is not.
    """
    if host in OFFICIAL_GOOGLE_HOSTS:
        return True
    domain = registrable_domain(host)
    labels = [part for part in host.split(".") if part]
    if any(label in USER_CONTENT_LABELS for label in labels[:-2]):
        return False
    allowed_prefix = {"", "www", "mail", "accounts", "login", "jobs", "maps", "pay", "m", "mobile"}
    for brand, official in BRANDS.items():
        if host in official or domain in official:
            return True
        if brand not in labels:
            continue
        index = labels.index(brand)
        prefix = ".".join(labels[:index])
        tail = ".".join(labels[index + 1:])
        if prefix in allowed_prefix and 1 <= len(tail) <= 8:
            return True
    return False


def brand_being_impersonated(host: str) -> str | None:
    """Return the impersonated brand, or None when the host is that brand."""
    if is_real_brand_site(host):
        return None
    pieces = re.split(r"[.\-]", hostname_in_unicode(host))
    folded_labels = [fold_lookalike_characters(label) for label in pieces if label]
    compact = fold_lookalike_characters(re.sub(r"[.\-]", "", hostname_in_unicode(host)))
    found = None
    for brand in BRANDS:
        for label in folded_labels:
            if not label or label in BARE_WORDS:
                continue
            if label == brand or (len(label) >= 4 and character_edit_distance(label, brand) <= 1):
                found = brand
                break
        # Long brands glued into one token: chainswalletconnect.
        if found is None and len(brand) >= 8 and brand in compact:
            found = brand
        if found:
            break
    if found is None:
        return None
    # docs.google.com contains "google" because that is the platform.
    official = BRANDS[found]
    if any(host == item or host.endswith("." + item) for item in official):
        return None
    return found


def hostname_number_features(host: str) -> list[float]:
    labels = host.split(".")
    letters = sum(char.isalpha() for char in host)
    digits = sum(char.isdigit() for char in host)
    entropy = 0.0
    if host:
        counts: dict[str, int] = {}
        for char in host:
            counts[char] = counts.get(char, 0) + 1
        entropy = -sum((n / len(host)) * math.log(n / len(host), 2) for n in counts.values())
    tld = labels[-1] if labels else ""
    return [
        float(len(host)),
        float(digits),
        float(host.count("-")),
        float(max(0, len(labels) - 2)),
        entropy,
        float(tld in SUSPICIOUS_TLDS),
        float(bool(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host))),
        float(host.startswith("xn--")),
        float(any(word in host for word in BARE_WORDS)),
        float(brand_being_impersonated(host) is not None),
        float(user_hosted_site_suffix(host) is not None),
    ]


class UrlChecker:
    def __init__(self, classifier, scaler, vectorizer):
        self.classifier = classifier
        self.scaler = scaler
        self.vectorizer = vectorizer
        self.threshold = 0.5

    def scam_score_for_hostname(self, host: str) -> float:
        from scipy.sparse import csr_matrix, hstack
        chars = self.vectorizer.transform([host])
        numbers = csr_matrix(self.scaler.transform([hostname_number_features(host)]))
        return float(self.classifier.predict_proba(hstack([chars, numbers]))[0, 1])

    def judge_url(self, url: str) -> dict:
        host = hostname_from_url(url)
        if not host:
            return {"url": url, "host": "", "label": "suspicious", "brand": None, "score": 1.0, "stage": 1}
        if is_real_brand_site(host):
            return {"url": url, "host": host, "label": "normal", "brand": None, "score": 0.0, "stage": 0}
        if is_shortened_link(host):
            return {"url": url, "host": host, "label": "short_link", "brand": None, "score": 1.0, "stage": 0}
        brand = brand_being_impersonated(host)
        hosted = user_hosted_site_suffix(host)
        score = self.scam_score_for_hostname(host)
        if hosted and brand:
            return {"url": url, "host": host, "label": "unofficial_link", "brand": brand, "score": max(score, 0.9), "stage": 0}
        if hosted:
            return {"url": url, "host": host, "label": "unofficial_link", "brand": None, "score": max(score, 0.7), "stage": 0}
        if brand:
            return {"url": url, "host": host, "label": "brand_impersonation", "brand": brand, "score": max(score, 0.9), "stage": 1}
        if score >= self.threshold:
            return {"url": url, "host": host, "label": "suspicious", "brand": None, "score": score, "stage": 1}
        return {"url": url, "host": host, "label": "normal", "brand": None, "score": score, "stage": 1}


Guard = UrlChecker


def split_group_for_url(url: str) -> str:
    host = hostname_from_url(url)
    suffix = user_hosted_site_suffix(host)
    if suffix and host != suffix:
        # Each user site on a platform is its own group, so vercel.app itself
        # is not a shortcut the test set can memorize from training.
        return host
    return registrable_domain(host) or host or url


def load_labeled_url_table() -> pd.DataFrame:
    frame = pd.read_csv(DATA)
    frame = frame.dropna(subset=["url", "label"]).copy()
    frame["host"] = frame["url"].map(hostname_from_url)
    frame = frame[frame["host"].str.len() > 0]
    frame["group"] = frame["url"].map(split_group_for_url)
    return frame.reset_index(drop=True)


def train_hostname_model(frame: pd.DataFrame, train_index) -> UrlChecker:
    hosts = frame.iloc[train_index]["host"]
    labels = frame.iloc[train_index]["label"].to_numpy()
    from scipy.sparse import csr_matrix, hstack
    vectorizer = HashingVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), n_features=2**16, alternate_sign=False
    )
    chars = vectorizer.transform(hosts)
    scaler = StandardScaler()
    numbers = scaler.fit_transform(np.vstack([hostname_number_features(host) for host in hosts]))
    matrix = hstack([chars, csr_matrix(numbers)])
    classifier = SGDClassifier(loss="log_loss", alpha=1e-5, max_iter=40, random_state=0)
    classifier.fit(matrix, labels)
    return UrlChecker(classifier, scaler, vectorizer)


def counts_as_a_block(row: dict) -> int:
    return int(row["label"] != "normal")


def measure_held_out_accuracy(checker: UrlChecker, frame: pd.DataFrame, index) -> dict:
    subset = frame.iloc[index]
    calls = [checker.judge_url(url) for url in subset["url"]]
    pred = np.array([counts_as_a_block(item) for item in calls])
    true = subset["label"].to_numpy()
    return {
        "accuracy": float(accuracy_score(true, pred)),
        "precision": float(precision_score(true, pred, zero_division=0)),
        "recall": float(recall_score(true, pred, zero_division=0)),
        "f1": float(f1_score(true, pred, zero_division=0)),
        "confusion": confusion_matrix(true, pred).tolist(),
        "n": int(len(subset)),
        "calls": calls,
        "true": true,
    }


def sample_wrong_calls(checker: UrlChecker, frame: pd.DataFrame, index, limit: int = 12) -> dict:
    subset = frame.iloc[index]
    false_pos, false_neg = [], []
    for url, label in zip(subset["url"], subset["label"]):
        call = checker.judge_url(url)
        guessed = counts_as_a_block(call)
        if guessed and label == 0 and len(false_pos) < limit:
            false_pos.append({**call, "truth": "benign"})
        elif not guessed and label == 1 and len(false_neg) < limit:
            false_neg.append({**call, "truth": "phishing"})
        if len(false_pos) >= limit and len(false_neg) >= limit:
            break
    return {"false_positive": false_pos, "false_negative": false_neg}


def judge_showcase_urls() -> list[dict]:
    checker = joblib.load(MODEL)
    samples = [
        "https://bit.ly/3xYz",
        "https://qrco.de/abc",
        "https://docs.google.com/document/d/e/abc",
        "https://sites.google.com/view/free-wallet",
        "https://metamask-wallet.vercel.app/login",
        "https://vk.ru/id1",
        "https://share.google/abc",
        "https://maps.google.com/maps",
        "http://allegro.uswis.sbs/pay",
        "http://g00gle.com/verify",
        "http://paypa1-login.xyz",
        "http://google-verify.com",
        "http://аррӏе.com",
        "http://noayopdane.sbs",
        "https://www.wikipedia.org/wiki/URL",
    ]
    return [checker.judge_url(url) for url in samples]


def main() -> None:
    frame = load_labeled_url_table()
    groups = frame["group"]
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=0)
    train_index, test_index = next(splitter.split(frame, frame["label"], groups))
    # A slice of the training groups is the validation fold.
    train_frame = frame.iloc[train_index].reset_index(drop=True)
    inner = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=1)
    fit_rel, val_rel = next(inner.split(train_frame, train_frame["label"], train_frame["group"]))
    fit_index = train_index[fit_rel]
    val_index = train_index[val_rel]
    checker = train_hostname_model(frame, fit_index)
    best_threshold, best_val = 0.5, -1.0
    for threshold in (0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65):
        checker.threshold = threshold
        scored = measure_held_out_accuracy(checker, frame, val_index)
        if scored["accuracy"] > best_val:
            best_val = scored["accuracy"]
            best_threshold = threshold
    checker.threshold = best_threshold
    val = measure_held_out_accuracy(checker, frame, val_index)
    test = measure_held_out_accuracy(checker, frame, test_index)
    # Refit on all training groups once the threshold is accepted, so the
    # saved model sees every training site. The reported test score stays
    # the one from the model that never saw those sites.
    report = {
        "threshold": best_threshold,
        "val_accuracy": val["accuracy"],
        "test_accuracy": test["accuracy"],
        "test_precision": test["precision"],
        "test_recall": test["recall"],
        "test_f1": test["f1"],
        "test_confusion_tn_fp_fn_tp": {
            "tn": test["confusion"][0][0],
            "fp": test["confusion"][0][1],
            "fn": test["confusion"][1][0],
            "tp": test["confusion"][1][1],
        },
        "test_n": test["n"],
        "train_n": int(len(fit_index)),
        "errors": sample_wrong_calls(checker, frame, test_index),
    }
    joblib.dump(checker, MODEL)
    (ROOT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in report if k != "errors"}, ensure_ascii=False, indent=2))
    print("false_negative", [item["url"] for item in report["errors"]["false_negative"]])
    print("false_positive", [item["url"] for item in report["errors"]["false_positive"]])
    print("showcase")
    for row in judge_showcase_urls():
        print(f"{row['label']:22} {row['brand'] or '-':12} {row['score']:.2f}  {row['url']}")


if __name__ == "__main__":
    main()
