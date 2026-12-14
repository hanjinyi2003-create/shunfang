#!/usr/bin/env python3
"""Replay the trait-score fusion from Shahriar, Mukherjee and Gnawali (2022).

They concatenate three psychological-trait probabilities onto a sentence
embedding, then train a feed-forward classifier. Trait labels here are lexicon
scores, not their hand labels. The text backbone is all-MiniLM-L6-v2, a public
Sentence-BERT model, instead of the TF-IDF model already in the app.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.utils.class_weight import compute_sample_weight

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_message_checker as message_data  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "shunfang" / "public" / "model" / "ppt_experiment.json"
TRAITS = ["urgency", "fear_threat", "desire"]


def prepare():
    labeled = message_data.dedupe_labeled(message_data.load_mishra(message_data.DATA / "mishra.csv"))
    texts = [text for text, _label in labeled]
    y = np.array([message_data.LABELS.index(label) for _text, label in labeled])
    blocked = message_data.load_uci(message_data.DATA / "uci.zip") | {message_data.norm_key(text) for text in texts}
    import re

    spammy = re.compile(
        r"https?://|www\.|bit\.ly|winner|prize|claim|urgent|verify|password|\botp\b|suspended|验证码|中奖|免费领取",
        re.IGNORECASE,
    )
    nus = []
    seen = set()
    for text in message_data.load_nus(message_data.DATA / "en.xml.zip"):
        key = message_data.norm_key(text)
        if len(key) < 12 or len(key) > 320 or key in seen or key in blocked or spammy.search(text):
            continue
        seen.add(key)
        nus.append(text)
    order = np.random.default_rng(42).permutation(len(nus))
    nus = [nus[i] for i in order]
    idx = np.arange(len(texts))
    idx_rest, idx_test = train_test_split(idx, test_size=0.2, stratify=y, random_state=42)
    idx_train, idx_val = train_test_split(idx_rest, test_size=0.25, stratify=y[idx_rest], random_state=42)
    return {
        "texts": texts,
        "y": y,
        "train": idx_train,
        "val": idx_val,
        "test": idx_test,
        "calib": nus[:2000],
        "normal": nus[2000:11000],
    }


def trait_matrix(texts: list[str]) -> np.ndarray:
    groups = [group for group in message_data.INDUCED if group["name"] in TRAITS]
    groups = sorted(groups, key=lambda group: TRAITS.index(group["name"]))
    raw = message_data.group_matrix(texts, groups)
    return 1.0 - np.exp(-raw)


def encode(model, texts: list[str]) -> np.ndarray:
    return np.asarray(
        model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=True),
        dtype=np.float64,
    )


def fit_predict(kind: str, x_train, y_train, splits: dict[str, np.ndarray]):
    if kind == "lr":
        clf = LogisticRegression(max_iter=500, class_weight="balanced", solver="lbfgs", random_state=42)
        clf.fit(x_train, y_train)
    else:
        clf = MLPClassifier(
            hidden_layer_sizes=(64,),
            activation="relu",
            max_iter=60,
            random_state=42,
            early_stopping=True,
            validation_fraction=0.15,
        )
        weights = compute_sample_weight("balanced", y_train)
        clf.fit(x_train, y_train, sample_weight=weights)
    return {name: clf.predict_proba(value) for name, value in splits.items()}


def main() -> None:
    print("loading text")
    data = prepare()
    texts = data["texts"]
    y = data["y"]
    print("trait scores")
    traits_all = trait_matrix(texts)
    traits_calib = trait_matrix(data["calib"])
    traits_normal = trait_matrix(data["normal"])
    print("encoding")
    from sentence_transformers import SentenceTransformer

    encoder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    emb_labeled = encode(encoder, texts)
    emb_calib = encode(encoder, data["calib"])
    emb_normal = encode(encoder, data["normal"])

    def take(ids, matrix):
        return matrix[ids]

    y_train, y_val, y_test = y[data["train"]], y[data["val"]], y[data["test"]]
    bundles = {
        "embed": {
            "train": take(data["train"], emb_labeled),
            "val": take(data["val"], emb_labeled),
            "test": take(data["test"], emb_labeled),
            "calib": emb_calib,
            "norm": emb_normal,
        },
        "embed_ppt": {
            "train": np.hstack([take(data["train"], emb_labeled), take(data["train"], traits_all)]),
            "val": np.hstack([take(data["val"], emb_labeled), take(data["val"], traits_all)]),
            "test": np.hstack([take(data["test"], emb_labeled), take(data["test"], traits_all)]),
            "calib": np.hstack([emb_calib, traits_calib]),
            "norm": np.hstack([emb_normal, traits_normal]),
        },
    }
    results = []
    for feature_name, bundle in bundles.items():
        scaler = StandardScaler()
        train_x = scaler.fit_transform(bundle["train"])
        scaled = {"train": train_x}
        for split in ("val", "test", "calib", "norm"):
            scaled[split] = scaler.transform(bundle[split])
        for kind in ("lr", "mlp"):
            print(" fitting", feature_name, kind)
            packed = fit_predict(kind, scaled["train"], y_train, {k: scaled[k] for k in ("val", "test", "calib", "norm")})
            # predict_proba columns follow sorted class ids 0,1,2
            t_smish, t_spam = message_data.pick_thresholds(packed["val"], y_val, packed["calib"])
            test_hat = message_data.decide(packed["test"], t_smish, t_spam)
            norm_hat = message_data.decide(packed["norm"], t_smish, t_spam)
            argmax = packed["test"].argmax(axis=1)
            entry = {
                "id": f"{feature_name}_{kind}",
                "title": {
                    "embed_lr": "句向量 + 逻辑回归",
                    "embed_mlp": "句向量 + 一层全连接",
                    "embed_ppt_lr": "句向量接上三个特质分 + 逻辑回归",
                    "embed_ppt_mlp": "句向量接上三个特质分 + 一层全连接",
                }[f"{feature_name}_{kind}"],
                "threshold": {"smishing": t_smish, "spam": t_spam},
                "test": message_data.rates(y_test, test_hat),
                "testArgmaxMacroF1": float(f1_score(y_test, argmax, average="macro", zero_division=0)),
                "nus9000": message_data.pool_fpr(norm_hat),
            }
            entry["valSmishingRecall"] = message_data.rates(y_val, message_data.decide(packed["val"], t_smish, t_spam))["smishingRecall"]
            results.append(entry)
            print(
                f"  test smish {entry['test']['smishingRecall']:.3f} "
                f"f1 {entry['test']['macroF1']:.3f} nus {entry['nus9000']['asSmishing']:.4f}"
            )

    payload = {
        "encoder": "sentence-transformers/all-MiniLM-L6-v2",
        "traits": TRAITS,
        "method": "Lexicon scores for urgency, fear-by-threat and desire are scaled to 0–1 and concatenated onto a 384-d sentence embedding. Shahriar et al. used hand labels and a trait model’s softmax instead of a lexicon.",
        "models": results,
        "testSupport": {label: int((y_test == i).sum()) for i, label in enumerate(message_data.LABELS)},
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
