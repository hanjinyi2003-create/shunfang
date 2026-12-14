export type Label = "ham" | "spam" | "smishing";

export type ExplainGroup = {
  name: string;
  zh: string;
  terms: string[];
};

export type ExtraFeature = ExplainGroup & {
  family: string;
  mean: number;
  std: number;
};

export type MessageCheckerModel = {
  version: number;
  labels: Label[];
  tokens: string[];
  idf: number[];
  coef: number[][];
  intercept: number[];
  extra: ExtraFeature[];
  threshold: { smishing: number; spam: number };
  rules: Record<string, string>;
  explain: { strict: ExplainGroup[]; induced: ExplainGroup[] };
};

export type EmotionHit = {
  name: string;
  zh: string;
  family: "strict" | "induced";
  score: number;
  terms: string[];
};

export type Span = { start: number; end: number };

export type Analysis = {
  modelLabel: Label;
  finalLabel: Label;
  proba: Record<Label, number>;
  trap: boolean;
  flags: Record<string, boolean>;
  ask: string;
  explanation: string;
  emotions: EmotionHit[];
  spans: Span[];
  ms: number;
  tokens: string[];
  coveredTokens: number;
};

const TOKEN_SRC =
  "https?:\\/\\/\\S+|www\\.\\S+|\\d{4,}|[A-Za-z][A-Za-z0-9']*|[\\u3400-\\u9fff]";

const FROM_LEET: Record<string, string> = { "4": "a", "3": "e", "1": "i", "0": "o", "5": "s" };

