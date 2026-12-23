/**
 * geminiKey.ts — the visitor's own Gemini API key (public mode).
 *
 * Kept in this browser only: until the tab closes, or on this device if the visitor asks for that.
 * It leaves the browser only as a request header to our own backend (see api.ts), never in a URL.
 */
import { useSyncExternalStore } from "react";

// The app's old name, on purpose: a new one would leave remembered keys behind in the browser
const STORAGE_KEY = "meridian.geminiApiKey";
const listeners = new Set<() => void>();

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
