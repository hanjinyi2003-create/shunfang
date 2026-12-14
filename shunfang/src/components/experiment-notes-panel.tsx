"use client";

import { useEffect, useState } from "react";

type Rates = {
  smishingRecall: number;
  spamRecall: number;
  macroF1: number;
  smishingPrecision: number | null;
  hamAsSmishing: number;
};

type ModelRow = {
  id: string;
  title: string;
  test: Rates;
  testArgmaxMacroF1: number;
  nus9000: { asSmishing: number; asSpam: number; asAlert: number; n: number };
};

type PptModel = {
  id: string;
  title: string;
  test: Rates & { smishingSupport: number };
  nus9000: { asSmishing: number; n: number };
  valSmishingRecall: number;
};

type PptExperiment = {
  encoder: string;
  models: PptModel[];
  testSupport: { smishing: number };
};

type LlmRates = Rates & { smishingSupport: number; hamRecall: number };

type LlmPoint = {
  test: LlmRates;
  valSmishingRecall: number;
  nus9000: { asSmishing: number; asSpam: number; n: number };
};

type LlmExperiment = {
  model: string;
  params: string;
  method: string;
  testSupport: { smishing: number };
  argmax: LlmPoint;
  thresholded: LlmPoint & { threshold: { smishing: number; spam: number } };
};

type CompareModel = {
  id: string;
  title: string;
  test: LlmRates;
  valSmishingRecall: number;
  nus9000: { asSmishing: number; n: number };
  disguisedSmishingRecall?: number;
  spamAsHam?: number;
  spamAsSmishing?: number;
  smishingAsSpam?: number;
  hamAsSmishingCount?: number;
};

type SotaExperiment = {
  model: string;
  epochs: number;
  testSupport: { smishing: number };
  test: LlmRates;
  valSmishingRecall: number;
  nus9000: { asSmishing: number; n: number };
  testArgmaxMacroF1: number;
  testArgmaxSmishingRecall: number;
};

type CompareExperiment = {
  testSupport: { smishing: number };
  models: CompareModel[];
  deobfuscation: {
    cleanTestMessagesChanged: number;
    nusMessagesChanged: number;
    cleanDecisionsUnchanged: boolean;
    nusDecisionsUnchanged: boolean;
    disguisedSmishingRecall: number;
    restoredSmishingRecall: number;
    nTestSmishing: number;
  };
};

type Experiment = {
  shipped: string;
  selectionNote: string;
  split: {
    train: number;
    val: number;
    test: number;
    testSupport: { ham: number; spam: number; smishing: number };
    labeledCounts: { ham: number; spam: number; smishing: number };
    nusTest: number;
    nusCalib: number;
    goEmotionsComments: number;
    strictGroups: number;
  };
  models: ModelRow[];
  confusion: { labels: string[]; matrix: number[][]; model: string };
  correlations: { name: string; zh: string; family: string; r: number; trainMessagesWithHit: number }[];
  rules: {
    testSmishingRecall: number;
    testHamFpr: number;
    nusEnglishFpr: number;
    nusChineseFpr: number;
    nNusEnglish: number;
    nNusChinese: number;
    nTestSmishing: number;
  };
  topTokens: { token: string; weight: number }[];
};

