import { useState } from "react";
import { ExternalLink, Eye, EyeOff, KeyRound, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { checkGeminiKey } from "@/lib/api";
import { getGeminiKey, isKeyRemembered, saveGeminiKey, useGeminiKey } from "@/lib/geminiKey";

function KeyForm({ onDone }: { onDone: () => void }) {
  const saved = useGeminiKey();
  const [key, setKey] = useState(getGeminiKey);
  const [remember, setRemember] = useState(isKeyRemembered);
  const [visible, setVisible] = useState(false);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setChecking(true);
    setError(null);
    try {
      await checkGeminiKey(key.trim());
      saveGeminiKey(key.trim(), remember);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The key could not be checked.");
    } finally {
      setChecking(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="space-y-4">
      <div className="space-y-2">
        <Label htmlFor="gemini-key">Gemini API key</Label>
        <div className="flex gap-2">
          <Input
            id="gemini-key"
            type={visible ? "text" : "password"}
            value={key}
            onChange={(e) => setKey(e.target.value)}
            autoComplete="off"
            spellCheck={false}
            className="font-mono"
            aria-describedby={error ? "gemini-key-error" : undefined}
          />
          <Button
            type="button"
            variant="outline"
            size="icon"
            onClick={() => setVisible(!visible)}
            aria-label={visible ? "Hide key" : "Show key"}
          >
            {visible ? <EyeOff /> : <Eye />}
          </Button>
        </div>
        {error && <p id="gemini-key-error" role="alert" className="text-sm text-danger">{error}</p>}
        <a
          href="https://aistudio.google.com/apikey"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
        >
          Get a free key from Google AI Studio <ExternalLink className="h-3.5 w-3.5" />
        </a>
      </div>

      <div className="flex items-center gap-2">
        <Checkbox id="remember-key" checked={remember} onCheckedChange={(v) => setRemember(v === true)} />
        <Label htmlFor="remember-key" className="font-normal">
          Remember on this device (not on a shared computer)
        </Label>
      </div>

      <div className="rounded-lg border border-border bg-muted/40 p-4 text-sm text-muted-foreground">
        <p className="mb-2 font-semibold text-card-foreground">How your data is handled</p>
        <ul className="list-disc space-y-1.5 pl-4">
          <li>Your key stays in this browser. It is sent with each request, used once, and not saved or logged.</li>
          <li>Your indexed documents are saved only in this browser. You can delete them under Index Documents.</li>
          <li>Text from your PDFs, questions and purchase requests goes through this site to Google Gemini.</li>
          <li>
            With a free key, Google may use that text to improve its products, and people may review it.
            Use a key with billing enabled for confidential documents, or if you are in the EEA, UK or Switzerland.
          </li>
          <li>Usage counts against your own Google quota. You must be 18 or older to use the Gemini API.</li>
        </ul>
      </div>

      <DialogFooter className="gap-2">
        {saved && (
          <Button type="button" variant="outline" onClick={() => { saveGeminiKey("", false); onDone(); }}>
            Remove key
          </Button>
        )}
        <Button type="submit" disabled={!key.trim() || checking}>
          {checking && <Loader2 className="animate-spin" />}
          {checking ? "Checking…" : "Check and save"}
        </Button>
      </DialogFooter>
    </form>
  );
}

export default function ApiKeyDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <KeyRound className="h-5 w-5 text-primary" /> Use your own Gemini key
          </DialogTitle>
          <DialogDescription>This site has no key of its own, so it needs yours to run.</DialogDescription>
        </DialogHeader>
        <KeyForm onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
