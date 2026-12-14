#!/usr/bin/env python3
"""Train the on-device SMS / WhatsApp screen and the emotion ablation.

Labeled SMS: Mishra & Soni 2022 (the corpus Munoz & Islam 2025 expanded with an
LLM). The balanced 10,191-file was not reachable (Mendeley HTTP 403).

Normal-heavy test: 9,000 English messages from the NUS SMS Corpus, kept out of
threshold tuning. A separate 2,000 are used only to cap false alarms.

Emotion: PMI lexicon from GoEmotions (expressed affect) versus induced-affect
groups (urgency, threat, desire, authority). The shipped linear model is chosen
on the validation split. The locked test split is reported once.
"""

from __future__ import annotations

import csv
import html
import json
import math
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
DATA = Path("/tmp/smsdata")
OUT_DIR = ROOT / "shunfang" / "public" / "model"
LABELS = ["ham", "spam", "smishing"]

TOKEN_RE = re.compile(
    r"https?://\S+|www\.\S+|\d{4,}|[A-Za-z][A-Za-z0-9']*|[\u3400-\u9fff]",
    re.IGNORECASE,
)

RULES = {
    "qr": r"(扫描|扫.{0,4}码|二维码|qr ?code|scan (this|the) (qr|code))",
    "otp": r"(验证码|校验码|动态码|授权码|one[- ]time (password|pin|code)|verification code|\botp\b)",
    "link": r"(https?://|www\.|bit\.ly|wa\.me|t\.cn|点击链接|点此链接|点这个链接|tap the link|click (here|this link|the link))",
    "pay": r"(转账|汇款|转数快|收款码|付款链接|把钱转|wire transfer|gift cards?)",
    "freeze": r"(冻结|封锁|停用|异常登录|账号异常|户口异常|被盗|suspended|locked|unusual (activity|sign-?in)|compromised|disabled)",
    "urgency": r"(马上|立即|尽快|立刻|限时|过期|immediately|urgent|asap|act now|expires|expiring|within \d+ (hours|minutes|hour|minute))",
    "authority": r"(官方|客服|安全中心|警察|公安|海关|税务局|银行|政府|whatsapp|police|bank|hmrc|\birs\b|customer service|security team)",
    "bait": r"(中奖|奖金|消费券|补贴|领取奖|prize|winner|cash prize|you have won|claim your)",
}

STOP = {
    "the", "and", "for", "you", "your", "that", "this", "with", "have", "was", "are",
    "but", "not", "its", "from", "they", "just", "like", "what", "when", "who", "how",
    "all", "can", "get", "got", "has", "had", "his", "her", "she", "him", "our", "out",
    "about", "would", "could", "should", "there", "their", "them", "then", "than",
    "been", "were", "will", "dont", "did", "does", "doing", "into", "over", "also",
    "because", "really", "very", "more", "some", "any", "only", "even", "still",
    "people", "think", "know", "want", "going", "gonna", "yeah", "yes", "hey", "lol",
    "lmao", "omg", "im", "ive", "ill", "youre", "thats", "didnt", "cant", "wasnt",
    "http", "https", "www", "com", "org",
}

ZH_EXPRESSED = {
    "fear": ["害怕", "可怕", "恐慌", "吓死", "恐惧"],
    "nervousness": ["紧张", "焦虑", "不安", "心慌"],
    "anger": ["生气", "愤怒", "气死"],
    "annoyance": ["烦死", "讨厌", "受不了"],
    "joy": ["开心", "高兴", "快乐"],
    "excitement": ["激动", "兴奋"],
    "sadness": ["难过", "伤心", "想哭"],
    "grief": ["悲痛"],
    "surprise": ["没想到", "吓一跳"],
    "curiosity": ["好奇", "想知道"],
    "desire": ["好想", "渴望"],
    "caring": ["想你", "保重"],
    "gratitude": ["谢谢", "感谢", "多谢"],
    "love": ["爱你"],
    "remorse": ["对不起", "抱歉", "后悔"],
    "disappointment": ["失望", "好可惜"],
    "confusion": ["搞不懂", "糊涂"],
    "optimism": ["会好的"],
    "relief": ["放心了", "松了一口气"],
    "embarrassment": ["尴尬", "好丢脸"],
    "disgust": ["恶心"],
    "approval": ["做得好"],
    "admiration": ["佩服"],
    "pride": ["自豪"],
    "realization": ["原来如此"],
    "amusement": ["哈哈", "好笑"],
    "disapproval": ["不行"],
}

