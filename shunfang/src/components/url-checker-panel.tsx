"use client";

import { useEffect, useState } from "react";
import { judgeUrl, URL_LABELS, type UrlCall, type UrlModel } from "@/lib/check-url";

const SAMPLES = [
  "https://bit.ly/3xYz",
  "https://docs.google.com/document/d/abc",
  "https://metamask-wallet.vercel.app/login",
  "https://share.google/abc",
  "http://g00gle.com/verify",
  "http://paypa1-login.xyz",
  "https://www.wikipedia.org",
  "www.whatsapp.com",
  "www.whats-app.com",
];

function hostnameOnSampleButton(url: string): string {
  return url.replace(/^https?:\/\//, "").split("/")[0];
}

export function UrlCheckerPanel() {
  const [model, setModel] = useState<UrlModel | null>(null);
  const [failed, setFailed] = useState(false);
  const [text, setText] = useState("");
  const [call, setCall] = useState<UrlCall | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/model/url_model.json")
      .then((response) => {
        if (!response.ok) throw new Error("missing");
        return response.json();
      })
      .then((payload: UrlModel) => {
        if (!cancelled) setModel(payload);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  function run(url: string) {
    if (!model || !url.trim()) return;
    setText(url);
    setCall(judgeUrl(url.trim(), model));
  }

  return (
    <section className="mx-auto max-w-3xl">
      <h2 className="serif text-3xl text-[#1c1915]">URL checker</h2>
      <form
        className="mt-5 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          run(text);
        }}
      >
        <input
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder="Paste a URL"
          aria-label="URL"
          autoComplete="off"
          className="h-12 min-w-0 flex-1 border border-[#d9d0c2] bg-[#fbf7f0] px-3 text-base"
        />
        <button type="submit" className="h-12 bg-[#1c1915] px-4 text-[#f6f1e8]" disabled={!model}>
          Check
        </button>
      </form>
      <div className="mt-4 flex flex-wrap gap-2">
        {SAMPLES.map((url) => (
          <button
            key={url}
            type="button"
            onClick={() => run(url)}
            disabled={!model}
            className="h-10 bg-[#efe6d4] px-3 text-[#1c1915]"
          >
            {hostnameOnSampleButton(url)}
          </button>
        ))}
      </div>
      {failed && <p className="mt-4 text-[#8f2d2a]">URL model did not load.</p>}
      {!failed && !model && <p className="mt-4 text-[#5c564c]">Loading the URL model on this device.</p>}
      {call && (
        <div className="mt-5 border border-[#e4d9c8] bg-[#fbf7f0] p-4">
          <p className={`inline-block px-3 py-1 font-semibold ${call.label === "normal" ? "bg-[#e7f0ea] text-[#1f4d40]" : "bg-[#f8e8e4] text-[#8f2d2a]"}`}>
            {URL_LABELS[call.label]}
          </p>
          <p className="mt-3 text-[#3c3832]">
            {(call.host || "unparsed host")}
            {call.brand ? ` · impersonates ${call.brand}` : ""}
            {` · score ${call.score.toFixed(2)}`}
          </p>
        </div>
      )}
    </section>
  );
}
