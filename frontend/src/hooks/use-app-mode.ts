import { useEffect, useState } from "react";
import { getAppMode, type AppMode } from "@/lib/api";

/** Which APP_MODE the backend runs in; undefined until it has answered. */
export function useAppMode(): AppMode | undefined {
  const [mode, setMode] = useState<AppMode>();
  useEffect(() => {
    getAppMode().then(setMode).catch(() => setMode(undefined));
  }, []);
  return mode;
}
