#!/usr/bin/env python3
"""Fine-tune DistilBERT on the same Mishra split.

This is the compact version of the BERT fine-tune that recent smishing papers
treat as the strong model. No synthetic messages are added.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset
from sklearn.utils.class_weight import compute_class_weight

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train_message_checker as message_data  # noqa: E402
import compare_sentence_vector_models as sentence_models  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "shunfang" / "public" / "model" / "sota_experiment.json"
MODEL_ID = "distilbert-base-uncased"


class SmsSet(Dataset):
    def __init__(self, texts, labels, tokenizer):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, index):
        encoded = self.tokenizer(
            self.texts[index],
            truncation=True,
            max_length=128,
            padding="max_length",
            return_tensors="pt",
        )
        item = {key: value.squeeze(0) for key, value in encoded.items()}
        item["labels"] = torch.tensor(int(self.labels[index]))
        return item


def predict(model, tokenizer, texts, batch_size=32) -> np.ndarray:
    model.eval()
    out = np.zeros((len(texts), 3), dtype=np.float64)
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        encoded = tokenizer(batch, truncation=True, max_length=128, padding=True, return_tensors="pt")
        with torch.no_grad():
            logits = model(**encoded).logits
        out[start : start + len(batch)] = torch.softmax(logits, dim=-1).numpy()
        if start % (batch_size * 20) == 0:
            print(f"  scored {start}/{len(texts)}", flush=True)
    return out


def main() -> None:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    print("loading split", flush=True)
    data = sentence_models.prepare()
    texts = data["texts"]
    y = data["y"]
    train_text = [texts[i] for i in data["train"]]
    val_text = [texts[i] for i in data["val"]]
    test_text = [texts[i] for i in data["test"]]
    y_train, y_val, y_test = y[data["train"]], y[data["val"]], y[data["test"]]

    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID, num_labels=3)
    weights = compute_class_weight("balanced", classes=np.array([0, 1, 2]), y=y_train)
    criterion = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32))
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    loader = DataLoader(SmsSet(train_text, y_train, tokenizer), batch_size=16, shuffle=True)
    model.train()
    for epoch in range(2):
        total = 0.0
        for step, batch in enumerate(loader, start=1):
            labels = batch.pop("labels")
            optimizer.zero_grad()
            logits = model(**batch).logits
            loss = criterion(logits, labels)
            loss.backward()
            optimizer.step()
            total += float(loss.detach())
            if step % 40 == 0 or step == len(loader):
                print(f"epoch {epoch + 1} step {step}/{len(loader)} loss {total / step:.3f}", flush=True)

    print("scoring", flush=True)
    proba = {
        "val": predict(model, tokenizer, val_text),
        "test": predict(model, tokenizer, test_text),
        "calib": predict(model, tokenizer, data["calib"]),
        "norm": predict(model, tokenizer, data["normal"]),
    }
    t_smish, t_spam = message_data.pick_thresholds(proba["val"], y_val, proba["calib"])
    test_hat = message_data.decide(proba["test"], t_smish, t_spam)
    argmax = proba["test"].argmax(axis=1)
    from sklearn.metrics import f1_score

    payload = {
        "model": MODEL_ID,
        "epochs": 2,
        "method": "Full fine-tune of DistilBERT for 2 epochs on the training split only. Class-weighted cross entropy. No synthetic SMS.",
        "testSupport": {label: int((y_test == i).sum()) for i, label in enumerate(message_data.LABELS)},
        "threshold": {"smishing": float(t_smish), "spam": float(t_spam)},
        "test": message_data.rates(y_test, test_hat),
        "valSmishingRecall": message_data.rates(y_val, message_data.decide(proba["val"], t_smish, t_spam))["smishingRecall"],
        "nus9000": message_data.pool_fpr(message_data.decide(proba["norm"], t_smish, t_spam)),
        "testArgmaxMacroF1": float(f1_score(y_test, argmax, average="macro", zero_division=0)),
        "testArgmaxSmishingRecall": float(((argmax == 2) & (y_test == 2)).sum() / max((y_test == 2).sum(), 1)),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"threshold recall {payload['test']['smishingRecall']:.3f} "
        f"f1 {payload['test']['macroF1']:.3f} argmax f1 {payload['testArgmaxMacroF1']:.3f} "
        f"nus {payload['nus9000']['asSmishing']:.4f}"
    )
    print("wrote", OUT)


if __name__ == "__main__":
    main()
