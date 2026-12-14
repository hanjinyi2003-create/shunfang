"use client";

import { useMemo, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { HighlightMatchedWords } from "@/components/highlight-matched-words";
import { checkMessage, type Analysis, type MessageCheckerModel, type Label } from "@/lib/check-message";
import { sampleMessages } from "@/lib/sample-messages";

const LABEL_COPY: Record<Label, { title: string; tone: string }> = {
  ham: { title: "Looks ordinary", tone: "border-[#1f4d40] bg-[#e7f0ea] text-[#1f4d40]" },
  spam: { title: "Looks like a promotion", tone: "border-[#8a5a12] bg-[#f8efd8] text-[#6d4710]" },
  smishing: { title: "Do not follow it", tone: "border-[#8f2d2a] bg-[#f8e8e4] text-[#8f2d2a]" },
};

export function ReadMessagePanel({
  model,
  onGuard,
}: {
  model: MessageCheckerModel;
  onGuard: (text: string) => void;
}) {
  const [text, setText] = useState(sampleMessages[0].text);
  const analysis = useMemo<Analysis | null>(() => {
    if (!text.trim()) return null;
    return checkMessage(text, model);
  }, [text, model]);

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,0.95fr)]">
      <section className="space-y-4">
        <div>
          <h2 className="serif text-3xl text-[#1c1915]">Paste the message you just got</h2>
          <p className="mt-2 max-w-xl text-[#5c564c]">
            The check stays on this device. The text is not sent out. An official notice often arrives after the chat message, so read what this one is asking first.
          </p>
        </div>
        <Textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={8}
          className="min-h-48 bg-[#fbf7f0] text-base leading-7"
          placeholder="SMS or WhatsApp text"
          aria-label="Message to check"
        />
        <div className="flex flex-wrap gap-2">
          {sampleMessages.map((sample) => (
            <Button
              key={sample.id}
              type="button"
              variant={text === sample.text ? "default" : "outline"}
              className="h-10 shrink-0"
              onClick={() => setText(sample.text)}
            >
              {sample.title}
            </Button>
          ))}
        </div>
      </section>
      <MessageResultCard analysis={analysis} text={text} threshold={model.threshold.smishing} onGuard={() => onGuard(text)} />
    </div>
  );
}

function MessageResultCard({
  analysis,
  text,
  threshold,
  onGuard,
}: {
  analysis: Analysis | null;
  text: string;
  threshold: number;
  onGuard: () => void;
}) {
  if (!text.trim()) {
    return (
      <aside className="border border-dashed border-[#d9d0c2] bg-[#fbf7f0]/70 p-6 text-[#5c564c]">
        No text yet. Paste a message, or pick a sample.
      </aside>
    );
  }
  if (!analysis) return null;
  const copy = LABEL_COPY[analysis.finalLabel];
  const induced = analysis.emotions.filter((item) => item.family === "induced").slice(0, 4);
  const expressed = analysis.emotions.filter((item) => item.family === "strict").slice(0, 4);
  return (
    <aside className={`border p-5 ${copy.tone}`}>
      <div className="flex flex-wrap items-center gap-2">
        <p className="serif text-3xl">{copy.title}</p>
        <Badge variant="outline" className="border-current/30 bg-white/50 text-current">
          {analysis.ms.toFixed(1)} ms · not uploaded
        </Badge>
      </div>
      <p className="mt-3 text-lg leading-7">{analysis.ask}</p>
      <p className="mt-3 leading-7">{analysis.explanation}</p>
      {analysis.trap && analysis.modelLabel !== "smishing" && (
        <p className="mt-3 leading-7">
          The word-count model says “{LABEL_COPY[analysis.modelLabel].title}”. Guard still stops, because they are asking for an action, not because of an emotion word.
        </p>
      )}
      <div className="mt-4 border border-current/15 bg-white/55 p-3 text-[15px] leading-7 text-[#1c1915]">
        <HighlightMatchedWords text={text} spans={analysis.spans} />
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <EmotionHitList title="Emotion it is pushing" items={induced} empty="No urgency, threat, reward, or official tone." />
        <EmotionHitList title="Emotion it states" items={expressed} empty="No direct emotion words of the GoEmotions kind." />
      </div>
      {analysis.coveredTokens < 2 ? (
        <p className="mt-4 text-sm leading-6 text-[#1c1915]">
          The three percentages are hidden. This text barely hits the English word list, so the result comes from rules for a scan, a code, a payment, or a promotion.
        </p>
      ) : (
        <p className="mt-4 text-sm leading-6 text-[#1c1915]">
          The word-count scam score is {Math.round(analysis.proba.smishing * 100)}%. The line is {Math.round(threshold * 100)}%. At or above the line it is a scam, even if the ordinary score is higher. Ordinary {Math.round(analysis.proba.ham * 100)}%, promo {Math.round(analysis.proba.spam * 100)}%.
        </p>
      )}
      {analysis.finalLabel === "smishing" && (
        <Button type="button" className="mt-4 h-11 w-full bg-[#8f2d2a] text-[#f8efe8] hover:bg-[#7a2422]" onClick={onGuard}>
          Show this in large type for someone at home
        </Button>
      )}
    </aside>
  );
}

function EmotionHitList({
  title,
  items,
  empty,
}: {
  title: string;
  items: Analysis["emotions"];
  empty: string;
}) {
  return (
    <div>
      <p className="text-xs tracking-wide text-[#5c564c]">{title}</p>
      {items.length === 0 ? (
        <p className="mt-1 text-sm leading-6">{empty}</p>
      ) : (
        <ul className="mt-1 space-y-1">
          {items.map((item) => (
            <li key={item.name} className="text-sm">
              <span className="font-medium">{item.zh}</span>
              <span className="text-[#5c564c]"> · {item.terms.slice(0, 3).join(", ")}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

