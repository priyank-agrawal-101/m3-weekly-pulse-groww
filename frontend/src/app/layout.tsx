import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = {
  title: "M3 · Groww Review Pulse",
  description: "Evidence-backed weekly Groww review insights",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
