#!/usr/bin/env python3
"""Tree, forest, boosting, and nearest-neighbor classifiers on the same split."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_message_classifiers as message_classifiers  # noqa: E402
import train_message_checker as message_data  # noqa: E402
import compare_sentence_vector_models as sentence_models  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "shunfang" / "public" / "model" / "compare_experiment.json"


def main() -> None:
    print("loading split")
    data = sentence_models.prepare()
    texts = data["texts"]
    y = data["y"]
    train_text = [texts[i] for i in data["train"]]
    val_text = [texts[i] for i in data["val"]]
    test_text = [texts[i] for i in data["test"]]
    y_train, y_val, y_test = y[data["train"]], y[data["val"]], y[data["test"]]
    from sklearn.feature_extraction.text import TfidfVectorizer

    word = TfidfVectorizer(analyzer=message_data.analyzer, min_df=2, max_features=8000, sublinear_tf=True, norm="l2")
    x_train = word.fit_transform(train_text)
    packs = {
        "val": word.transform(val_text),
        "test": word.transform(test_text),
        "calib": word.transform(data["calib"]),
        "norm": word.transform(data["normal"]),
    }
    dense_train = x_train.toarray()
    dense_packs = {name: value.toarray() for name, value in packs.items()}

    specs = [
        (
            "decision_tree",
            "词频 + 决策树",
            DecisionTreeClassifier(class_weight="balanced", max_depth=40, min_samples_leaf=2, random_state=42),
            x_train,
            packs,
            True,
        ),
        (
            "random_forest",
            "词频 + 随机森林",
            RandomForestClassifier(
                n_estimators=300,
                class_weight="balanced_subsample",
                max_depth=40,
                min_samples_leaf=2,
                n_jobs=-1,
                random_state=42,
            ),
            x_train,
            packs,
            True,
        ),
        (
            "extra_trees",
            "词频 + 极端随机树",
            ExtraTreesClassifier(
                n_estimators=300,
                class_weight="balanced",
                max_depth=40,
                min_samples_leaf=2,
                n_jobs=-1,
                random_state=42,
            ),
            x_train,
            packs,
            True,
        ),
        (
            "hist_gbdt",
            "词频 + 梯度提升树",
            HistGradientBoostingClassifier(
                max_iter=200,
                learning_rate=0.08,
                max_depth=8,
                class_weight="balanced",
                random_state=42,
            ),
            dense_train,
            dense_packs,
            False,
        ),
        (
            "knn_cosine",
            "词频 + 余弦近邻",
            KNeighborsClassifier(n_neighbors=11, metric="cosine", weights="distance", algorithm="brute"),
            x_train,
            packs,
            True,
        ),
    ]
    rows = []
    for model_id, title, clf, train_x, pack, can_disguise in specs:
        print(" fitting", model_id, flush=True)
        clf.fit(train_x, y_train)
        scored = message_classifiers.evaluate(clf, pack, y_val, y_test)
        entry = {
            "id": model_id,
            "title": title,
            "family": "tree" if model_id != "knn_cosine" else "neighbor",
            "threshold": scored["threshold"],
            "test": scored["test"],
            "valSmishingRecall": scored["valSmishingRecall"],
            "nus9000": scored["nus9000"],
        }
        if can_disguise:
            entry["disguisedSmishingRecall"] = message_classifiers.disguised_recall(
                clf, word, test_text, y_test, scored["_t"][0], scored["_t"][1], message_classifiers.disguise
            )
        else:
            changed = [message_classifiers.disguise(text) if label == 2 else text for text, label in zip(test_text, y_test)]
            proba = clf.predict_proba(word.transform(changed).toarray())
            hat = message_data.decide(proba, scored["_t"][0], scored["_t"][1])
            entry["disguisedSmishingRecall"] = float((hat[np.array(y_test) == 2] == 2).mean())
        rows.append(entry)
        print(
            f"  test {entry['test']['smishingRecall']:.3f} f1 {entry['test']['macroF1']:.3f} "
            f"nus {entry['nus9000']['asSmishing']:.4f} disguise {entry['disguisedSmishingRecall']:.3f}",
            flush=True,
        )

    payload = json.loads(OUT.read_text(encoding="utf-8"))
    kept = [row for row in payload["models"] if row["id"] not in {item["id"] for item in rows}]
    payload["models"] = kept + rows
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
