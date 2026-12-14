# Shunfang — how to use it

Shunfang checks an SMS or WhatsApp message on your own computer. It says whether the message looks like ordinary chat, a promotion, or a request to scan a code, hand over a verification code, open a link, or send money. The check runs in the browser. The text is not uploaded.

This package already contains the model files the page needs. You do not have to train first.

## What is in the package

- `shunfang/`: the web app. The SMS model is `shunfang/public/model/detector.json`. The URL model is `shunfang/public/model/url_model.json`.
- `research/`: training and comparison scripts. The URL checker in Python is `research/url_checker/`. You do not need it for ordinary use.
- `瞬防实验总结.docx`: purpose, data, models, results, and the comparison with published approaches. This Word file is still in Chinese.
- This file: how to open and use the app.

The original training messages are not in the package. They have their own licenses, and the page uses the exported models.

## Requirements

- Node.js 20 or newer
- npm

Retraining the word-count model also needs Python 3.11 or newer, plus numpy and scikit-learn from `research/requirements.txt`. The sentence-vector, Qwen, and DistilBERT comparisons also need PyTorch and their model libraries. Those comparisons are not loaded by the page.

## Open the page

From this directory:

```bash
cd shunfang
npm install
npm run dev
```

Open `http://127.0.0.1:3847`.

To show it to someone else on the same computer, the dev server listens on `0.0.0.0:3847`. Closing the terminal stops it. For a longer run:

```bash
cd shunfang
npm run build
npm start
```

The port is still 3847.

## Five pages

- **Link.** The address is judged on its own. The page is not opened. Short links, hosts where anyone can publish, and brand lookalikes are rules. Other hostnames go to a character model. The samples include `www.whatsapp.com` (Normal) and `www.whats-app.com` (a WhatsApp lookalike).
- **Read.** Paste a message, or pick a sample. The page says ordinary, promo, or scam, and marks the emotion the sender is pushing. An English message shows the scam score and the cutoff. A message that barely hits the English word list does not show those percentages. Rules decide it.
- **Guard.** For children and older people. A scan, a verification code, a payment, or a link plus urgency, reward, authority, or a freeze, stops the whole screen. Three large questions are the other way in.
- **Shield.** Verification codes, card numbers, and ID numbers are removed from the reply and are not sent unless you put them back.
- **Notes.** The experiment numbers, the classifiers that were compared, and the DistilBERT fine-tune.

The “disguised parcel” sample replaces vowels with digits that sit between letters. Tokenizing restores `4/3/1/0/5` to `a/e/i/o/s`, so it gets the same scam score as the plain parcel message.

The help numbers on the page are Hong Kong 18222 and mainland 96110.

## The model the page actually uses

Read uses word counts (one word and two-word pairs) plus logistic regression. It is not a large language model. A scam score of 0.22 or more is labeled scam, even when the ordinary score is higher. Emotion words explain whether the message is frightening or promising. They do not make that decision. Every URL in a message is stored as the single token `url`, so this step does not tell a real domain from a lookalike.

The Link page uses a separate model: counts of character pieces of length 3 to 5, plus logistic regression, with a cutoff of 0.4. Short links, hosting pages, and brand impersonation are rules first. That check also stays on this device and does not open the page.

## How many models were compared

Twenty-two, on the SMS task. The word-count logistic regression is counted once. It is the model in use.

- 13 classifiers on the same split: word-count logistic regression, complement naive Bayes, multinomial naive Bayes, linear SGD, a linear support-vector machine, character logistic regression, word and character features stacked, the average of those two logistic regressions, a decision tree, a random forest, extra trees, gradient boosting, and cosine neighbors.
- 3 further settings of the word-count model: expressed emotion added, induced cues added, and emotion features with no word counts.
- 4 sentence-vector models: the vector alone or with three trait scores, each with logistic regression and with one fully connected layer.
- Qwen2.5-1.5B-Instruct, zero-shot.
- DistilBERT, fine-tuned for two epochs.

## Retrain (optional)

Put the corpora in the directory named at the top of the script (default `/tmp/smsdata`):

- Mishra and Soni (2022), file `mishra.csv`
- UCI SMS Spam Collection, `uci.zip`
- NUS English and Chinese SMS XML, `en.xml.zip` and `zh.xml.zip`
- GoEmotions, `go1.csv`, `go2.csv`, `go3.csv`

Then:

```bash
pip install -r research/requirements.txt
python research/train_message_checker.py
npx tsx research/check_message_checker_matches_python.ts
```

`check_message_checker_matches_python.ts` checks that the browser score matches Python.

The other scripts do not replace the page classifier. They rewrite experiment JSON under `shunfang/public/model/`:

- `research/compare_message_classifiers.py` and `research/compare_tree_and_neighbor_models.py`: naive Bayes, support-vector machine, trees, random forest, and the rest
- `research/compare_sentence_vector_models.py`: sentence vectors plus three trait scores; needs `sentence-transformers`
- `research/compare_qwen_zero_shot.py`: Qwen2.5-1.5B zero-shot
- `research/fine_tune_distilbert.py`: DistilBERT for two epochs

## Not in this package

- `node_modules` and the Next.js build cache. Run `npm install` the first time.
- The original training messages.
- The sign-language draft. It is not part of this fraud checker.