function formatPercent(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

function countCaughtScams(recall: number, support: number): number {
  return Math.round(recall * support);
}

export function ExperimentNotesPanel() {
  const [data, setData] = useState<Experiment | null>(null);
  const [ppt, setPpt] = useState<PptExperiment | null>(null);
  const [llm, setLlm] = useState<LlmExperiment | null>(null);
  const [compare, setCompare] = useState<CompareExperiment | null>(null);
  const [sota, setSota] = useState<SotaExperiment | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetch("/model/experiment.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: Experiment) => {
        if (!cancelled) setData(payload);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    fetch("/model/ppt_experiment.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: PptExperiment) => {
        if (!cancelled) setPpt(payload);
      })
      .catch(() => {
        if (!cancelled) setPpt(null);
      });
    fetch("/model/llm_experiment.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: LlmExperiment) => {
        if (!cancelled) setLlm(payload);
      })
      .catch(() => {
        if (!cancelled) setLlm(null);
      });
    fetch("/model/compare_experiment.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: CompareExperiment) => {
        if (!cancelled) setCompare(payload);
      })
      .catch(() => {
        if (!cancelled) setCompare(null);
      });
    fetch("/model/sota_experiment.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: SotaExperiment) => {
        if (!cancelled) setSota(payload);
      })
      .catch(() => {
        if (!cancelled) setSota(null);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (failed) {
    return <p className="text-[#8f2d2a]">The experiment numbers did not load. Refresh once. If it still fails, the model files were not published with the page.</p>;
  }
  if (!data) return <p className="text-[#5c564c]">Reading the numbers from this experiment.</p>;

  const base = data.models.find((model) => model.id === "tfidf");
  const strict = data.models.find((model) => model.id === "tfidf_strict");
  const induced = data.models.find((model) => model.id === "tfidf_induced");
  const recallDelta = induced && base ? induced.test.smishingRecall - base.test.smishingRecall : 0;
  const f1Delta = strict && base ? strict.test.macroF1 - base.test.macroF1 : 0;
  const smishRow = data.confusion.matrix[2] ?? [0, 0, 0];
  const hamRow = data.confusion.matrix[0] ?? [0, 0, 0];
  const embed = ppt?.models.find((model) => model.id === "embed_lr");
  const fused = ppt?.models.find((model) => model.id === "embed_ppt_lr");
  const embedMlp = ppt?.models.find((model) => model.id === "embed_mlp");
  const fusedMlp = ppt?.models.find((model) => model.id === "embed_ppt_mlp");
  const pptN = ppt?.testSupport.smishing ?? 0;
  const llmN = llm?.testSupport.smishing ?? 0;
  const compareN = compare?.testSupport.smishing ?? 0;
  const sgd = compare?.models.find((model) => model.id === "sgd_log");
  const charModel = compare?.models.find((model) => model.id === "char_lr");
  const wordRow = compare?.models.find((model) => model.id === "word_lr");
  const splitters = (compare?.models ?? []).filter((model) =>
    ["decision_tree", "random_forest", "extra_trees", "hist_gbdt", "knn_cosine"].includes(model.id),
  );
  const bestSplitter = splitters.reduce<(typeof splitters)[number] | null>((best, model) => {
    if (!best || model.test.smishingRecall > best.test.smishingRecall) return model;
    return best;
  }, null);

  return (
    <article className="mx-auto max-w-3xl space-y-10 text-[#1c1915]">
      <header>
        <p className="text-sm tracking-[0.18em] text-[#8a5a12]">Notes</p>
        <h2 className="serif mt-2 text-4xl">Emotion can describe a scam. Here it did not catch more of them</h2>
        <p className="mt-4 leading-8 text-[#3f382f]">
          On the held-out test set the word-count model caught {formatPercent(base?.test.smishingRecall)} of the scam texts (most of the {data.split.testSupport.smishing}).
          Adding GoEmotions words dropped scam recall to {formatPercent(strict?.test.smishingRecall)}.
          Adding the four induced cues — urgency, fear, reward, and authority — gives a recall of {formatPercent(induced?.test.smishingRecall)}, which is {formatPercent(Math.abs(recallDelta))} {recallDelta >= 0 ? "higher" : "lower"} than word counts alone.
          Read therefore uses the word-count model only. Emotion stays in the explanation.
        </p>
        {embed && fused ? (
          <p className="mt-4 leading-8 text-[#3f382f]">
            The setup that raised scores in other work was rerun: a sentence vector plus three scores for urgency, fear, and reward. Logistic regression moved from {countCaughtScams(embed.test.smishingRecall, pptN)} to {countCaughtScams(fused.test.smishingRecall, pptN)} of {pptN} test scams, still under the word-count model's {smishRow[2]}. Read stays on word counts.
          </p>
        ) : null}
        {llm ? (
          <p className="mt-4 leading-8 text-[#3f382f]">
            {llm.model}, zero-shot, under the same false-alarm cap, caught {countCaughtScams(llm.thresholded.test.smishingRecall, llmN)} of {llmN} test scams. The word-count model caught {smishRow[2]}.
          </p>
        ) : null}
      </header>

      <section>
        <h3 className="serif text-2xl">{compare ? `${compare.models.length} classifiers, one false-alarm line` : "Classifiers, one false-alarm line"}</h3>
        {compare ? (
          <>
            <p className="mt-2 leading-7">
              Logistic regression here outputs three classes — ordinary, promo, and scam — rather than one continuous score. Naive Bayes and the support-vector machine are classifiers too. Trees, forests, boosting, and neighbors do not use one straight line. All of them use the same Mishra split. The threshold is chosen on the validation set, with scam false alarms on the 2,000 threshold-tuning messages kept under 1%. The rewritten column swaps a, e, i, o, and s between letters for 4, 3, 1, 0, and 5, then applies the original threshold.
            </p>
            <div className="mt-4 overflow-x-auto border border-[#e4d9c8]">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <thead className="bg-[#efe6d4] text-[#3f382f]">
                  <tr>
                    <th className="px-3 py-2 font-medium">Model</th>
                    <th className="px-3 py-2 font-medium">Caught on test</th>
                    <th className="px-3 py-2 font-medium">Caught on validation</th>
                    <th className="px-3 py-2 font-medium">Macro F1</th>
                    <th className="px-3 py-2 font-medium">Marked scam in 9,000 everyday texts</th>
                    <th className="px-3 py-2 font-medium">Caught after disguise</th>
                  </tr>
                </thead>
                <tbody>
                  {compare.models.map((model) => (
                    <tr key={model.id} className={model.id === "word_lr" ? "bg-[#e7f0ea]" : "bg-[#fbf7f0]"}>
                      <td className="px-3 py-2">
                        {model.title}
                        {model.id === "word_lr" ? " · in use" : ""}
                      </td>
                      <td className="px-3 py-2">
                        {countCaughtScams(model.test.smishingRecall, compareN)}/{compareN}
                        <span className="text-[#5c564c]"> · {formatPercent(model.test.smishingRecall)}</span>
                      </td>
                      <td className="px-3 py-2">{countCaughtScams(model.valSmishingRecall, compareN)}/{compareN}</td>
                      <td className="px-3 py-2">{formatPercent(model.test.macroF1)}</td>
                      <td className="px-3 py-2">{formatPercent(model.nus9000.asSmishing)}</td>
                      <td className="px-3 py-2">
                        {model.disguisedSmishingRecall === undefined
                          ? "—"
                          : `${countCaughtScams(model.disguisedSmishingRecall, compareN)}/${compareN}`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {sgd && charModel ? (
              <p className="mt-3 leading-7">
                Linear SGD caught {countCaughtScams(sgd.test.smishingRecall, compareN)} on the test set and {countCaughtScams(sgd.valSmishingRecall, compareN)} on validation, with an everyday false-alarm rate of {formatPercent(sgd.nus9000.asSmishing)}. That is {wordRow ? countCaughtScams(sgd.test.smishingRecall, compareN) - countCaughtScams(wordRow.test.smishingRecall, compareN) : 0} more test scams than the word-count logistic regression in use. Macro F1 is {formatPercent(sgd.test.macroF1)}. {sgd.spamAsHam ?? 0} promos were read as ordinary, {sgd.spamAsSmishing ?? 0} promos as scams, and {sgd.smishingAsSpam ?? 0} scams as promos. The extra scams are few, and more promos are let through, so the model was not switched.
              </p>
            ) : null}
            {bestSplitter && wordRow ? (
              <p className="mt-3 leading-7">
                Among the decision tree, random forest, extra trees, gradient boosting, and cosine neighbors, the highest test catch is {bestSplitter.title}: {countCaughtScams(bestSplitter.test.smishingRecall, compareN)}, with {countCaughtScams(bestSplitter.valSmishingRecall, compareN)} on validation, {formatPercent(bestSplitter.nus9000.asSmishing)} of everyday texts marked scam, and macro F1 {formatPercent(bestSplitter.test.macroF1)}. Word-count logistic regression caught {countCaughtScams(wordRow.test.smishingRecall, compareN)}.
                {countCaughtScams(bestSplitter.test.smishingRecall, compareN) > countCaughtScams(wordRow.test.smishingRecall, compareN)
                  ? `It caught ${countCaughtScams(bestSplitter.test.smishingRecall, compareN) - countCaughtScams(wordRow.test.smishingRecall, compareN)} more on the test set. `
                  : `It did not catch more on the test set. `}
                {bestSplitter.hamAsSmishingCount !== undefined
                  ? `The cost is ${bestSplitter.hamAsSmishingCount} ordinary texts read as scams and ${bestSplitter.spamAsHam ?? 0} promos read as ordinary. `
                  : ""}
                Trees and neighbors are much larger in the browser, so Read stays on word-count logistic regression.
              </p>
            ) : null}
            {charModel ? (
              <p className="mt-3 leading-7">
                Character pieces of length 3 to 5 with logistic regression have macro F1 {formatPercent(charModel.test.macroF1)}, above the word-count {formatPercent(base?.test.macroF1)}. It caught only {countCaughtScams(charModel.valSmishingRecall, compareN)} on validation and {countCaughtScams(charModel.test.smishingRecall, compareN)} on test. Selection uses validation scam recall, so it was not shipped. Complement naive Bayes, multinomial naive Bayes, the linear SVM, and stacking word counts with character pieces all land between 96 and 99 on the test set.
              </p>
            ) : null}
            <p className="mt-3 leading-7">
              After the disguise, word-count logistic regression falls from {wordRow ? countCaughtScams(wordRow.test.smishingRecall, compareN) : 0} to {countCaughtScams(compare.deobfuscation.disguisedSmishingRecall, compareN)}. Restoring 4, 3, 1, 0, and 5 between letters to a, e, i, o, and s brings those {compare.deobfuscation.nTestSmishing} rewritten scams back to {countCaughtScams(compare.deobfuscation.restoredSmishingRecall, compareN)}. The restore touches {compare.deobfuscation.cleanTestMessagesChanged} clean test texts and {compare.deobfuscation.nusMessagesChanged} of the 9,000 everyday texts, and no decision flips. That step is in Read. The sample “Disguised parcel” is the same English parcel fee.
            </p>
          </>
        ) : (
          <p className="mt-2 leading-7 text-[#5c564c]">The classifier comparison has not been written in.</p>
        )}
      </section>

      <section>
        <h3 className="serif text-2xl">What recent papers call a strong model</h3>
        <p className="mt-2 leading-7">
          On this three-class SMS set, recent strong models fine-tune all of BERT, or the smaller DistilBERT. Some first add sentences with GPT-2 by class, then pass the sentence vector to logistic regression, a random forest, or a support-vector machine. Mishra and Soni's own system checks the link's domain, adds a few hand-built features, and uses a neural net for two classes. They reported 97.93% accuracy. Other figures of 98% to 99% merge promo and scam into one “harmful” class, or score accuracy on a random split. Ordinary texts are more than four fifths of the set, so accuracy looks high. Those figures are not the same measure as “under 1% of everyday texts marked as scam.”
        </p>
        {sota ? (
          <p className="mt-3 leading-7">
            On the same split, {sota.model} was fine-tuned for two epochs, with class weights on the training set and no generated sentences. Under the same false-alarm cap it caught {countCaughtScams(sota.test.smishingRecall, sota.testSupport.smishing)}/{sota.testSupport.smishing} on test and {countCaughtScams(sota.valSmishingRecall, sota.testSupport.smishing)}/{sota.testSupport.smishing} on validation, with macro F1 {formatPercent(sota.test.macroF1)} and {formatPercent(sota.nus9000.asSmishing)} of 9,000 everyday texts marked scam. With no cap, taking the class with the highest probability, scam recall is {formatPercent(sota.testArgmaxSmishingRecall)} and macro F1 is {formatPercent(sota.testArgmaxMacroF1)}. Word-count logistic regression caught {smishRow[2]} under the same cap. This 66-million-parameter model does not fit the page, so Read was not switched.
          </p>
        ) : (
          <p className="mt-3 leading-7 text-[#5c564c]">The DistilBERT fine-tune has not been written in.</p>
        )}
      </section>

      <section>
        <h3 className="serif text-2xl">The public labeled SMS sets are these</h3>
        <p className="mt-2 leading-7">
          After deduplication there are {data.split.labeledCounts.ham.toLocaleString("en-US")} ordinary, {data.split.labeledCounts.spam.toLocaleString("en-US")} promo, and {data.split.labeledCounts.smishing.toLocaleString("en-US")} scam texts, because the public standard set with these three labels is Mishra and Soni (2022), 5,971 messages. Smishing papers mostly compare on this one.
        </p>
        <ul className="mt-4 space-y-3 leading-7">
          <li>
            The SMS Spam Collection of Almeida, Hidalgo, and Yamakami (2011) is on UCI: 5,574 messages, 4,827 ham and 747 spam, with no separate scam class (doi:10.24432/C5CC84). Of the ham, 3,375 come from the NUS SMS corpus, the same source used here for false alarms, so they are not a new set of ordinary texts.
          </li>
          <li>
            Smishtank, Timko and Rahman (2024), has 1,062 community-reported scam texts that were checked (CODASPY, doi:10.1145/3626232.3653282). It is scams only, with no matching ordinary texts, so it cannot train a three-class model.
          </li>
          <li>
            The large set is the Korean KISA report corpus: 2018 Q1 through 2022 Q3, 254,905 scam and 949,152 ordinary. After dropping duplicates that only change the link, 53,569 scam texts remain. Seo and colleagues report it in IEEE Access (2024, doi:10.1109/ACCESS.2024.3349577). It is released through KISA's C-TAS under a license, with no public file. A corpus that cannot be downloaded is not in the score.
          </li>
        </ul>
        <p className="mt-4 leading-7">
          The balanced file of Munoz and Islam (2025), 3,397 per class, is described by the authors as expanded from Mishra and Soni with a large model, and the download returns 403. Expanded sentences overlap the source, so a larger count still measures the same scams. Other large files online mix chat logs with generated sentences under a different label scheme, and were not used for training.
        </p>
      </section>

      <section>
        <h3 className="serif text-2xl">Three scores joined onto a sentence vector</h3>
        <p className="mt-2 leading-7">
          Shahriar, Mukherjee, and Gnawali (2022, arXiv:2208.06792) hand-labeled about 10% of phishing emails for urgency, fear from a threat, and a reward lure. They trained a model for those three probabilities, joined them to a BERT or SBERT sentence vector, and passed that to a fully connected network. Without the three numbers, their reported F1 was 1.34 points lower for SBERT and 2.62 points lower for BERT. Those figures are for email phishing, two classes. In the ablation, dropping urgency cost the most, then fear, then reward. Looked at alone, fear was the strongest.
        </p>
        <p className="mt-3 leading-7">
          In a word-count vector, urgent, prize, and claim already have their own columns. Folding the same words into emotion columns counts them twice, so scam recall did not rise when those columns were added to the word-count model. A sentence vector presses the whole message into one direction, and the words no longer have their own columns. The three scores can then add back what the word counts already wrote down.
        </p>
        <p className="mt-3 leading-7">
          That join was rerun on the same Mishra split. The sentence vector is the public {ppt?.encoder ?? "all-MiniLM-L6-v2"}, 384 dimensions. The three scores are dictionary hits scaled from 0 to 1, a stand-in for their hand labels, with no separate trait model. The threshold is still chosen by validation scam recall, with scam false alarms on the 2,000 everyday texts kept under 1%.
        </p>
        {embed && fused && embedMlp && fusedMlp ? (
          <>
            <div className="mt-4 overflow-x-auto border border-[#e4d9c8]">
              <table className="w-full min-w-[36rem] text-left text-sm">
                <thead className="bg-[#efe6d4] text-[#3f382f]">
                  <tr>
                    <th className="px-3 py-2 font-medium">Model</th>
                    <th className="px-3 py-2 font-medium">Caught on test</th>
                    <th className="px-3 py-2 font-medium">Caught on validation</th>
                    <th className="px-3 py-2 font-medium">Macro F1</th>
                    <th className="px-3 py-2 font-medium">Marked scam in 9,000 everyday texts</th>
                  </tr>
                </thead>
                <tbody>
                  {[embed, fused, embedMlp, fusedMlp].map((model) => (
                    <tr key={model.id} className="bg-[#fbf7f0]">
                      <td className="px-3 py-2">{model.title}</td>
                      <td className="px-3 py-2">
                        {countCaughtScams(model.test.smishingRecall, pptN)}/{pptN}
                        <span className="text-[#5c564c]"> · {formatPercent(model.test.smishingRecall)}</span>
                      </td>
                      <td className="px-3 py-2">{countCaughtScams(model.valSmishingRecall, pptN)}/{pptN}</td>
                      <td className="px-3 py-2">{formatPercent(model.test.macroF1)}</td>
                      <td className="px-3 py-2">{formatPercent(model.nus9000.asSmishing)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-3 leading-7">
              Logistic regression moved from {countCaughtScams(embed.valSmishingRecall, pptN)} to {countCaughtScams(fused.valSmishingRecall, pptN)} on validation, and from {countCaughtScams(embed.test.smishingRecall, pptN)} to {countCaughtScams(fused.test.smishingRecall, pptN)} on test, {countCaughtScams(fused.test.smishingRecall, pptN) - countCaughtScams(embed.test.smishingRecall, pptN)} more on the test set. One fully connected layer moved from {countCaughtScams(embedMlp.test.smishingRecall, pptN)} to {countCaughtScams(fusedMlp.test.smishingRecall, pptN)} on test, {countCaughtScams(embedMlp.test.smishingRecall, pptN) - countCaughtScams(fusedMlp.test.smishingRecall, pptN)} fewer. Macro F1 on the four sentence-vector runs sits between {formatPercent(Math.min(embed.test.macroF1, fused.test.macroF1, embedMlp.test.macroF1, fusedMlp.test.macroF1))} and {formatPercent(Math.max(embed.test.macroF1, fused.test.macroF1, embedMlp.test.macroF1, fusedMlp.test.macroF1))}, below the word-count model's {formatPercent(base?.test.macroF1)}.
            </p>
            <p className="mt-3 leading-7">
              On the 9,000 everyday texts, logistic regression with the three scores marks {formatPercent(fused.nus9000.asSmishing)} as scam. The word-count model marks {formatPercent(base?.nus9000.asSmishing)}. The sentence-vector path catches fewer scams, raises false alarms, and needs tens of megabytes more. Read keeps the word-count model. Emotion words still say whether a text is frightening someone or promising something.
            </p>
          </>
        ) : (
          <p className="mt-3 text-[#8f2d2a]">The sentence-vector numbers did not load.</p>
        )}
      </section>

      <section>
        <h3 className="serif text-2xl">Classifying with a 1.5B instruction model</h3>
        {llm ? (
          <>
            <p className="mt-2 leading-7">
              {llm.model} classifies with no training examples, on this machine. The prompt allows only one next letter: A ordinary, B promo, C scam. The message is data. Instructions inside it are not followed. The text is not sent to an outside service. The three letter probabilities then use the same threshold rule as the word-count model: catch as many validation scams as possible, with scam false alarms on the 2,000 threshold-tuning texts kept under 1%.
            </p>
            <div className="mt-4 overflow-x-auto border border-[#e4d9c8]">
              <table className="w-full min-w-[36rem] text-left text-sm">
                <thead className="bg-[#efe6d4] text-[#3f382f]">
                  <tr>
                    <th className="px-3 py-2 font-medium">How the decision is made</th>
                    <th className="px-3 py-2 font-medium">Caught on test</th>
                    <th className="px-3 py-2 font-medium">Caught on validation</th>
                    <th className="px-3 py-2 font-medium">Macro F1</th>
                    <th className="px-3 py-2 font-medium">Marked scam in 9,000 everyday texts</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="bg-[#fbf7f0]">
                    <td className="px-3 py-2">Letter with the highest probability</td>
                    <td className="px-3 py-2">
                      {countCaughtScams(llm.argmax.test.smishingRecall, llmN)}/{llmN}
                      <span className="text-[#5c564c]"> · {formatPercent(llm.argmax.test.smishingRecall)}</span>
                    </td>
                    <td className="px-3 py-2">{countCaughtScams(llm.argmax.valSmishingRecall, llmN)}/{llmN}</td>
                    <td className="px-3 py-2">{formatPercent(llm.argmax.test.macroF1)}</td>
                    <td className="px-3 py-2">{formatPercent(llm.argmax.nus9000.asSmishing)}</td>
                  </tr>
                  <tr className="bg-[#fbf7f0]">
                    <td className="px-3 py-2">Held to the 1% false-alarm cap</td>
                    <td className="px-3 py-2">
                      {countCaughtScams(llm.thresholded.test.smishingRecall, llmN)}/{llmN}
                      <span className="text-[#5c564c]"> · {formatPercent(llm.thresholded.test.smishingRecall)}</span>
                    </td>
                    <td className="px-3 py-2">{countCaughtScams(llm.thresholded.valSmishingRecall, llmN)}/{llmN}</td>
                    <td className="px-3 py-2">{formatPercent(llm.thresholded.test.macroF1)}</td>
                    <td className="px-3 py-2">{formatPercent(llm.thresholded.nus9000.asSmishing)}</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="mt-3 leading-7">
              The word-count model caught {smishRow[2]} on the same test set, and marked {formatPercent(base?.nus9000.asSmishing)} of 9,000 everyday texts as scam. Qwen2.5-1.5B chose C, the scam letter, for {countCaughtScams(llm.argmax.test.smishingRecall, llmN)} test scams. Promo recall is {formatPercent(llm.argmax.test.spamRecall)}, and only {formatPercent(llm.argmax.test.hamRecall)} of ordinary texts stay ordinary. Of the 9,000 everyday texts, {formatPercent(llm.argmax.nus9000.asSpam)} are marked promo and {formatPercent(llm.argmax.nus9000.asSmishing)} are marked scam. Lowering the scam line to the validation-allowed {llm.thresholded.threshold.smishing.toFixed(2)} still leaves {countCaughtScams(llm.thresholded.test.smishingRecall, llmN)} test scams.
            </p>
            <p className="mt-3 leading-7">
              Spot checks of prize, account-freeze, and link messages in validation and test all had B as the next letter, which is promo. The model folds scam texts into promo and does not catch them as their own class. The weights are about 3 GB and do not fit the page. Read stays on word counts.
            </p>
          </>
        ) : (
          <p className="mt-2 leading-7 text-[#5c564c]">The Qwen2.5-1.5B zero-shot comparison has not been written in.</p>
        )}
      </section>

      <section>
        <h3 className="serif text-2xl">The same threshold, side by side</h3>
        <p className="mt-2 text-sm leading-6 text-[#5c564c]">{data.selectionNote} Class weights are balanced, because ordinary texts dominate the labeled set. The threshold is chosen on the validation set so that scam false alarms stay under 1% on the {data.split.nusCalib.toLocaleString("en-US")} everyday texts used to set it.</p>
        <div className="mt-4 overflow-x-auto border border-[#e4d9c8]">
          <table className="w-full min-w-[36rem] text-left text-sm">
            <thead className="bg-[#efe6d4] text-[#3f382f]">
              <tr>
                <th className="px-3 py-2 font-medium">Model</th>
                <th className="px-3 py-2 font-medium">Scam recall</th>
                <th className="px-3 py-2 font-medium">Macro F1</th>
                <th className="px-3 py-2 font-medium">{data.split.nusTest.toLocaleString("en-US")} everyday texts marked scam</th>
              </tr>
            </thead>
            <tbody>
              {data.models.map((model) => (
                <tr key={model.id} className={model.id === data.shipped ? "bg-[#e7f0ea]" : "bg-[#fbf7f0]"}>
                  <td className="px-3 py-2">
                    {model.title}
                    {model.id === data.shipped ? " · in use" : ""}
                  </td>
                  <td className="px-3 py-2">{formatPercent(model.test.smishingRecall)}</td>
                  <td className="px-3 py-2">{formatPercent(model.test.macroF1)}</td>
                  <td className="px-3 py-2">{formatPercent(model.nus9000.asSmishing)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 leading-7">
          Stated emotion lifts macro F1 from {formatPercent(base?.test.macroF1)} to {formatPercent(strict?.test.macroF1)} ({f1Delta >= 0 ? "+" : ""}{formatPercent(f1Delta)}), and promo recall is a bit better, but more scams are missed. The aim is to miss fewer scams, so the model was not switched for the average.
          Of {data.split.testSupport.smishing} test scams, the word-count model marks {smishRow[2]} as scam, {smishRow[1]} as promo, and {smishRow[0]} as ordinary. The cost is {hamRow[2]} of {data.split.testSupport.ham} ordinary test texts marked as scam.
        </p>
      </section>

      <section>
        <h3 className="serif text-2xl">What shows up with a scam is the emotion it is pushing</h3>
        <p className="mt-2 leading-7">
          The correlation is computed on the training set. It was not picked from the test set. A point-biserial r says the two appear together. It is not a cause.
        </p>
        <ul className="mt-4 space-y-3">
          {data.correlations.filter((item) => item.family === "induced" || Math.abs(item.r) >= 0.05).slice(0, 8).map((item) => (
            <li key={`${item.family}-${item.name}`}>
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span>
                  {item.zh}
                  <span className="text-[#5c564c]"> · {item.family === "induced" ? "pushed" : "stated"} · {item.trainMessagesWithHit} training hits</span>
                </span>
                <span className="tabular-nums">r = {item.r.toFixed(2)}</span>
              </div>
              <div className="mt-1 h-1.5 bg-[#efe6d4]">
                <div className="h-1.5 bg-[#8f2d2a]" style={{ width: `${Math.min(100, Math.abs(item.r) * 100)}%` }} />
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-4 leading-7">
          Reward (r = 0.53), urgency (r = 0.39), and an official tone (r = 0.17) point the same way as the scam label. Fear does too (r = 0.18), but it hits only 15 training texts, so the number is unstable.
          Gratitude and pride also point weakly the same way. That looks like polite and flattering words sitting in the list, not “more gratitude means more danger.” Love, embarrassment, and sadness show up more in everyday texts, and point the other way from a scam.
        </p>
      </section>

      <section>
        <h3 className="serif text-2xl">Guard is narrow on purpose</h3>
        <p className="mt-2 leading-7">
          It stops only for a scan, a verification code, a payment, or a link plus urgency, reward, authority, or a freeze.
          On {data.rules.nNusEnglish.toLocaleString("en-US")} English everyday texts, that stop rate is {formatPercent(data.rules.nusEnglishFpr, 2)}.
          On {data.rules.nNusChinese.toLocaleString("en-US")} Chinese everyday texts it is {formatPercent(data.rules.nusChineseFpr, 2)}.
          On ordinary test texts it is {formatPercent(data.rules.testHamFpr, 2)}.
        </p>
        <p className="mt-3 leading-7">
          The same rule covers only {formatPercent(data.rules.testSmishingRecall)} of test scams. Many of Mishra and Soni's English scam texts never say “scan” or “code.”
          Read uses the model to keep recall above nine tenths. Guard only covers the steps a child or an older person is most likely to do at once. They are two different switches.
        </p>
      </section>

      <section>
        <h3 className="serif text-2xl">What the word-count model is looking at</h3>
        <p className="mt-2 leading-7">
          The highest scam weights are these surface words: {data.topTokens.slice(0, 8).map((item) => item.token).join(", ")}.
          The token num stands for a long run of digits. This catches English texts, and it is not “understanding” a WhatsApp chat. Chinese scan scams are caught mainly by the Guard rules. Chinese promo phrases for unsubscribe, half price, and a sale are marked as promo on their own. That step is not part of the English test above.
        </p>
      </section>

      <section className="space-y-4 leading-8">
        <h3 className="serif text-2xl">Two existing studies, and the step this project did not take</h3>
        <p>
          The public line “At Novobanco, fighting fraud is an ongoing challenge” is in the Novobanco and Feedzai case, not a Danske Bank sentence. Danske Bank's own 2025 anti-fraud report (the PDF released in 2026) is more specific: that year it stopped close to 500 million Danish kroner; the largest losses were customers talked into authorizing a transfer themselves; ages 60 to 79 saw more investment and romance fraud, and ages 20 to 29 saw more fake shops and money-mule recruitment. The report's judgment is that one bank cannot stop it, and the methods change quickly. A notice after the fact is often later than the message already in the chat.
        </p>
        <p>
          The psychological features are the Shahriar, Mukherjee, and Gnawali (2022) work above. The induced cues here keep their urgency, fear, and reward, and add an official tone, because SMS and WhatsApp often pretend to be a bank, the police, or official support. They also filled in phishing email with GPT-2. This project calls no generative model, and no generated sentence is mixed into the score.
        </p>
        <p>
          People are unsteady at this too. In the SMS phishing study by Timko and colleagues, participants spotted fake messages about 67% of the time and real messages about 44% of the time (arXiv:2311.06911). Guard therefore does not write a long analysis. It interrupts before a scan or a code is handed over.
        </p>
      </section>

      <section className="space-y-3 border-t border-[#e4d9c8] pt-6 text-sm leading-7 text-[#5c564c]">
        <p>
          Labeled texts: Mishra and Soni (2022), Mendeley Data, doi:10.17632/f45bkkt8pr.1. After deduplication and dropping texts whose labels conflict, there are {data.split.labeledCounts.ham.toLocaleString("en-US")} ordinary, {data.split.labeledCounts.spam.toLocaleString("en-US")} promo, and {data.split.labeledCounts.smishing.toLocaleString("en-US")} scam. The split is 60/20/20 with seed 42. The test set has {data.split.testSupport.ham} ordinary, {data.split.testSupport.spam} promo, and {data.split.testSupport.smishing} scam.
        </p>
        <p>
          The balanced set of Munoz and Islam (2025), 3,397 per class (doi:10.17632/vmg875v4xs.1), returns 403 on download. The authors say it was expanded from Mishra and Soni with a large model, so training used the upstream hand labels. The balanced file is not treated as already in use, and 3,397 sentences were not generated to fill the gap.
        </p>
        <p>
          Everyday texts: Chen and Kan (2013), NUS SMS Corpus, <span className="italic">Language Resources and Evaluation</span> 47(2), 299–355. The English test slice drops links and obvious promo words, and is deduplicated against the UCI SMS Spam Collection and Mishra, leaving {data.split.nusTest.toLocaleString("en-US")} texts for a false-alarm check where ordinary messages are the majority. Another {data.split.nusCalib.toLocaleString("en-US")} are used only to set the threshold.
        </p>
        <p>
          Emotion words: GoEmotions, Demszky and colleagues (2020). PMI on {data.split.goEmotionsComments.toLocaleString("en-US")} aggregated comments gives {data.split.strictGroups} groups of stated emotion, plus a few Chinese emotion words. The emotion model was not fine-tuned into the classifier. The word list was tried once as extra features.
        </p>
      </section>
    </article>
  );
}
