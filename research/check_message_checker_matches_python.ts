import { readFileSync } from "node:fs";
import { checkMessage, type MessageCheckerModel } from "../shunfang/src/lib/check-message.ts";
import { sampleMessages } from "../shunfang/src/lib/sample-messages.ts";

const model = JSON.parse(
  readFileSync(new URL("../shunfang/public/model/detector.json", import.meta.url), "utf8"),
) as MessageCheckerModel;
const fixtures = JSON.parse(
  readFileSync(new URL("../shunfang/public/model/fixtures.json", import.meta.url), "utf8"),
) as { text: string; tokens: string[]; proba: number[]; trap: boolean }[];

let failed = 0;
for (const fixture of fixtures) {
  const result = checkMessage(fixture.text, model);
  const proba = [result.proba.ham, result.proba.spam, result.proba.smishing];
  const tokenOk = JSON.stringify(result.tokens) === JSON.stringify(fixture.tokens);
  const probaOk = proba.every((value, index) => Math.abs(value - fixture.proba[index]) < 2e-4);
  const trapOk = result.trap === fixture.trap;
  if (!tokenOk || !probaOk || !trapOk) {
    failed += 1;
    console.log("FAIL", fixture.text);
    console.log({ tokenOk, probaOk, trapOk, proba, expected: fixture.proba, trap: result.trap });
    if (!tokenOk) {
      console.log("got", result.tokens);
      console.log("exp", fixture.tokens);
    }
  } else {
    console.log("ok", result.finalLabel, fixture.text.slice(0, 28));
  }
}

console.log("--- samples ---");
for (const sample of sampleMessages) {
  const result = checkMessage(sample.text, model);
  console.log(sample.id, result.finalLabel, "model", result.modelLabel, "trap", result.trap, result.ask);
}

if (failed) process.exit(1);
