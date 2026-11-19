import type { Metadata } from "next";
import "./globals.css";
import { UIProvider } from "../context/UIContext";
import { NavigationProvider } from "../context/NavigationContext";
import Header from "../components/layout/Header";

export const metadata: Metadata = {
  title: "VelarBot Terminal",
  description: "VelarBot - Algorithmic Trading & Execution Engine",
  manifest: "/manifest.json",
  icons: {
    icon: "/icons/icon-192.png",
    apple: "/icons/icon-192.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <head>
        <link
          rel="stylesheet"
          href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css"
        />
        <meta name="theme-color" content="#3b82f6" />
      </head>
      <body className="bg-darkbg text-slate-100 min-h-screen antialiased flex flex-col selection:bg-blue-600 selection:text-white">
        <UIProvider>
          <NavigationProvider>
            <Header />
            <main className="flex-1 max-w-[1400px] w-full mx-auto p-4 lg:p-6 space-y-6">
              {children}
            </main>
          </NavigationProvider>
        </UIProvider>
      </body>
    </html>
  );
}
