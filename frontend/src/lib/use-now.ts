import { useSyncExternalStore } from "react";

// Current time to the minute, read outside render purity rules; 0 on the server.
const MINUTE = 60_000;
const subscribe = (onChange: () => void) => {
  const timer = window.setInterval(onChange, MINUTE);
  return () => window.clearInterval(timer);
};
const snapshot = () => Math.floor(Date.now() / MINUTE) * MINUTE;

export function useNow(): number {
  return useSyncExternalStore(subscribe, snapshot, () => 0);
}
