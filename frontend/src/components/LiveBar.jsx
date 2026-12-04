import { useLive } from "../context/LiveContext.jsx";
import { btnSecondary } from "./ui.js";

export default function LiveBar({ updatedAt, onRefresh }) {
  const { connected } = useLive();

  return (
    <div className="flex items-center justify-between gap-3 text-xs text-slate-500">
      <div className="flex items-center gap-2" data-testid="live-status" data-connected={connected}>
        <span className="relative flex h-2.5 w-2.5">
          {connected && (
            <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-green-400 opacity-75" />
          )}
          <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${connected ? "bg-green-500" : "bg-amber-500"}`} />
        </span>
        <span>
          {connected
            ? "Live: badlav turant nazar aayega"
            : "Live connection toot gaya, dobara jur rahe hain (tab tak har 5 second me check)"}
          {updatedAt && ` · aakhri update ${updatedAt.toLocaleTimeString()}`}
        </span>
      </div>
      <button type="button" onClick={onRefresh} className={`${btnSecondary} !px-3 !py-1 !text-xs`}>
        Refresh
      </button>
    </div>
  );
}
