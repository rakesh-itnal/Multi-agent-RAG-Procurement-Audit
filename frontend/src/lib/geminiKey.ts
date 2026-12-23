/**
 * geminiKey.ts — the visitor's own Gemini API key (public mode).
 *
 * Kept in this browser only: until the tab closes, or on this device if the visitor asks for that.
 * It leaves the browser only as a request header to our own backend (see api.ts), never in a URL.
 */
import { useSyncExternalStore } from "react";

const STORAGE_KEY = "marpa.geminiApiKey";
const listeners = new Set<() => void>();

/** The app has been renamed: move a key saved under its earlier name, so no copy is left behind. */
export function adoptEarlierKey() {
  try {
    for (const storage of [sessionStorage, localStorage]) {
      for (const name of Object.keys(storage)) {
        if (name === STORAGE_KEY || !name.endsWith(".geminiApiKey")) continue;
        if (!storage.getItem(STORAGE_KEY)) storage.setItem(STORAGE_KEY, storage.getItem(name) ?? "");
        storage.removeItem(name);
      }
    }
  } catch {
    // Storage is blocked in this browser, so there is nothing to move
  }
}
adoptEarlierKey();

export function getGeminiKey(): string {
  return sessionStorage.getItem(STORAGE_KEY) ?? localStorage.getItem(STORAGE_KEY) ?? "";
}

export function isKeyRemembered(): boolean {
  return localStorage.getItem(STORAGE_KEY) !== null;
}

export function saveGeminiKey(key: string, remember: boolean) {
  sessionStorage.removeItem(STORAGE_KEY);
  localStorage.removeItem(STORAGE_KEY);
  if (key) (remember ? localStorage : sessionStorage).setItem(STORAGE_KEY, key);
  listeners.forEach((notify) => notify());
}

export function useGeminiKey(): string {
  return useSyncExternalStore((notify) => {
    listeners.add(notify);
    return () => listeners.delete(notify);
  }, getGeminiKey);
}
