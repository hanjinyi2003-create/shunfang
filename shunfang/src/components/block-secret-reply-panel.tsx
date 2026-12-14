"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { checkMessage, type MessageCheckerModel } from "@/lib/check-message";
import { sampleMessages } from "@/lib/sample-messages";
import { findSecretInReply, type SecretHit } from "@/lib/find-secret-in-reply";

type Bubble = { from: "them" | "me"; text: string };

export function BlockSecretReplyPanel({ model }: { model: MessageCheckerModel }) {
  const starter = sampleMessages.find((sample) => sample.id === "code") ?? sampleMessages[0];
  const [incoming, setIncoming] = useState(starter.text);
  const [draft, setDraft] = useState("");
  const [thread, setThread] = useState<Bubble[]>([]);
  const [hit, setHit] = useState<SecretHit | null>(null);
  const [regret, setRegret] = useState(false);
  const pending = useRef("");
  const allowExact = useRef<string | null>(null);

  const analysis = checkMessage(incoming, model);
  const otpSensitive = analysis.trap || analysis.flags.otp || analysis.finalLabel === "smishing";

  function onDraft(next: string) {
    if (allowExact.current && next === allowExact.current) {
      setDraft(next);
      return;
    }
    const found = findSecretInReply(next, otpSensitive);
    if (!found) {
      allowExact.current = null;
      setDraft(next);
      return;
    }
    pending.current = next;
    setHit(found);
    setDraft(next.slice(0, found.start) + next.slice(found.end));
  }

  function send() {
    const text = draft.trim();
    if (!text) return;
    const leaked = findSecretInReply(text, true);
    setThread((items) => [...items, { from: "me", text }]);
    setDraft("");
    allowExact.current = null;
    if (leaked) setRegret(true);
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
      <section>
        <h2 className="serif text-3xl text-[#1c1915]">A key cannot be typed into this box</h2>
        <p className="mt-2 leading-7 text-[#5c564c]">
          Someone who can chat is not the official account. A verification code, a card number, or an ID number is removed before it is sent. This blocks the text. It does not only warn you to be careful.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {sampleMessages.slice(0, 6).map((sample) => (
            <Button
              key={sample.id}
              type="button"
              variant={incoming === sample.text ? "default" : "outline"}
              className="h-10 shrink-0"
              onClick={() => {
                setIncoming(sample.text);
                setThread([]);
                setRegret(false);
                setDraft("");
              }}
            >
              {sample.title}
            </Button>
          ))}
        </div>
      </section>
      <section className="mx-auto w-full max-w-md border border-[#e4d9c8] bg-[#f7f1e6]">
        <header className="border-b border-[#e4d9c8] px-4 py-3">
          <p className="text-xs text-[#8f2d2a]">A chat name can be anything</p>
          <p className="text-lg">Claims to be WhatsApp Security</p>
        </header>
        <div className="space-y-3 px-4 py-4">
          <ChatBubble from="them" text={incoming} />
          {thread.map((bubble, index) => (
            <ChatBubble key={index} from={bubble.from} text={bubble.text} />
          ))}
          {regret && (
            <p className="bg-[#f8e8e4] px-3 py-2 text-sm leading-6 text-[#8f2d2a]">
              That number is already in the bubble. If it is a verification code, tell someone at home now and sign out in the official app. The demo stops here. Nothing was sent.
            </p>
          )}
        </div>
        <div className="border-t border-[#e4d9c8] p-3">
          {otpSensitive && (
            <p className="mb-2 text-sm leading-6 text-[#8f2d2a]">This chat is asking for a key. A code or an ID number cannot be typed.</p>
          )}
          <textarea
            value={draft}
            onChange={(event) => onDraft(event.target.value)}
            rows={3}
            placeholder="Try 123456, or a card number"
            aria-label="Reply"
            className="w-full resize-none bg-transparent text-base outline-none"
          />
          <div className="mt-2 flex justify-end">
            <Button type="button" className="h-10" onClick={send} disabled={!draft.trim()}>
              Send
            </Button>
          </div>
        </div>
      </section>
      <Dialog open={hit !== null} onOpenChange={(open) => { if (!open) setHit(null); }}>
        <DialogContent className="bg-[#fbf7f0] sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="serif text-2xl">Do not send it</DialogTitle>
            <DialogDescription className="text-base leading-7 text-[#3f382f]">
              The box contains {hit?.label ?? "a secret"}. A code, a card number, or an ID number is a key. An official account does not ask you to send a verification code in WhatsApp.
            </DialogDescription>
          </DialogHeader>
          <div className="grid gap-2">
            <Button type="button" className="h-11" onClick={() => setHit(null)}>
              Delete it and leave it out
            </Button>
            <Button
              type="button"
              variant="outline"
              className="h-11"
              onClick={() => {
                setDraft(pending.current);
                allowExact.current = pending.current;
                setHit(null);
              }}
            >
              This is not a key. Put it back
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ChatBubble({ from, text }: Bubble) {
  const mine = from === "me";
  return (
    <p className={`max-w-[85%] px-3 py-2 leading-7 ${mine ? "ml-auto bg-[#e5efe8]" : "bg-white"}`}>
      {text}
    </p>
  );
}
