export type UrlLabel = "short_link" | "unofficial_link" | "normal" | "brand_impersonation" | "suspicious";

export type UrlCall = {
  url: string;
  host: string;
  label: UrlLabel;
  brand: string | null;
  score: number;
  stage: 0 | 1;
};

export type UrlModel = {
  threshold: number;
  intercept: number;
  mean: number[];
  scale: number[];
  coef_b64: string;
};

const N_FEATURES = 65536;

const SHORTENERS = [
  "bit.ly", "bitly.com", "tinyurl.com", "t.co", "goo.gl", "ow.ly", "is.gd",
  "buff.ly", "cutt.ly", "rebrand.ly", "shorturl.at", "rb.gy", "t.ly", "tiny.cc",
  "qrco.de", "scanned.page", "adf.ly", "bc.vc", "soo.gd", "s.id", "v.gd",
  "clck.ru", "qr.ae", "lnkd.in", "db.tt", "youtu.be", "short.io", "linktr.ee",
  "tiny.one", "bl.ink", "short.gy", "t.me",
];

const HOST_SUFFIXES = [
  "vercel.app", "netlify.app", "github.io", "gitlab.io", "pages.dev",
  "web.app", "firebaseapp.com", "appspot.com", "blogspot.com", "blogspot.md",
  "wordpress.com", "weebly.com", "wixsite.com", "gitbook.io",
  "000webhostapp.com", "herokuapp.com", "azurewebsites.net", "glitch.me",
  "webflow.io", "godaddysites.com", "mybluehost.me", "repl.co", "surge.sh",
  "render.com", "fly.dev", "workers.dev", "square.site", "notion.site",
  "carrd.co", "webnode.com", "site123.me", "mystrikingly.com", "duckdns.org",
  "ngrok.io", "trycloudflare.com",
];

const HOST_EXACT = [
  "docs.google.com", "sites.google.com", "drive.google.com", "script.google.com",
  "storage.googleapis.com", "forms.gle",
];

const OFFICIAL_GOOGLE = new Set([
  "share.google", "maps.google.com", "www.google.com", "google.com",
  "accounts.google.com", "mail.google.com", "photos.google.com",
]);

const BRANDS: [string, string[]][] = [
  ["google", ["google.com", "gmail.com", "youtube.com", "youtu.be", "google.co.uk", "share.google"]],
  ["paypal", ["paypal.com", "paypal.me"]],
  ["apple", ["apple.com", "icloud.com", "apple.co.uk"]],
  ["microsoft", ["microsoft.com", "live.com", "office.com", "office365.com", "outlook.com", "msn.com"]],
  ["amazon", ["amazon.com", "amazon.co.uk", "amazon.de", "amazonaws.com"]],
  ["facebook", ["facebook.com", "fb.com", "facebook.net"]],
  ["meta", ["meta.com", "facebook.com"]],
  ["instagram", ["instagram.com"]],
  ["whatsapp", ["whatsapp.com", "whatsapp.net"]],
  ["metamask", ["metamask.io"]],
  ["binance", ["binance.com"]],
  ["coinbase", ["coinbase.com"]],
  ["allegro", ["allegro.pl", "allegro.com"]],
  ["netflix", ["netflix.com"]],
  ["steam", ["steampowered.com", "steamcommunity.com"]],
  ["telegram", ["telegram.org", "t.me"]],
  ["walletconnect", ["walletconnect.com", "walletconnect.org"]],
  ["dpd", ["dpd.com"]],
  ["linkedin", ["linkedin.com"]],
  ["adobe", ["adobe.com"]],
  ["dropbox", ["dropbox.com"]],
  ["spotify", ["spotify.com"]],
  ["vk", ["vk.com", "vk.ru"]],
  ["dhl", ["dhl.com"]],
  ["fedex", ["fedex.com"]],
  ["icloud", ["icloud.com", "apple.com"]],
  ["outlook", ["outlook.com", "office.com", "live.com"]],
  ["office", ["office.com", "office365.com", "microsoft.com"]],
];

const CONFUSABLES: Record<string, string> = {
  "0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t",
  "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x",
  "і": "i", "ӏ": "l", "ј": "j", "ѕ": "s", "һ": "h", "ԁ": "d", "ѵ": "v",
  "κ": "k", "ο": "o", "α": "a", "ε": "e", "ι": "i", "τ": "t", "υ": "u",
  "ɡ": "g", "ℓ": "l", "ｎ": "n", "ｍ": "m",
};