INDUCED = [
    {
        "name": "urgency",
        "zh": "紧迫",
        "terms": [
            "马上", "立即", "尽快", "立刻", "限时", "过期", "最后通牒", "逾期",
            "immediately", "urgent", "asap", "act now", "expires", "expiring",
            "last chance", "right away", "hurry", "final notice", "today only",
            "within 24",
        ],
    },
    {
        "name": "fear_threat",
        "zh": "恐惧威胁",
        "terms": [
            "冻结", "封锁", "停用", "异常", "被盗", "起诉", "坐牢", "洗钱", "报案",
            "suspended", "locked", "unusual activity", "unauthorized", "compromised",
            "legal action", "penalty", "arrest", "identity theft", "fraud alert",
            "account closed", "verify your account",
        ],
    },
    {
        "name": "desire",
        "zh": "奖赏",
        "terms": [
            "中奖", "奖金", "领取", "返现", "补贴", "消费券", "免费送",
            "prize", "winner", "congratulations", "you have won", "reward", "bonus",
            "free gift", "claim your", "cash prize", "refund", "inheritance",
            "compensation",
        ],
    },
    {
        "name": "authority",
        "zh": "权威口吻",
        "terms": [
            "官方", "客服", "安全中心", "海关", "税务", "银行", "政府", "公安", "警察",
            "官方通知", "本行", "whatsapp", "police", "bank", "hmrc", "irs",
            "customer service", "security team", "support team",
        ],
    },
]

ZH_NAME = {
    "admiration": "钦佩",
    "amusement": "觉得好笑",
    "anger": "愤怒",
    "annoyance": "厌烦",
    "approval": "认可",
    "caring": "关切",
    "confusion": "困惑",
    "curiosity": "好奇",
    "desire": "想要",
    "disappointment": "失望",
    "disapproval": "反对",
    "disgust": "厌恶",
    "embarrassment": "尴尬",
    "excitement": "兴奋",
    "fear": "恐惧",
    "gratitude": "感激",
    "grief": "悲痛",
    "joy": "喜悦",
    "love": "爱",
    "nervousness": "紧张",
    "optimism": "乐观",
    "pride": "自豪",
    "realization": "恍然",
    "relief": "宽慰",
    "remorse": "懊悔",
    "sadness": "悲伤",
    "surprise": "惊讶",
}

BLOCK_SUB = (
    "nigger", "nigga", "faggot", "retard", "whore", "slut", "bitch", "cunt",
)

_TERM_RE: dict[str, re.Pattern[str]] = {}


def lower_ascii(text: str) -> str:
    return "".join(ch.lower() if "A" <= ch <= "Z" else ch for ch in text)


def restore_leet(piece: str) -> str:
    chars = list(piece)
    mapping = {"4": "a", "3": "e", "1": "i", "0": "o", "5": "s"}
    for index in range(1, len(chars) - 1):
        mapped = mapping.get(chars[index])
        left = chars[index - 1].lower()
        right = chars[index + 1].lower()
        if mapped and "a" <= left <= "z" and "a" <= right <= "z":
            chars[index] = mapped
    return "".join(chars)


def primary_tokens(text: str) -> list[str]:
    out: list[str] = []
    for match in TOKEN_RE.finditer(text):
        piece = match.group(0)
        low = piece.lower()
        if low.startswith("http://") or low.startswith("https://") or low.startswith("www."):
            out.append("url")
        elif piece[0].isdigit():
            out.append("num")
        elif "\u3400" <= piece <= "\u9fff":
            out.append(piece)
        else:
            out.append(restore_leet(piece).lower())
    return out


def analyzer(text: str) -> list[str]:
    toks = primary_tokens(text)
    grams = list(toks)
    grams.extend(f"{a} {b}" for a, b in zip(toks, toks[1:]))
    return grams


def norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", lower_ascii(text)).strip()


def term_count(text: str, term: str) -> int:
    hay = lower_ascii(text)
    if all(ord(ch) < 128 for ch in term):
        cre = _TERM_RE.get(term)
        if cre is None:
            cre = re.compile(r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])")
            _TERM_RE[term] = cre
        return len(cre.findall(hay))
    return hay.count(term)


