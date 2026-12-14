import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Shunfang",
  description: "Check an SMS or WhatsApp message on this device before a scan, a code, or a payment.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
