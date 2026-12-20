import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FOG MODE | Smart Train Connection Monitoring",
  description:
    "FOG MODE is a smart train connection monitoring and passenger alert system that analyzes journey risks and generates simulated passenger notifications.",
  applicationName: "FOG MODE",
  keywords: [
    "FOG MODE",
    "Smart Transit",
    "Train Connection Monitoring",
    "Journey Intelligence",
    "Passenger Alerts",
    "Risk Analysis",
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}