import { beforeEach, describe, expect, it } from "vitest";
import { findPassages, normalise, type StoredDocument } from "@/lib/documentStore";
import { adoptEarlierKey, getGeminiKey, isKeyRemembered, saveGeminiKey } from "@/lib/geminiKey";

const doc = (name: string, chunks: Array<[string, number[]]>): StoredDocument => ({
  name,
  pages: 1,
  addedAt: 0,
  chunks: chunks.map(([text]) => ({ text, page: 1 })),
  vectors: chunks.map(([, vector]) => normalise(vector)),
});

describe("findPassages", () => {
  const docs = [doc("a.pdf", [["revenue", [9, 1]], ["tariff", [0, 5]]]), doc("b.pdf", [["profit", [1, 0.5]]])];

  it("ranks by direction, not length, across all documents", () => {
    expect(findPassages(docs, [[1, 0]], 2).map((p) => p.text)).toEqual(["revenue", "profit"]);
  });

  it("merges several searches without duplicates and names the source", () => {
    const found = findPassages(docs, [[1, 0], [1, 0.1], [0, 1]], 1);
    expect(found).toEqual([
      { text: "revenue", source: "a.pdf, page 1" },
      { text: "tariff", source: "a.pdf, page 1" },
    ]);
  });
});

describe("Gemini key", () => {
  beforeEach(() => saveGeminiKey("", false));

  it("is forgotten with the tab unless the visitor asks to remember it", () => {
    saveGeminiKey("abc", false);
    expect(getGeminiKey()).toBe("abc");
    expect(localStorage.length).toBe(0);
    saveGeminiKey("abc", true);
    expect(isKeyRemembered()).toBe(true);
    saveGeminiKey("", false);
    expect(getGeminiKey()).toBe("");
    expect(localStorage.length + sessionStorage.length).toBe(0);
  });
});

describe("adoptEarlierKey", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  it("moves a remembered key and leaves no copy or other setting behind", () => {
    localStorage.setItem("earlier.geminiApiKey", "test-key");
    localStorage.setItem("theme", "dark");
    adoptEarlierKey();
    expect(getGeminiKey()).toBe("test-key");
    expect(isKeyRemembered()).toBe(true);
    expect(localStorage.getItem("earlier.geminiApiKey")).toBeNull();
    expect(localStorage.getItem("theme")).toBe("dark");
  });

  it("keeps the current key if there is one", () => {
    saveGeminiKey("current", true);
    localStorage.setItem("earlier.geminiApiKey", "old");
    adoptEarlierKey();
    expect(getGeminiKey()).toBe("current");
    expect(localStorage.length).toBe(1);
  });
});