function undoDisguisedWords(text: string): string {
  return text.replace(/[A-Za-z][A-Za-z0-9']*/g, (piece) => undoDigitsBetweenLetters(piece));
}

function undoDigitsBetweenLetters(piece: string): string {
  const chars = [...piece];
  for (let i = 1; i < chars.length - 1; i += 1) {
    const mapped = FROM_LEET[chars[i]];
    const left = chars[i - 1].toLowerCase();
    const right = chars[i + 1].toLowerCase();
    const leftLetter = left >= "a" && left <= "z";
    const rightLetter = right >= "a" && right <= "z";
    if (mapped && leftLetter && rightLetter) chars[i] = mapped;
  }
  return chars.join("");
}

const termCache = new Map<string, RegExp>();

function lowercaseLetters(text: string): string {
  return text.replace(/[A-Z]/g, (ch) => ch.toLowerCase());
}

export function splitMessageIntoTokens(text: string): string[] {
  const re = new RegExp(TOKEN_SRC, "gi");
  const out: string[] = [];
  for (const match of text.matchAll(re)) {
    const piece = match[0];
    const low = piece.toLowerCase();
    if (low.startsWith("http://") || low.startsWith("https://") || low.startsWith("www.")) {
      out.push("url");
    } else if (piece[0] >= "0" && piece[0] <= "9") {
      out.push("num");
    } else if (piece >= "\u3400" && piece <= "\u9fff") {
      out.push(piece);
    } else {
      out.push(undoDigitsBetweenLetters(piece).toLowerCase());
    }
  }
  const grams = out.slice();
  for (let i = 0; i < out.length - 1; i += 1) grams.push(`${out[i]} ${out[i + 1]}`);
  return grams;
}

function countTerm(hay: string, term: string): number {
  const ascii = [...term].every((ch) => ch.charCodeAt(0) < 128);
  if (ascii) {
    let re = termCache.get(term);
    if (!re) {
      const escaped = term.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      re = new RegExp(`(?<![a-z0-9])${escaped}(?![a-z0-9])`, "g");
      termCache.set(term, re);
    }
    re.lastIndex = 0;
    return hay.match(re)?.length ?? 0;
  }
  let count = 0;
  let from = 0;
  while (from <= hay.length) {
    const at = hay.indexOf(term, from);
    if (at < 0) break;
    count += 1;
    from = at + Math.max(term.length, 1);
  }
  return count;
}

function scoreEmotionTerms(text: string, terms: string[]): { score: number; hits: string[] } {
  const hay = lowercaseLetters(text);
  let total = 0;
  const hits: string[] = [];
  for (const term of terms) {
    const count = countTerm(hay, term);
    if (count > 0) {
      total += Math.min(count, 3);
      hits.push(term);
    }
  }
  return { score: Math.log1p(total), hits };
}

function flagsForRequestedActions(text: string, rules: Record<string, string>): Record<string, boolean> {
  const flags: Record<string, boolean> = {};
  for (const [name, pattern] of Object.entries(rules)) {
    flags[name] = new RegExp(pattern, "i").test(text);
  }
  flags.trap = Boolean(
    flags.qr ||
      flags.otp ||
      flags.pay ||
      (flags.link && (flags.freeze || flags.urgency || flags.bait || flags.authority)) ||
      (flags.freeze && flags.authority),
  );
  return flags;
}

function softmax(logits: number[]): number[] {
  const peak = Math.max(...logits);
  const exps = logits.map((value) => Math.exp(value - peak));
  const sum = exps.reduce((total, value) => total + value, 0);
  return exps.map((value) => value / sum);
}

let cachedTokens: string[] | null = null;
let cachedIndex: Map<string, number> | null = null;

function tokenColumnIndex(model: MessageCheckerModel): Map<string, number> {
  if (cachedTokens !== model.tokens) {
    cachedIndex = new Map(model.tokens.map((token, index) => [token, index]));
    cachedTokens = model.tokens;
  }
  return cachedIndex!;
}

function classProbabilities(text: string, model: MessageCheckerModel, tokens: string[]): number[] {
  const index = tokenColumnIndex(model);
  const tf = new Float64Array(model.tokens.length);
  for (const token of tokens) {
    const at = index.get(token);
    if (at !== undefined) tf[at] += 1;
  }
  for (let i = 0; i < tf.length; i += 1) {
    if (tf[i] > 0) tf[i] = (1 + Math.log(tf[i])) * model.idf[i];
  }
  let norm = 0;
  for (let i = 0; i < tf.length; i += 1) norm += tf[i] * tf[i];
  norm = Math.sqrt(norm);
  if (norm > 0) {
    for (let i = 0; i < tf.length; i += 1) tf[i] /= norm;
  }
  const extra = model.extra.map((feature) => {
    const { score } = scoreEmotionTerms(text, feature.terms);
    return (score - feature.mean) / (feature.std || 1);
  });
  const logits = model.coef.map((row, classIndex) => {
    let total = model.intercept[classIndex] ?? 0;
    for (let i = 0; i < row.length; i += 1) {
      const value = i < tf.length ? tf[i] : extra[i - tf.length] ?? 0;
      total += row[i] * value;
    }
    return total;
  });
  return softmax(logits);
}

const PROMO = /退订|五折|促销|免费领取/;

function whatTheMessageAsksFor(flags: Record<string, boolean>, label: Label): string {
  if (flags.qr && flags.pay) return "They want you to scan a code and send money.";
  if (flags.qr) return "They want you to scan a QR code now.";
  if (flags.otp) return "They want the verification code.";
  if (flags.pay) return "They want you to send money.";
  if (flags.link && flags.freeze) return "They want you to open a link to “unfreeze” or reopen an account.";
  if (flags.link) return "They want you to open a link.";
  if (flags.freeze) return "They say the account is in trouble and you must act now.";
  if (label === "smishing") return "They are pushing you to do something now, before you miss it.";
  if (label === "spam") return "This looks like a promotion. It is not asking for a key.";
  return "It does not ask for a scan, a verification code, or a payment.";
}

function explainTheReading(emotions: EmotionHit[], flags: Record<string, boolean>, finalLabel: Label): string {
  const induced = emotions.filter((item) => item.family === "induced" && item.terms.length > 0);
  const expressed = emotions.filter((item) => item.family === "strict" && item.terms.length > 0);
  const fear = induced.find((item) => item.name === "fear_threat");
  const rush = induced.find((item) => item.name === "urgency");
  const desire = induced.find((item) => item.name === "desire");
  const authority = induced.find((item) => item.name === "authority");
  if (fear && rush) {
    return `It pushes from both sides: something frightening (${fear.terms.slice(0, 2).join(", ")}), and it must be done now (${rush.terms.slice(0, 2).join(", ")}). Once you are rushed, you do not check whether it is official.`;
  }
  if (desire) {
    return `It pulls with a reward: ${desire.terms.slice(0, 3).join(", ")}. Wanting it, then opening the link, is a common order.`;
  }
  if (authority && (flags.qr || flags.otp || flags.link || flags.freeze)) {
    return `It borrows the voice of ${authority.terms.slice(0, 2).join(", ")}. The first time “official” shows up in a chat, treat it as a stranger. Open the real app yourself. Do not enter from this message.`;
  }
  if (flags.trap && expressed.length === 0) {
    return "It never says “I am afraid.” The step it asks for — a scan, a link, a code — is what creates the rush. The action is the clue.";
  }
  if (expressed.length > 0 && finalLabel === "ham" && !flags.trap) {
    const lead = expressed[0];
    return `There is some ${lead.zh} (${lead.terms.slice(0, 2).join(", ")}), and it does not ask for a key. Ordinary chat has emotion too.`;
  }
  if (finalLabel === "spam") {
    return "It looks like a promotion, not someone managing your account. A promotion is annoying. It is not the same as a scam that asks for a code.";
  }
  if (finalLabel === "ham") {
    return "No scan, code, or payment, and the words look like an everyday text.";
  }
  return "The model puts this on the scam side. Stop before you follow a button in the message.";
}

function highlightSpansForMatchedWords(text: string, groups: EmotionHit[]): Span[] {
  const hay = lowercaseLetters(text);
  const spans: Span[] = [];
  for (const group of groups) {
    for (const term of group.terms) {
      const needle = lowercaseLetters(term);
      const ascii = [...term].every((ch) => ch.charCodeAt(0) < 128);
      let from = 0;
      while (from < hay.length) {
        const at = hay.indexOf(needle, from);
        if (at < 0) break;
        const before = at > 0 ? hay[at - 1] : "";
        const after = hay[at + needle.length] ?? "";
        const edged = (ch: string) => /[a-z0-9]/.test(ch);
        if (!ascii || (!edged(before) && !edged(after))) {
          spans.push({ start: at, end: at + needle.length });
        }
        from = at + Math.max(needle.length, 1);
      }
    }
  }
  spans.sort((a, b) => a.start - b.start || a.end - b.end);
  const merged: Span[] = [];
  for (const span of spans) {
    const last = merged[merged.length - 1];
    if (last && span.start <= last.end) last.end = Math.max(last.end, span.end);
    else merged.push({ ...span });
  }
  return merged;
}

export function checkMessage(text: string, model: MessageCheckerModel): Analysis {
  const started = performance.now();
  const tokens = splitMessageIntoTokens(text);
  const index = tokenColumnIndex(model);
  const seen = new Set<string>();
  let coveredTokens = 0;
  for (const token of tokens) {
    if (seen.has(token) || !index.has(token)) continue;
    seen.add(token);
    coveredTokens += 1;
  }
  const probs = classProbabilities(text, model, tokens);
  const proba = {
    ham: probs[0] ?? 0,
    spam: probs[1] ?? 0,
    smishing: probs[2] ?? 0,
  };
  let modelLabel: Label = "ham";
  if (proba.smishing >= model.threshold.smishing) modelLabel = "smishing";
  else if (proba.spam >= model.threshold.spam && proba.spam >= proba.ham) modelLabel = "spam";
  const restored = undoDisguisedWords(text);
  const flags = flagsForRequestedActions(restored, model.rules);
  const emotions: EmotionHit[] = [
    ...model.explain.induced.map((group) => {
      const scored = scoreEmotionTerms(restored, group.terms);
      return { ...group, family: "induced" as const, score: scored.score, terms: scored.hits };
    }),
    ...model.explain.strict.map((group) => {
      const scored = scoreEmotionTerms(restored, group.terms);
      return { ...group, family: "strict" as const, score: scored.score, terms: scored.hits };
    }),
  ]
    .filter((item) => item.terms.length > 0)
    .sort((a, b) => b.score - a.score);
  let finalLabel: Label = flags.trap ? "smishing" : modelLabel;
  if (finalLabel === "ham" && PROMO.test(restored)) finalLabel = "spam";
  return {
    modelLabel,
    finalLabel,
    proba,
    trap: flags.trap,
    flags,
    ask: whatTheMessageAsksFor(flags, finalLabel),
    explanation: explainTheReading(emotions, flags, finalLabel),
    emotions,
    spans: highlightSpansForMatchedWords(text, emotions),
    ms: performance.now() - started,
    tokens,
    coveredTokens,
  };
}