const SUSPICIOUS_TLDS = new Set([
  "xyz", "sbs", "top", "click", "tk", "ml", "gq", "cf", "ga", "rest",
  "buzz", "monster", "quest", "cam", "cyou", "cfd", "bond", "lol", "icu",
  "zip", "mov", "support", "review", "country", "stream", "download", "work",
]);

const BARE_WORDS = new Set([
  "login", "verify", "secure", "account", "update", "wallet", "signin",
  "password", "banking", "airdrop", "protect", "badge", "unlock", "recovery",
]);

const MULTI_PART = new Set([
  "co.uk", "org.uk", "ac.uk", "com.au", "net.au", "co.jp", "com.br", "com.cn",
  "co.kr", "com.mx", "co.za", "com.tr", "com.tw", "com.hk", "co.in", "com.ar",
]);

const USER_CONTENT = new Set(["docs", "sites", "script", "storage", "forms", "drive", "groups"]);
const ALLOWED_PREFIX = new Set(["", "www", "mail", "accounts", "login", "jobs", "maps", "pay", "m", "mobile"]);

function hostEndsWithDomain(host: string, item: string): boolean {
  return host === item || host.endsWith(`.${item}`);
}

export function hostnameFromUrl(input: string): string {
  const text = input.trim();
  if (!text) return "";
  try {
    const parsed = new URL(text.includes("://") ? text : `http://${text}`);
    let host = parsed.hostname.replace(/\.$/g, "").toLowerCase();
    if (host.startsWith("www.")) host = host.slice(4);
    return host;
  } catch {
    return "";
  }
}

function punycodeDigitValue(ch: string): number {
  if (ch >= "a" && ch <= "z") return ch.charCodeAt(0) - 97;
  if (ch >= "0" && ch <= "9") return ch.charCodeAt(0) - 22;
  return 36;
}

function punycodeBias(delta: number, numpoints: number, first: boolean): number {
  let next = first ? Math.floor(delta / 700) : delta >> 1;
  next += Math.floor(next / numpoints);
  let k = 0;
  while (next > Math.floor((36 - 1) * 26 / 2)) {
    next = Math.floor(next / (36 - 1));
    k += 36;
  }
  return k + Math.floor(((36 - 1 + 1) * next) / (next + 38));
}

function decodePunycode(text: string): string {
  const base = 36;
  const tmin = 1;
  const tmax = 26;
  let n = 128;
  let i = 0;
  let bias = 72;
  const basic = text.lastIndexOf("-");
  const output: number[] = [];
  let rest = text;
  if (basic >= 0) {
    for (const ch of text.slice(0, basic)) output.push(ch.codePointAt(0) ?? 0);
    rest = text.slice(basic + 1);
  }
  let pos = 0;
  while (pos < rest.length) {
    const oldi = i;
    let w = 1;
    let k = base;
    while (true) {
      const d = punycodeDigitValue(rest[pos] ?? "");
      pos += 1;
      i += d * w;
      const t = k <= bias ? tmin : k >= bias + tmax ? tmax : k - bias;
      if (d < t) break;
      w *= base - t;
      k += base;
    }
    const outLen = output.length + 1;
    bias = punycodeBias(i - oldi, outLen, oldi === 0);
    n += Math.floor(i / outLen);
    i %= outLen;
    output.splice(i, 0, n);
    i += 1;
  }
  return String.fromCodePoint(...output);
}

function hostnameInUnicode(host: string): string {
  return host
    .split(".")
    .map((label) => (label.startsWith("xn--") ? decodePunycode(label.slice(4)) : label))
    .join(".");
}

function registrableDomain(host: string): string {
  const labels = host.split(".").filter(Boolean);
  if (labels.length < 2) return host;
  const tail2 = labels.slice(-2).join(".");
  const tail3 = labels.slice(-3).join(".");
  if (MULTI_PART.has(tail2) && labels.length >= 3) return labels.slice(-3).join(".");
  if (HOST_SUFFIXES.some((suffix) => tail3 === suffix || tail3.endsWith(`.${suffix}`))) {
    return labels.length >= 3 ? tail3 : tail2;
  }
  return tail2;
}

function isShortenedLink(host: string): boolean {
  return SHORTENERS.some((item) => hostEndsWithDomain(host, item));
}

