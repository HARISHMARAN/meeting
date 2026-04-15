import type { ReactNode } from "react";
import "./globals.css";

export const metadata = {
  title: "Live Meeting Copilot",
  description: "Real-time meeting copilot with live transcript and assistant suggestions.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
