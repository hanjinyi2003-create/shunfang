export type SecretKind = "otp" | "card" | "id" | "hkid";

export type SecretHit = {
  start: number;
  end: number;
  kind: SecretKind;
  label: string;
};

const PATTERNS: { re: RegExp; kind: SecretKind; label: string; always: boolean }[] = [
  { re: /[A-Za-z]{1,2}\d{6}\([0-9A-Za-z]\)/, kind: "hkid", label: "an ID number", always: true },
  { re: /\d{17}[\dXx]/, kind: "id", label: "a national ID number", always: true },
  { re: /\d(?:[ -]?\d){12,18}/, kind: "card", label: "a card number", always: true },
  { re: /(?<!\d)\d{6}(?!\d)/, kind: "otp", label: "a 6-digit number", always: true },
  { re: /(?<!\d)\d{4,8}(?!\d)/, kind: "otp", label: "a number that looks like a code", always: false },
];

export function findSecretInReply(value: string, otpSensitive: boolean): SecretHit | null {
  let best: SecretHit | null = null;
  for (const pattern of PATTERNS) {
    if (!pattern.always && !otpSensitive) continue;
    const match = pattern.re.exec(value);
    if (!match || match.index === undefined) continue;
    const hit = {
      start: match.index,
      end: match.index + match[0].length,
      kind: pattern.kind,
      label: pattern.label,
    };
    if (!best || hit.start < best.start) best = hit;
  }
  return best;
}