function userHostedSiteSuffix(host: string): string | null {
  if (OFFICIAL_GOOGLE.has(host)) return null;
  if (HOST_EXACT.some((item) => hostEndsWithDomain(host, item))) return host;
  for (const suffix of HOST_SUFFIXES) {
    if (hostEndsWithDomain(host, suffix)) return suffix;
  }
  const parts = host.split(".");
  const tail = parts.length >= 2 ? `${parts[parts.length - 2]}.${parts[parts.length - 1]}` : "";
  if (/^byethost\d+\.com$/.test(tail)) return "byethost";
  return null;
}

function foldLookalikeCharacters(token: string): string {
  let folded = "";
  for (const char of token.normalize("NFKC").toLowerCase()) folded += CONFUSABLES[char] ?? char;
  return folded.replaceAll("rn", "m").replaceAll("vv", "w");
}

function characterEditDistance(left: string, right: string): number {
  if (Math.abs(left.length - right.length) > 2) return 3;
  let prev = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let i = 1; i <= left.length; i += 1) {
    const cur = [i];
    for (let j = 1; j <= right.length; j += 1) {
      cur.push(Math.min(cur[j - 1] + 1, prev[j] + 1, prev[j - 1] + (left[i - 1] === right[j - 1] ? 0 : 1)));
    }
    prev = cur;
  }
  return prev[right.length];
}

function isRealBrandSite(host: string): boolean {
  if (OFFICIAL_GOOGLE.has(host)) return true;
  const domain = registrableDomain(host);
  const labels = host.split(".").filter(Boolean);
  if (labels.slice(0, -2).some((label) => USER_CONTENT.has(label))) return false;
  for (const [brand, official] of BRANDS) {
    if (official.includes(host) || official.includes(domain)) return true;
    const index = labels.indexOf(brand);
    if (index < 0) continue;
    const prefix = labels.slice(0, index).join(".");
    const tail = labels.slice(index + 1).join(".");
    if (ALLOWED_PREFIX.has(prefix) && tail.length >= 1 && tail.length <= 8) return true;
  }
  return false;
}

function brandBeingImpersonated(host: string): string | null {
  if (isRealBrandSite(host)) return null;
  const shown = hostnameInUnicode(host);
  const folded = shown.split(/[.\-]/).filter(Boolean).map(foldLookalikeCharacters);
  const compact = foldLookalikeCharacters(shown.replace(/[.\-]/g, ""));
  let found: string | null = null;
  for (const [brand, official] of BRANDS) {
    for (const label of folded) {
      if (!label || BARE_WORDS.has(label)) continue;
      if (label === brand || (label.length >= 4 && characterEditDistance(label, brand) <= 1)) {
        found = brand;
        break;
      }
    }
    if (!found && brand.length >= 8 && compact.includes(brand)) found = brand;
    if (found) {
      if (official.some((item) => hostEndsWithDomain(host, item))) return null;
      return found;
    }
  }
  return null;
}

function hostnameNumberFeatures(host: string): number[] {
  const labels = host.split(".");
  let digits = 0;
  const counts = new Map<string, number>();
  for (const char of host) {
    if (char >= "0" && char <= "9") digits += 1;
    counts.set(char, (counts.get(char) ?? 0) + 1);
  }
  let entropy = 0;
  if (host.length > 0) {
    for (const n of counts.values()) {
      const p = n / host.length;
      entropy -= p * Math.log2(p);
    }
  }
  const tld = labels[labels.length - 1] ?? "";
  return [
    host.length,
    digits,
    host.split("-").length - 1,
    Math.max(0, labels.length - 2),
    entropy,
    SUSPICIOUS_TLDS.has(tld) ? 1 : 0,
    /^\d{1,3}(\.\d{1,3}){3}$/.test(host) ? 1 : 0,
    host.startsWith("xn--") ? 1 : 0,
    [...BARE_WORDS].some((word) => host.includes(word)) ? 1 : 0,
    brandBeingImpersonated(host) ? 1 : 0,
    userHostedSiteSuffix(host) ? 1 : 0,
  ];
}

function characterPieces(text: string): string[] {
  const grams: string[] = [];
  for (const word of text.split(/\s+/)) {
    if (!word) continue;
    const padded = ` ${word} `;
    for (const n of [3, 4, 5]) {
      let offset = 0;
      grams.push(padded.slice(offset, offset + n));
      while (offset + n < padded.length) {
        offset += 1;
        grams.push(padded.slice(offset, offset + n));
      }
      if (offset === 0) break;
    }
  }
  return grams;
}

