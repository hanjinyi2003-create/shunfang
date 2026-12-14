"use client";

import { useEffect, useState } from "react";
import { StopBeforeScanPanel } from "@/components/stop-before-scan-panel";
import { ReadMessagePanel } from "@/components/read-message-panel";
import { BlockSecretReplyPanel } from "@/components/block-secret-reply-panel";
import { ExperimentNotesPanel } from "@/components/experiment-notes-panel";
import { UrlCheckerPanel } from "@/components/url-checker-panel";
import type { MessageCheckerModel } from "@/lib/check-message";

const MODES = [
  { id: "read", label: "Read" },
  { id: "guard", label: "Guard" },
  { id: "shield", label: "Shield" },
  { id: "url", label: "Link" },
  { id: "study", label: "Notes" },
] as const;

type Mode = (typeof MODES)[number]["id"];

export function ShunfangApp() {
  const [mode, setMode] = useState<Mode>("read");
  const [model, setModel] = useState<MessageCheckerModel | null>(null);
  const [failed, setFailed] = useState(false);
  const [guardPreset, setGuardPreset] = useState<string | undefined>(undefined);

  useEffect(() => {
    let cancelled = false;
    fetch("/model/detector.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: MessageCheckerModel) => {
        if (!cancelled) setModel(payload);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-4 py-6 sm:px-6 sm:py-10">
      <header className="flex flex-col gap-5 border-b border-[#e4d9c8] pb-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-sm tracking-[0.22em] text-[#8f2d2a]">On this device · nothing is uploaded</p>
          <h1 className="serif mt-1 text-5xl text-[#1c1915]">Shunfang</h1>
          <p className="mt-2 max-w-xl text-[#5c564c]">See what the message is asking you to do. A scan, a code, or a payment stops before you act.</p>
        </div>
        <nav className="flex flex-wrap gap-2" aria-label="Sections">
          {MODES.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setMode(item.id)}
              className={`h-11 px-4 text-base ${mode === item.id ? "bg-[#1c1915] text-[#f6f1e8]" : "bg-[#efe6d4] text-[#1c1915]"}`}
              aria-current={mode === item.id ? "page" : undefined}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>
      <div className="pt-6">
        {failed && <p className="text-[#8f2d2a]">The model on this device did not load. Refresh the page.</p>}
        {!failed && !model && mode !== "study" && mode !== "url" && <p className="text-[#5c564c]">Reading the model onto this device.</p>}
        {model && mode === "read" && (
          <ReadMessagePanel
            model={model}
            onGuard={(text) => {
              setGuardPreset(text);
              setMode("guard");
            }}
          />
        )}
        {model && mode === "guard" && <StopBeforeScanPanel model={model} preset={guardPreset} />}
        {model && mode === "shield" && <BlockSecretReplyPanel model={model} />}
        {mode === "url" && <UrlCheckerPanel />}
        {mode === "study" && <ExperimentNotesPanel />}
      </div>
    </main>
  );
}