def group_matrix(texts: list[str], groups: list[dict]) -> np.ndarray:
    matrix = np.zeros((len(texts), len(groups)), dtype=np.float64)
    for i, text in enumerate(texts):
        for j, group in enumerate(groups):
            total = 0
            for term in group["terms"]:
                count = term_count(text, term)
                if count:
                    total += min(count, 3)
            matrix[i, j] = math.log1p(total)
    return matrix


def rule_flags(text: str) -> dict[str, bool]:
    flags = {name: re.search(pattern, text, re.IGNORECASE) is not None for name, pattern in RULES.items()}
    flags["trap"] = bool(
        flags["qr"]
        or flags["otp"]
        or flags["pay"]
        or (flags["link"] and (flags["freeze"] or flags["urgency"] or flags["bait"] or flags["authority"]))
        or (flags["freeze"] and flags["authority"])
    )
    return flags


def load_mishra(path: Path) -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    with path.open(encoding="utf-8", errors="replace", newline="") as handle:
        for row in csv.DictReader(handle):
            label = (row.get("LABEL") or "").strip().lower()
            text = (row.get("TEXT") or "").strip()
            if label in LABELS and text:
                rows.append((text, label))
    return rows


def load_uci(path: Path) -> set[str]:
    keys: set[str] = set()
    with zipfile.ZipFile(path) as archive:
        name = [item for item in archive.namelist() if "readme" not in item.lower()][0]
        blob = archive.read(name)
    for encoding in ("utf-8", "latin-1"):
        try:
            raw = blob.decode(encoding)
            break
        except UnicodeDecodeError:
            raw = ""
    else:
        raw = blob.decode("utf-8", errors="replace")
    for line in raw.splitlines():
        if "\t" not in line:
            continue
        _label, text = line.split("\t", 1)
        keys.add(norm_key(text))
    return keys