function murmurhash3(bytes: Uint8Array): number {
  const c1 = 0xcc9e2d51;
  const c2 = 0x1b873593;
  let h = 0;
  const blocks = Math.floor(bytes.length / 4);
  for (let i = 0; i < blocks; i += 1) {
    let k = (bytes[i * 4] | (bytes[i * 4 + 1] << 8) | (bytes[i * 4 + 2] << 16) | (bytes[i * 4 + 3] << 24)) >>> 0;
    k = Math.imul(k, c1) >>> 0;
    k = ((k << 15) | (k >>> 17)) >>> 0;
    k = Math.imul(k, c2) >>> 0;
    h ^= k;
    h = ((h << 13) | (h >>> 19)) >>> 0;
    h = (Math.imul(h, 5) + 0xe6546b64) >>> 0;
  }
  const tail = bytes.length % 4;
  let k = 0;
  const start = blocks * 4;
  if (tail >= 3) k ^= bytes[start + 2] << 16;
  if (tail >= 2) k ^= bytes[start + 1] << 8;
  if (tail >= 1) {
    k ^= bytes[start];
    k = Math.imul(k, c1) >>> 0;
    k = ((k << 15) | (k >>> 17)) >>> 0;
    k = Math.imul(k, c2) >>> 0;
    h ^= k;
  }
  h ^= bytes.length;
  h = (h ^ (h >>> 16)) >>> 0;
  h = Math.imul(h, 0x85ebca6b) >>> 0;
  h = (h ^ (h >>> 13)) >>> 0;
  h = Math.imul(h, 0xc2b2ae35) >>> 0;
  h = (h ^ (h >>> 16)) >>> 0;
  return h | 0;
}

const encoder = new TextEncoder();

function decodeModelWeights(payload: UrlModel): Float64Array {
  const binary = atob(payload.coef_b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return new Float64Array(bytes.buffer);
}

const coefCache = new WeakMap<UrlModel, Float64Array>();

function modelWeights(model: UrlModel): Float64Array {
  let coef = coefCache.get(model);
  if (!coef) {
    coef = decodeModelWeights(model);
    coefCache.set(model, coef);
  }
  return coef;
}

function scamScoreForHostname(model: UrlModel, host: string): number {
  const counts = new Map<number, number>();
  for (const gram of characterPieces(host.toLowerCase())) {
    const hashed = murmurhash3(encoder.encode(gram));
    const index = hashed === -2147483648
      ? (2147483647 - (N_FEATURES - 1)) % N_FEATURES
      : Math.abs(hashed) % N_FEATURES;
    counts.set(index, (counts.get(index) ?? 0) + 1);
  }
  let sumSq = 0;
  for (const value of counts.values()) sumSq += value * value;
  const norm = Math.sqrt(sumSq);
  const coef = modelWeights(model);
  let total = model.intercept;
  if (norm > 0) {
    for (const [index, value] of counts) total += coef[index] * (value / norm);
  }
  const numbers = hostnameNumberFeatures(host);
  for (let i = 0; i < numbers.length; i += 1) {
    const scale = model.scale[i] || 1;
    const scaled = (numbers[i] - model.mean[i]) / scale;
    total += coef[N_FEATURES + i] * scaled;
  }
  return 1 / (1 + Math.exp(-total));
}

export function judgeUrl(input: string, model: UrlModel): UrlCall {
  const host = hostnameFromUrl(input);
  if (!host) return { url: input, host: "", label: "suspicious", brand: null, score: 1, stage: 1 };
  if (isRealBrandSite(host)) return { url: input, host, label: "normal", brand: null, score: 0, stage: 0 };
  if (isShortenedLink(host)) return { url: input, host, label: "short_link", brand: null, score: 1, stage: 0 };
  const brand = brandBeingImpersonated(host);
  const hosted = userHostedSiteSuffix(host);
  const score = scamScoreForHostname(model, host);
  if (hosted && brand) {
    return { url: input, host, label: "unofficial_link", brand, score: Math.max(score, 0.9), stage: 0 };
  }
  if (hosted) return { url: input, host, label: "unofficial_link", brand: null, score: Math.max(score, 0.7), stage: 0 };
  if (brand) return { url: input, host, label: "brand_impersonation", brand, score: Math.max(score, 0.9), stage: 1 };
  if (score >= model.threshold) return { url: input, host, label: "suspicious", brand: null, score, stage: 1 };
  return { url: input, host, label: "normal", brand: null, score, stage: 1 };
}

export const URL_LABELS: Record<UrlLabel, string> = {
  short_link: "Short link",
  unofficial_link: "Unofficial link",
  normal: "Normal",
  brand_impersonation: "Scam domain",
  suspicious: "Suspicious",
};
