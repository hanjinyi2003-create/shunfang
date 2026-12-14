import type { ReactNode } from "react";
import type { Span } from "@/lib/check-message";

export function HighlightMatchedWords({ text, spans }: { text: string; spans: Span[] }) {
  if (!spans.length) return <>{text}</>;
  const nodes: ReactNode[] = [];
  let cursor = 0;
  spans.forEach((span, index) => {
    const start = Math.max(0, Math.min(text.length, span.start));
    const end = Math.max(start, Math.min(text.length, span.end));
    if (start > cursor) nodes.push(text.slice(cursor, start));
    nodes.push(
      <mark key={index} className="rounded bg-[#efd3b4] px-0.5 text-inherit">
        {text.slice(start, end)}
      </mark>,
    );
    cursor = end;
  });
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return <>{nodes}</>;
}
