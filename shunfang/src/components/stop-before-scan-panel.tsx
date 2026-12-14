"use client";

import { useEffect, useMemo, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Textarea } from "@/components/ui/textarea";
import { checkMessage, type MessageCheckerModel } from "@/lib/check-message";
import { sampleMessages } from "@/lib/sample-messages";

const FAMILY_KEY = "shunfang-family-tel";

const QUESTIONS = [
  "Are they asking you to scan a QR code, or to open a link?",
  "Are they asking for a verification code, a bank card, or an ID?",
  "Are they saying it is urgent, and that waiting will cause trouble?",
];

export function StopBeforeScanPanel({ model, preset }: { model: MessageCheckerModel; preset?: string }) {
  const [text, setText] = useState(preset ?? "");
  const [step, setStep] = useState(0);
  const [stopped, setStopped] = useState(false);
  const [cleared, setCleared] = useState(false);
  const [phone, setPhone] = useState("");

  useEffect(() => {
    const saved = window.localStorage.getItem(FAMILY_KEY);
    if (saved) setPhone(saved);
  }, []);

  useEffect(() => {
    if (preset) {
      setText(preset);
      setStopped(false);
      setCleared(false);
      setStep(0);
    }
  }, [preset]);

  const analysis = useMemo(() => (text.trim() ? checkMessage(text, model) : null), [text, model]);
  const showStop = stopped || Boolean(analysis?.trap);

  function rememberPhone(value: string) {
    setPhone(value);
    window.localStorage.setItem(FAMILY_KEY, value);
  }

  function speak(message: string) {
    if (!window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(message);
    utterance.lang = "en-US";
    utterance.rate = 0.92;
    window.speechSynthesis.speak(utterance);
  }

  if (showStop) {
    const line = analysis?.ask ?? "They want you to do something now, before you can tell if it is real.";
    const spoken = `Do not scan. ${line} Put the phone down and call someone at home. To check an account, open the official app yourself.`;
    return (
      <section className="bg-[#3f1614] px-5 py-10 text-[#f6efe6] sm:px-10">
        <p className="text-sm tracking-[0.2em] text-[#f0c7b6]">Guard</p>
        <h2 className="serif mt-3 text-6xl leading-none sm:text-7xl">Do not scan</h2>
        <p className="mt-6 max-w-xl text-2xl leading-10">{line}</p>
        <p className="mt-4 max-w-xl text-lg leading-8 text-[#f3d2c8]">
          A QR code does not show who made it. A link can look exactly like a bank. A verification code lets them sign in as you.
        </p>
        <div className="mt-8 grid gap-3 sm:grid-cols-3">
          <Button type="button" className="h-16 bg-[#f6efe6] text-lg text-[#3f1614] hover:bg-white" onClick={() => setText("")}>
            I will put the phone down
          </Button>
          {phone.trim() ? (
            <a
              href={`tel:${phone.trim()}`}
              className={cn(buttonVariants({ variant: "default" }), "h-16 bg-[#f6efe6] text-lg text-[#3f1614] hover:bg-white")}
            >
              Call someone at home
            </a>
          ) : (
            <button type="button" className="h-16 border border-[#f0c7b6] bg-transparent text-lg text-[#f6efe6]" onClick={() => speak("No family number has been saved yet.")}>
              Save a family number first
            </button>
          )}
          <button type="button" className="h-16 border border-[#f0c7b6] bg-transparent text-lg text-[#f6efe6]" onClick={() => speak(spoken)}>
            Read it aloud
          </button>
        </div>
        <p className="mt-8 max-w-xl leading-8 text-[#f3d2c8]">
          To check an account, open the bank or official app yourself. Do not enter from this message. Hong Kong anti-scam hotline 18222. Mainland anti-fraud hotline 96110. Those are public numbers, not support for this tool.
        </p>
        <button
          type="button"
          className="mt-6 text-sm text-[#f0c7b6] underline-offset-4 hover:underline"
          onClick={() => {
            setStopped(false);
            setText("");
            setStep(0);
            setCleared(false);
          }}
        >
          Look at another message
        </button>
      </section>
    );
  }

  if (cleared) {
    return (
      <section className="bg-[#e7f0ea] px-5 py-12 text-[#1f4d40] sm:px-10">
        <h2 className="serif text-5xl">None of the three</h2>
        <p className="mt-4 max-w-xl text-xl leading-9">
          Nobody asked you to scan, open a link, or hand over a code, and nobody said “now, or something bad happens.” If they keep pushing in different words, paste those words in the box.
        </p>
        <Button type="button" className="mt-8 h-14 bg-[#1f4d40] px-6 text-lg text-white hover:bg-[#173e34]" onClick={() => { setCleared(false); setStep(0); }}>
          Ask again
        </Button>
      </section>
    );
  }

  return (
    <div className="space-y-8">
      <section className="px-1">
        <p className="text-sm tracking-[0.18em] text-[#8f2d2a]">For children and older people</p>
        <h2 className="serif mt-2 text-4xl text-[#1c1915] sm:text-5xl">Answer first, then decide whether to scan</h2>
        <p className="mt-3 max-w-2xl text-lg leading-8 text-[#5c564c]">
          Small print gets scrolled past. These three questions are the moves that pull someone into a scam. Any “Yes” stops.
        </p>
      </section>
      <section className="border border-[#e4d9c8] bg-[#fbf7f0] p-5 sm:p-8">
        <p className="text-sm text-[#8a5a12]">Question {step + 1} of {QUESTIONS.length}</p>
        <h3 className="serif mt-2 text-3xl leading-snug text-[#1c1915] sm:text-4xl">{QUESTIONS[step]}</h3>
        <div className="mt-6 grid gap-3 sm:grid-cols-2">
          <Button
            type="button"
            className="h-16 bg-[#8f2d2a] text-xl text-[#f8efe8] hover:bg-[#7a2422]"
            onClick={() => setStopped(true)}
          >
            Yes
          </Button>
          <Button
            type="button"
            variant="outline"
            className="h-16 text-xl"
            onClick={() => {
              if (step === QUESTIONS.length - 1) setCleared(true);
              else setStep(step + 1);
            }}
          >
            No
          </Button>
        </div>
      </section>
      <section className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <div>
          <label htmlFor="guard-text" className="text-sm text-[#5c564c]">
            Or paste what they wrote. A scan, a code, or a payment stops immediately.
          </label>
          <Textarea
            id="guard-text"
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={5}
            className="mt-2 min-h-32 bg-[#fbf7f0] text-lg leading-8"
          />
          {analysis && !analysis.trap && (
            <p className="mt-3 text-[#1f4d40]">{analysis.ask}</p>
          )}
        </div>
        <div className="space-y-3">
          <label htmlFor="family-tel" className="text-sm text-[#5c564c]">
            A family number, stored only on this device
          </label>
          <input
            id="family-tel"
            inputMode="tel"
            value={phone}
            onChange={(event) => rememberPhone(event.target.value)}
            placeholder="For example 13800000000"
            className="h-12 w-full border border-[#ddd4c4] bg-[#fbf7f0] px-3 text-lg"
          />
          <div className="flex flex-col gap-2">
            {sampleMessages.slice(0, 4).map((sample) => (
              <button
                key={sample.id}
                type="button"
                className="text-left text-sm text-[#5c564c] underline-offset-4 hover:underline"
                onClick={() => setText(sample.text)}
              >
                Try one: {sample.title}
              </button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
