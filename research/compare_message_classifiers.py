#!/usr/bin/env python3
"""Compare text classifiers on the same Mishra split and threshold rule.

Also measures an interior-leet disguise (a/e/i/o/s -> 4/3/1/0/5) and whether
mapping those digits back, when they sit between letters, restores the word model.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import hstack
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.svm import LinearSVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_message_checker as message_data  # noqa: E402
import compare_sentence_vector_models as sentence_models  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "shunfang" / "public" / "model" / "compare_experiment.json"
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9']*")
TO_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5"}
FROM_LEET = {"4": "a", "3": "e", "1": "i", "0": "o", "5": "s"}


def disguise_word(word: str) -> str:
    chars = list(word)
    for i in range(1, len(chars) - 1):
        mapped = TO_LEET.get(chars[i].lower())
        if mapped and chars[i - 1].isalpha() and chars[i + 1].isalpha():
            chars[i] = mapped
    return "".join(chars)


def disguise(text: str) -> str:
    return WORD_RE.sub(lambda match: disguise_word(match.group(0)), text)


def restore_word(word: str) -> str:
    chars = list(word)
    for i in range(1, len(chars) - 1):
        mapped = FROM_LEET.get(chars[i])
        if mapped and chars[i - 1].isalpha() and chars[i + 1].isalpha():
            chars[i] = mapped
    return "".join(chars)


def restore(text: str) -> str:
    return WORD_RE.sub(lambda match: restore_word(match.group(0)), text)


def fit_lr(x, y):
    clf = LogisticRegression(max_iter=500, class_weight="balanced", solver="lbfgs", random_state=42)
    clf.fit(x, y)
    return clf


def evaluate(clf, packs, y_val, y_test) -> dict:
    proba = {name: clf.predict_proba(value) for name, value in packs.items()}
    t_smish, t_spam = message_data.pick_thresholds(proba["val"], y_val, proba["calib"])
    test_hat = message_data.decide(proba["test"], t_smish, t_spam)
    return {
        "threshold": {"smishing": float(t_smish), "spam": float(t_spam)},
        "test": message_data.rates(y_test, test_hat),
        "valSmishingRecall": message_data.rates(y_val, message_data.decide(proba["val"], t_smish, t_spam))["smishingRecall"],
        "nus9000": message_data.pool_fpr(message_data.decide(proba["norm"], t_smish, t_spam)),
        "_proba_test": proba["test"],
        "_t": (t_smish, t_spam),
    }


def disguised_recall(clf, vectorizer, texts, y, t_smish, t_spam, preprocess) -> float:
    changed = [preprocess(text) if label == 2 else text for text, label in zip(texts, y)]
    proba = clf.predict_proba(vectorizer.transform(changed))
    hat = message_data.decide(proba, t_smish, t_spam)
    mask = np.array(y) == 2
    return float((hat[mask] == 2).mean())


def main() -> None:
    print("loading split")
    data = sentence_models.prepare()
    texts = data["texts"]
    y = data["y"]
    train_text = [texts[i] for i in data["train"]]
    val_text = [texts[i] for i in data["val"]]
    test_text = [texts[i] for i in data["test"]]
    y_train, y_val, y_test = y[data["train"]], y[data["val"]], y[data["test"]]

    word = TfidfVectorizer(analyzer=message_data.analyzer, min_df=2, max_features=8000, sublinear_tf=True, norm="l2")
    x_train = word.fit_transform(train_text)
    packs = {
        "val": word.transform(val_text),
        "test": word.transform(test_text),
        "calib": word.transform(data["calib"]),
        "norm": word.transform(data["normal"]),
    }
    char = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        min_df=2,
        max_features=8000,
        sublinear_tf=True,
        norm="l2",
    )
    c_train = char.fit_transform(train_text)
    c_packs = {
        "val": char.transform(val_text),
        "test": char.transform(test_text),
        "calib": char.transform(data["calib"]),
        "norm": char.transform(data["normal"]),
    }
    both_train = hstack([x_train, c_train])
    both_packs = {name: hstack([packs[name], c_packs[name]]) for name in packs}

    specs = []

    print("word lr")
    word_lr = fit_lr(x_train, y_train)
    specs.append(("word_lr", "词频 + 逻辑回归", word_lr, packs, word, train_text))

    print("complement nb")
    specs.append(("complement_nb", "词频 + 补集朴素贝叶斯", ComplementNB(alpha=0.5).fit(x_train, y_train), packs, word, train_text))

    print("multinomial nb")
    specs.append(("multinomial_nb", "词频 + 多项式朴素贝叶斯", MultinomialNB(alpha=0.5).fit(x_train, y_train), packs, word, train_text))

    print("sgd")
    sgd = SGDClassifier(loss="log_loss", class_weight="balanced", random_state=42, max_iter=40)
    specs.append(("sgd_log", "词频 + 线性 SGD", sgd.fit(x_train, y_train), packs, word, train_text))

    print("linear svm")
    svm = CalibratedClassifierCV(LinearSVC(class_weight="balanced", random_state=42, dual="auto"), method="sigmoid", cv=3)
    specs.append(("linear_svm", "词频 + 线性支持向量机", svm.fit(x_train, y_train), packs, word, train_text))

    print("char lr")
    char_lr = fit_lr(c_train, y_train)
    specs.append(("char_lr", "字形 3–5 字 + 逻辑回归", char_lr, c_packs, char, train_text))

    print("word+char lr")
    both_lr = fit_lr(both_train, y_train)
    specs.append(("word_char_lr", "词频和字形叠在一起 + 逻辑回归", both_lr, both_packs, None, train_text))

    rows = []
    stored = {}
    for model_id, title, clf, pack, vectorizer, _origin in specs:
        print(" eval", model_id)
        scored = evaluate(clf, pack, y_val, y_test)
        entry = {
            "id": model_id,
            "title": title,
            "threshold": scored["threshold"],
            "test": scored["test"],
            "valSmishingRecall": scored["valSmishingRecall"],
            "nus9000": scored["nus9000"],
        }
        if vectorizer is not None:
            entry["disguisedSmishingRecall"] = disguised_recall(
                clf, vectorizer, test_text, y_test, scored["_t"][0], scored["_t"][1], disguise
            )
        rows.append(entry)
        stored[model_id] = (clf, scored)
        print(
            f"  test {entry['test']['smishingRecall']:.3f} "
            f"f1 {entry['test']['macroF1']:.3f} nus {entry['nus9000']['asSmishing']:.4f} "
            f"disguise {entry.get('disguisedSmishingRecall')}"
        )

    print("average word and char")
    word_scored = stored["word_lr"][1]
    char_scored = stored["char_lr"][1]
    # recompute probas; evaluate() did not keep every split
    avg = {}
    for split, raw_word, raw_char in (
        ("val", packs["val"], c_packs["val"]),
        ("test", packs["test"], c_packs["test"]),
        ("calib", packs["calib"], c_packs["calib"]),
        ("norm", packs["norm"], c_packs["norm"]),
    ):
        avg[split] = 0.5 * (word_lr.predict_proba(raw_word) + char_lr.predict_proba(raw_char))
    t_smish, t_spam = message_data.pick_thresholds(avg["val"], y_val, avg["calib"])
    avg_entry = {
        "id": "avg_word_char",
        "title": "词频和字形两个逻辑回归取平均",
        "threshold": {"smishing": float(t_smish), "spam": float(t_spam)},
        "test": message_data.rates(y_test, message_data.decide(avg["test"], t_smish, t_spam)),
        "valSmishingRecall": message_data.rates(y_val, message_data.decide(avg["val"], t_smish, t_spam))["smishingRecall"],
        "nus9000": message_data.pool_fpr(message_data.decide(avg["norm"], t_smish, t_spam)),
    }
    disguised_texts = [disguise(text) if label == 2 else text for text, label in zip(test_text, y_test)]
    avg_dis = 0.5 * (
        word_lr.predict_proba(word.transform(disguised_texts)) + char_lr.predict_proba(char.transform(disguised_texts))
    )
    mask = y_test == 2
    avg_entry["disguisedSmishingRecall"] = float((message_data.decide(avg_dis, t_smish, t_spam)[mask] == 2).mean())
    rows.append(avg_entry)
    print(
        f"  test {avg_entry['test']['smishingRecall']:.3f} "
        f"nus {avg_entry['nus9000']['asSmishing']:.4f} disguise {avg_entry['disguisedSmishingRecall']:.3f}"
    )

    t_word = stored["word_lr"][1]["_t"]
    restored_texts = [restore(text) for text in disguised_texts]
    restored_proba = word_lr.predict_proba(word.transform(restored_texts))
    restored_recall = float((message_data.decide(restored_proba, t_word[0], t_word[1])[mask] == 2).mean())
    clean_changed = int(sum(restore(text) != text for text in test_text))
    nus_changed = int(sum(restore(text) != text for text in data["normal"]))
    clean_restored = word_lr.predict_proba(word.transform([restore(text) for text in test_text]))
    clean_same = bool(np.allclose(clean_restored, stored["word_lr"][1]["_proba_test"], atol=1e-8))
    deobf = {
        "cleanTestMessagesChanged": clean_changed,
        "nusMessagesChanged": nus_changed,
        "cleanProbabilitiesUnchanged": clean_same,
        "disguisedSmishingRecall": rows[0]["disguisedSmishingRecall"],
        "restoredSmishingRecall": restored_recall,
        "nTestSmishing": int(mask.sum()),
    }
    print("deobf", deobf)

    payload = {
        "split": "Mishra deduped, 60/20/20, seed 42. Thresholds from validation recall with calibration smishing FPR <= 1%.",
        "disguise": "Interior a/e/i/o/s inside a letter word become 4/3/1/0/5. Restoration maps those digits back only when a letter sits on both sides.",
        "testSupport": {label: int((y_test == i).sum()) for i, label in enumerate(message_data.LABELS)},
        "models": rows,
        "deobfuscation": deobf,
    }
    # drop non-serializable leftovers if any slipped in
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