def load_nus(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        blob = archive.read(archive.namelist()[0])
    xml = blob.decode("utf-8", errors="replace")
    return [html.unescape(piece).strip() for piece in re.findall(r"<text>(.*?)</text>", xml, flags=re.DOTALL)]


def dedupe_labeled(rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    buckets: dict[str, set[str]] = defaultdict(set)
    first: dict[str, tuple[str, str]] = {}
    for text, label in rows:
        key = norm_key(text)
        buckets[key].add(label)
        first.setdefault(key, (text, label))
    kept = []
    for key, labels in buckets.items():
        if len(labels) == 1:
            kept.append(first[key])
    return kept


def load_goemotions(paths: list[Path]) -> list[dict]:
    by_id: dict[str, dict] = {}
    emotions: list[str] = []
    for path in paths:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if not emotions:
                emotions = [name for name in (reader.fieldnames or []) if name in ZH_NAME]
            for row in reader:
                if (row.get("example_very_unclear") or "").strip().lower() in {"true", "1"}:
                    continue
                text = (row.get("text") or "").strip()
                if not text:
                    continue
                slot = by_id.setdefault(row["id"], {"text": text, **{name: 0 for name in emotions}})
                for name in emotions:
                    if row.get(name) == "1":
                        slot[name] = 1
    return [dict(item, _emotions=emotions) for item in by_id.values()]


def pmi_lexicon(comments: list[dict]) -> list[dict]:
    emotions = [name for name in ZH_NAME if name != "neutral"]
    doc_freq: Counter[str] = Counter()
    emo_df = {name: Counter() for name in emotions}
    emo_n = Counter()
    word_re = re.compile(r"[a-z]{3,}")
    n_docs = 0
    for comment in comments:
        words = set(word_re.findall(comment["text"].lower()))
        if not words:
            continue
        n_docs += 1
        doc_freq.update(words)
        for name in emotions:
            if comment.get(name):
                emo_n[name] += 1
                emo_df[name].update(words)
    groups = []
    for name in emotions:
        ranked = []
        base_n = emo_n[name]
        if base_n < 50:
            continue
        for word, hit in emo_df[name].items():
            if word in STOP:
                continue
            total = doc_freq[word]
            if hit < 12 or total < 40 or total > n_docs * 0.15:
                continue
            pmi = math.log((hit * n_docs) / (base_n * total))
            if pmi >= 0.7:
                ranked.append((pmi, word))
        ranked.sort(reverse=True)
        terms = [word for _pmi, word in ranked[:18]]
        for extra in ZH_EXPRESSED.get(name, []):
            if extra not in terms:
                terms.append(extra)
        if len(terms) >= 4:
            groups.append({"name": name, "zh": ZH_NAME[name], "terms": terms, "family": "strict"})
    return groups


def point_biserial(x: np.ndarray, y: np.ndarray) -> float:
    if x.std() < 1e-8 or y.std() < 1e-8:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def fit_clf(x, y) -> LogisticRegression:
    clf = LogisticRegression(
        max_iter=500,
        class_weight="balanced",
        solver="lbfgs",
        random_state=42,
    )
    clf.fit(x, y)
    return clf


def decide(proba: np.ndarray, t_smish: float, t_spam: float) -> np.ndarray:
    pred = np.zeros(len(proba), dtype=int)
    smish = proba[:, 2] >= t_smish
    spam = (~smish) & (proba[:, 1] >= t_spam) & (proba[:, 1] >= proba[:, 0])
    pred[spam] = 1
    pred[smish] = 2
    return pred


def pick_thresholds(proba_val, y_val, proba_calib) -> tuple[float, float]:
    pos = proba_val[y_val == 2, 2]
    best = ( -1.0, 0.5, 1.0)
    for t in np.linspace(0.08, 0.92, 43):
        recall = float((pos >= t).mean()) if len(pos) else 0.0
        fpr = float((proba_calib[:, 2] >= t).mean())
        if fpr <= 0.01 and recall >= best[0]:
            best = (recall, float(t), fpr)
    t_smish = best[1] if best[0] >= 0 else 0.5
    smish_val = proba_val[:, 2] >= t_smish
    best_spam = (-1.0, 0.5)
    for t in np.linspace(0.15, 0.9, 31):
        pred_spam_val = (~smish_val) & (proba_val[:, 1] >= t) & (proba_val[:, 1] >= proba_val[:, 0])
        pred_spam_cal = (proba_calib[:, 2] < t_smish) & (proba_calib[:, 1] >= t) & (proba_calib[:, 1] >= proba_calib[:, 0])
        if float(pred_spam_cal.mean()) > 0.02:
            continue
        y_hat = pred_spam_val.astype(int)
        # spam class is 1; score recall on true spam only, ignoring rows already called smishing
        true_spam = y_val == 1
        recall = float((y_hat[true_spam]).mean()) if true_spam.any() else 0.0
        if recall >= best_spam[0]:
            best_spam = (recall, float(t))
    return t_smish, best_spam[1]


def rates(y_true: np.ndarray, y_hat: np.ndarray) -> dict:
    out = {}
    for index, name in enumerate(LABELS):
        mask = y_true == index
        out[f"{name}Recall"] = float((y_hat[mask] == index).mean()) if mask.any() else None
        out[f"{name}Support"] = int(mask.sum())
    pred_smish = y_hat == 2
    if pred_smish.any():
        out["smishingPrecision"] = float((y_true[pred_smish] == 2).mean())
    else:
        out["smishingPrecision"] = None
    out["macroF1"] = float(f1_score(y_true, y_hat, labels=[0, 1, 2], average="macro", zero_division=0))
    out["hamAsSmishing"] = float(((y_true == 0) & (y_hat == 2)).sum() / max((y_true == 0).sum(), 1))
    out["hamAsAlert"] = float(((y_true == 0) & (y_hat > 0)).sum() / max((y_true == 0).sum(), 1))
    return out


def pool_fpr(y_hat: np.ndarray) -> dict:
    return {
        "asSmishing": float((y_hat == 2).mean()),
        "asSpam": float((y_hat == 1).mean()),
        "asAlert": float((y_hat > 0).mean()),
        "n": int(len(y_hat)),
    }


def stack_features(tfidf, strict, induced, kind: str):
    parts = []
    if kind != "lexicon":
        parts.append(tfidf)
    if kind in {"tfidf_strict", "lexicon"}:
        parts.append(strict)
    if kind in {"tfidf_induced", "lexicon"}:
        parts.append(induced)
    if len(parts) == 1:
        return parts[0]
    if hasattr(parts[0], "toarray"):
        base = parts[0]
        dense = [part if isinstance(part, np.ndarray) else part for part in parts[1:]]
        from scipy import sparse
        return sparse.hstack([base, *dense], format="csr")
    return np.hstack(parts)


def zscore_fit(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mean = matrix.mean(axis=0)
    std = matrix.std(axis=0)
    std = np.where(std < 1e-6, 1.0, std)
    keep = matrix.std(axis=0) >= 1e-6
    return mean, std, keep


def apply_z(matrix: np.ndarray, mean, std, keep) -> np.ndarray:
    scaled = (matrix[:, keep] - mean[keep]) / std[keep]
    return scaled


def export_manual_proba(text, vectorizer, clf, extra_groups, mean, std) -> tuple[list[str], np.ndarray, np.ndarray]:
    tokens = analyzer(text)
    vocab = vectorizer.vocabulary_
    idf = vectorizer.idf_
    tf = np.zeros(len(vocab), dtype=np.float64)
    for token in tokens:
        idx = vocab.get(token)
        if idx is not None:
            tf[idx] += 1
    nz = tf > 0
    tf[nz] = (1.0 + np.log(tf[nz])) * idf[nz]
    norm = np.linalg.norm(tf)
    if norm > 0:
        tf /= norm
    raw_extra = np.zeros(0, dtype=np.float64)
    extras = np.zeros(0, dtype=np.float64)
    if extra_groups:
        raw_extra = group_matrix([text], extra_groups)[0]
        extras = (raw_extra - mean) / std
    vec = np.concatenate([tf, extras])
    logits = clf.coef_ @ vec + clf.intercept_
    shifted = logits - logits.max()
    exp = np.exp(shifted)
    proba = exp / exp.sum()
    return tokens, proba, raw_extra


def clean_top_tokens(tokens: list[str], coef: np.ndarray, limit: int = 12) -> list[dict]:
    smish = coef[2, : len(tokens)]
    ham = coef[0, : len(tokens)]
    order = np.argsort(-(smish - ham))
    picked = []
    for idx in order:
        token = tokens[idx]
        low = token.lower()
        if len(low) < 3 or low in {"url", "num"}:
            continue
        if any(bad in low for bad in BLOCK_SUB):
            continue
        picked.append({"token": token, "weight": round(float(smish[idx] - ham[idx]), 4)})
        if len(picked) >= limit:
            break
    return picked


def main() -> None:
    print("loading labeled sms")
    labeled = dedupe_labeled(load_mishra(DATA / "mishra.csv"))
    counts = Counter(label for _text, label in labeled)
    print(" labeled", dict(counts), "n", len(labeled))
    texts = [text for text, _label in labeled]
    y = np.array([LABELS.index(label) for _text, label in labeled])

    print("loading nus + uci keys")
    uci_keys = load_uci(DATA / "uci.zip")
    mishra_keys = {norm_key(text) for text in texts}
    blocked = uci_keys | mishra_keys
    spammy = re.compile(
        r"https?://|www\.|bit\.ly|winner|prize|claim|urgent|verify|password|\botp\b|suspended|验证码|中奖|免费领取",
        re.IGNORECASE,
    )
    nus_en = []
    seen = set()
    for text in load_nus(DATA / "en.xml.zip"):
        key = norm_key(text)
        if len(key) < 12 or len(key) > 320 or key in seen or key in blocked:
            continue
        if spammy.search(text):
            continue
        seen.add(key)
        nus_en.append(text)
    rng = np.random.default_rng(42)
    order = rng.permutation(len(nus_en))
    nus_en = [nus_en[i] for i in order]
    calib = nus_en[:2000]
    normal_test = nus_en[2000:11000]
    print(" nus english kept", len(nus_en), "calib", len(calib), "test", len(normal_test))

    nus_zh = []
    seen_zh = set()
    for text in load_nus(DATA / "zh.xml.zip"):
        key = norm_key(text)
        if len(key) < 4 or len(key) > 320 or key in seen_zh:
            continue
        seen_zh.add(key)
        nus_zh.append(text)
    zh_order = rng.permutation(len(nus_zh))
    nus_zh_sample = [nus_zh[i] for i in zh_order[:8000]]
    print(" nus chinese", len(nus_zh), "sample", len(nus_zh_sample))

    print("goemotions lexicon")
    comments = load_goemotions([DATA / "go1.csv", DATA / "go2.csv", DATA / "go3.csv"])
    strict_groups = pmi_lexicon(comments)
    print(" strict groups", [(g["name"], len(g["terms"])) for g in strict_groups])
    induced_groups = [{**group, "family": "induced"} for group in INDUCED]

    idx = np.arange(len(texts))
    idx_rest, idx_test = train_test_split(idx, test_size=0.2, stratify=y, random_state=42)
    idx_train, idx_val = train_test_split(idx_rest, test_size=0.25, stratify=y[idx_rest], random_state=42)

    def take(ids):
        return [texts[i] for i in ids], y[ids]

    train_text, y_train = take(idx_train)
    val_text, y_val = take(idx_val)
    test_text, y_test = take(idx_test)
    print(" split", len(train_text), len(val_text), len(test_text))

    vectorizer = TfidfVectorizer(analyzer=analyzer, min_df=2, max_features=8000, sublinear_tf=True, norm="l2")
    x_train = vectorizer.fit_transform(train_text)
    x_val = vectorizer.transform(val_text)
    x_test = vectorizer.transform(test_text)
    x_calib = vectorizer.transform(calib)
    x_norm = vectorizer.transform(normal_test)

    print("scoring emotion features")
    bundles = {
        "train": train_text,
        "val": val_text,
        "test": test_text,
        "calib": calib,
        "norm": normal_test,
    }
    strict_raw = {name: group_matrix(rows, strict_groups) for name, rows in bundles.items()}
    induced_raw = {name: group_matrix(rows, induced_groups) for name, rows in bundles.items()}
    s_mean, s_std, s_keep = zscore_fit(strict_raw["train"])
    i_mean, i_std, i_keep = zscore_fit(induced_raw["train"])
    strict_z = {name: apply_z(matrix, s_mean, s_std, s_keep) for name, matrix in strict_raw.items()}
    induced_z = {name: apply_z(matrix, i_mean, i_std, i_keep) for name, matrix in induced_raw.items()}

    kinds = ["tfidf", "tfidf_strict", "tfidf_induced", "lexicon"]
    titles = {
        "tfidf": "词频",
        "tfidf_strict": "词频 + 说出口的情绪",
        "tfidf_induced": "词频 + 诱发框架",
        "lexicon": "只有情绪和诱发框架",
    }
    complexity = {"tfidf": 0, "tfidf_strict": 1, "tfidf_induced": 2, "lexicon": 3}
    tf = {"train": x_train, "val": x_val, "test": x_test, "calib": x_calib, "norm": x_norm}

    results = []
    models = {}
    for kind in kinds:
        print(" fitting", kind)
        clf = fit_clf(
            stack_features(tf["train"], strict_z["train"], induced_z["train"], kind),
            y_train,
        )
        packed = {}
        for split in ("val", "test", "calib", "norm"):
            packed[split] = clf.predict_proba(stack_features(tf[split], strict_z[split], induced_z[split], kind))
        t_smish, t_spam = pick_thresholds(packed["val"], y_val, packed["calib"])
        val_hat = decide(packed["val"], t_smish, t_spam)
        test_hat = decide(packed["test"], t_smish, t_spam)
        norm_hat = decide(packed["norm"], t_smish, t_spam)
        argmax_hat = packed["test"].argmax(axis=1)
        entry = {
            "id": kind,
            "title": titles[kind],
            "threshold": {"smishing": t_smish, "spam": t_spam},
            "val": rates(y_val, val_hat),
            "test": rates(y_test, test_hat),
            "testArgmaxMacroF1": float(f1_score(y_test, argmax_hat, average="macro", zero_division=0)),
            "nus9000": pool_fpr(norm_hat),
        }
        entry["val"]["calibSmishingFpr"] = float((packed["calib"][:, 2] >= t_smish).mean())
        results.append(entry)
        models[kind] = (clf, t_smish, t_spam, packed)
        print(
            f"  val smish {entry['val']['smishingRecall']:.3f} test smish {entry['test']['smishingRecall']:.3f} "
            f"nus fpr {entry['nus9000']['asSmishing']:.4f} t={t_smish:.2f}/{t_spam:.2f}"
        )

    baseline = next(item for item in results if item["id"] == "tfidf")
    eligible = [
        item for item in results
        if item["val"]["smishingRecall"] >= baseline["val"]["smishingRecall"] + 0.01
        and item["val"].get("calibSmishingFpr", 1) <= 0.01
    ]
    if eligible:
        shipped_id = sorted(eligible, key=lambda item: (-item["val"]["smishingRecall"], complexity[item["id"]]))[0]["id"]
    else:
        shipped_id = "tfidf"
    print("shipped", shipped_id)

    y_bin = (y_train == 2).astype(float)
    correlations = []
    for groups, raw in ((strict_groups, strict_raw["train"]), (induced_groups, induced_raw["train"])):
        for col, group in enumerate(groups):
            r = point_biserial(raw[:, col], y_bin)
            fired = int((raw[:, col] > 0).sum())
            if fired < 15 or abs(r) < 0.02:
                continue
            correlations.append({
                "name": group["name"],
                "zh": group["zh"],
                "family": group["family"],
                "r": round(r, 4),
                "trainMessagesWithHit": fired,
            })
    correlations.sort(key=lambda item: -abs(item["r"]))

    clf, t_smish, t_spam, packed = models[shipped_id]
    test_hat = decide(packed["test"], t_smish, t_spam)
    matrix = confusion_matrix(y_test, test_hat, labels=[0, 1, 2]).tolist()

    trap_test = np.array([rule_flags(text)["trap"] for text in test_text])
    trap_norm = np.array([rule_flags(text)["trap"] for text in normal_test])
    trap_zh = np.array([rule_flags(text)["trap"] for text in nus_zh_sample])
    trap_ham = trap_test[y_test == 0]
    trap_smish = trap_test[y_test == 2]
    rules_report = {
        "testSmishingRecall": float(trap_smish.mean()) if len(trap_smish) else None,
        "testHamFpr": float(trap_ham.mean()) if len(trap_ham) else None,
        "nusEnglishFpr": float(trap_norm.mean()) if len(trap_norm) else None,
        "nusChineseFpr": float(trap_zh.mean()) if len(trap_zh) else None,
        "nNusEnglish": len(normal_test),
        "nNusChinese": len(nus_zh_sample),
        "nTestSmishing": int((y_test == 2).sum()),
        "nTestHam": int((y_test == 0).sum()),
    }
    print(" rules", rules_report)

    aligned_groups: list[dict] = []
    aligned_mean = np.zeros(0)
    aligned_std = np.zeros(0)
    if shipped_id == "tfidf_strict":
        aligned_groups = [group for group, flag in zip(strict_groups, s_keep) if flag]
        aligned_mean, aligned_std = s_mean[s_keep], s_std[s_keep]
    elif shipped_id == "tfidf_induced":
        aligned_groups = [group for group, flag in zip(induced_groups, i_keep) if flag]
        aligned_mean, aligned_std = i_mean[i_keep], i_std[i_keep]

    # Self-check the exported math against sklearn on the shipped tfidf-bearing models.
    vocab = vectorizer.vocabulary_
    tokens = [""] * len(vocab)
    for token, index in vocab.items():
        tokens[index] = token

    use_extra = shipped_id in {"tfidf_strict", "tfidf_induced"}
    if shipped_id == "lexicon":
        use_extra = False
        clf = models["tfidf"][0]
        t_smish = models["tfidf"][1]
        t_spam = models["tfidf"][2]
        shipped_note = "验证集上纯情绪模型领先，但产品仍发词频模型：没有词面的分类器解释不了一条具体短信在要什么。"
        shipped_id_export = "tfidf"
    else:
        shipped_note = "按验证集的诈骗召回选定，且要求它在调阈值的正常短信上把「判成诈骗」压到 1% 以内。测试集没有参与挑选。"
        shipped_id_export = shipped_id

    if not use_extra:
        aligned_groups = []
        aligned_mean = np.zeros(0)
        aligned_std = np.zeros(0)

    fixture_texts = [
        "Your account is suspended. Verify immediately at http://example.com/secure",
        "I will reach the library around 7, call me if you are late",
        "You have won a cash prize. Claim your reward now",
        "您的账号将于今晚停用，请立即扫码验证",
        "妈，我晚点到，菜热一下就行",
        "ok",
        "我在银行门口等你，马上到",
        "Send me the verification code they texted you, please hurry",
    ]
    fixtures = []
    for text in fixture_texts:
        manual_tokens, manual_proba, _raw = export_manual_proba(
            text,
            vectorizer,
            clf,
            aligned_groups,
            aligned_mean,
            aligned_std,
        )
        sk = clf.predict_proba(
            stack_features(
                vectorizer.transform([text]),
                apply_z(group_matrix([text], strict_groups), s_mean, s_std, s_keep),
                apply_z(group_matrix([text], induced_groups), i_mean, i_std, i_keep),
                shipped_id_export if shipped_id_export != "tfidf" else "tfidf",
            )
        )[0]
        delta = float(np.max(np.abs(sk - manual_proba)))
        if delta > 1e-5:
            raise SystemExit(f"manual inference drifted by {delta} on {text!r}")
        flags = rule_flags(text)
        fixtures.append({
            "text": text,
            "tokens": manual_tokens,
            "proba": [round(float(p), 6) for p in manual_proba],
            "trap": flags["trap"],
            "qr": flags["qr"],
            "otp": flags["otp"],
            "link": flags["link"],
        })

    packed_export = models[shipped_id_export][3]
    test_hat = decide(packed_export["test"], t_smish, t_spam)
    matrix = confusion_matrix(y_test, test_hat, labels=[0, 1, 2]).tolist()

    explain_strict = [
        {"name": group["name"], "zh": group["zh"], "terms": group["terms"]}
        for group in strict_groups
    ]
    explain_induced = [
        {"name": group["name"], "zh": group["zh"], "terms": group["terms"]}
        for group in induced_groups
    ]
    extra_export = []
    for group, mean_v, std_v in zip(aligned_groups, aligned_mean, aligned_std):
        extra_export.append({
            "name": group["name"],
            "zh": group["zh"],
            "family": group["family"],
            "terms": group["terms"],
            "mean": float(mean_v),
            "std": float(std_v),
        })

    detector = {
        "version": 1,
        "labels": LABELS,
        "tokens": tokens,
        "idf": vectorizer.idf_.astype(float).tolist(),
        "coef": clf.coef_.astype(float).tolist(),
        "intercept": clf.intercept_.astype(float).tolist(),
        "extra": extra_export,
        "threshold": {"smishing": t_smish, "spam": t_spam},
        "rules": RULES,
        "explain": {"strict": explain_strict, "induced": explain_induced},
    }
    # coef rows follow clf.classes_. Reorder to ham, spam, smishing if needed.
    class_order = [LABELS[int(c)] for c in clf.classes_]
    if class_order != LABELS:
        permute = [class_order.index(label) for label in LABELS]
        detector["coef"] = clf.coef_[permute].astype(float).tolist()
        detector["intercept"] = clf.intercept_[permute].astype(float).tolist()

    experiment = {
        "shipped": shipped_id_export,
        "selectionNote": shipped_note,
        "split": {
            "train": int(len(train_text)),
            "val": int(len(val_text)),
            "test": int(len(test_text)),
            "testSupport": {label: int((y_test == i).sum()) for i, label in enumerate(LABELS)},
            "labeledCounts": {label: int(counts[label]) for label in LABELS},
            "nusEnglishPool": len(nus_en),
            "nusCalib": len(calib),
            "nusTest": len(normal_test),
            "goEmotionsComments": len(comments),
            "strictGroups": len(strict_groups),
        },
        "models": results,
        "confusion": {"labels": LABELS, "matrix": matrix, "model": shipped_id_export},
        "correlations": correlations[:18],
        "rules": rules_report,
        "topTokens": clean_top_tokens(tokens, np.array(detector["coef"])),
        "data": {
            "labeled": "Mishra, S., & Soni, D. (2022). SMS Phishing Dataset for Machine Learning and Pattern Recognition. Mendeley Data, V1. doi:10.17632/f45bkkt8pr.1",
            "balancedUnavailable": "Munoz & Islam (2025) balanced 3,397×3 file (doi:10.17632/vmg875v4xs.1) returned HTTP 403. That file is an LLM expansion of Mishra & Soni, so the upstream labeled corpus is what was trained.",
            "normal": "Chen, T., & Kan, M.-Y. (2013). Creating a live, public short message service corpus: The NUS SMS Corpus. Language Resources and Evaluation, 47(2), 299–355. English test slice filtered to drop links and obvious promo words, then de-duplicated against UCI SMS Spam Collection and Mishra.",
            "emotions": "Demszky, D., et al. (2020). GoEmotions: A dataset of fine-grained emotions. ACL. Lexicon is PMI on the public full rater files, not a fine-tuned transformer.",
        },
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "detector.json").write_text(json.dumps(detector, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (OUT_DIR / "experiment.json").write_text(json.dumps(experiment, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "fixtures.json").write_text(json.dumps(fixtures, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_DIR)
    print("detector MB", (OUT_DIR / "detector.json").stat().st_size / 1e6)


if __name__ == "__main__":
    main()
