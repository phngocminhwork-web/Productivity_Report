"use client";

import { createContext, useContext, useSyncExternalStore, type ReactNode } from "react";

export type Lang = "vi" | "en";

const LANG_STORAGE_KEY = "em-productivity-lang";
const listeners = new Set<() => void>();

function subscribe(callback: () => void) {
  listeners.add(callback);
  window.addEventListener("storage", callback);
  return () => {
    listeners.delete(callback);
    window.removeEventListener("storage", callback);
  };
}

function getSnapshot(): Lang {
  try {
    return localStorage.getItem(LANG_STORAGE_KEY) === "en" ? "en" : "vi";
  } catch {
    return "vi";
  }
}

function getServerSnapshot(): Lang {
  return "vi";
}

interface LangContextValue {
  lang: Lang;
  toggleLang: () => void;
  t: (vi: string, en: string) => string;
}

const LangContext = createContext<LangContextValue>({
  lang: "vi",
  toggleLang: () => {},
  t: (vi) => vi,
});

export function LangProvider({ children }: { children: ReactNode }) {
  const lang = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);

  const toggleLang = () => {
    const next: Lang = lang === "vi" ? "en" : "vi";
    try {
      localStorage.setItem(LANG_STORAGE_KEY, next);
    } catch {
      // ignore storage errors
    }
    listeners.forEach((l) => l());
  };

  const t = (vi: string, en: string) => (lang === "en" ? en : vi);

  return (
    <LangContext.Provider value={{ lang, toggleLang, t }}>
      {children}
    </LangContext.Provider>
  );
}

export function useLang() {
  return useContext(LangContext);
}
