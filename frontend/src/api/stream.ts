import type { ExperimentRequest, ExperimentResult } from "./types";

export type StreamEvent =
  | { type: "start"; total: number; filter_type: string }
  | {
      type: "step";
      step: number;
      total: number;
      rul: number;
      std: number;
      ess: number;
      resampled: boolean;
      health_index: number;
    }
  | { type: "done"; cancelled: boolean; result: ExperimentResult }
  | { type: "error"; message: string };

export interface StreamHandle {
  cancel: () => void;
  done: Promise<void>;
}

/**
 * NDJSON 스트림을 fetch + ReadableStream 으로 소비한다.
 * EventSource(SSE)는 GET 전용이라 POST 바디가 필요한 본 케이스에 부적합하다.
 */
export function streamExperiment(
  req: ExperimentRequest,
  onEvent: (ev: StreamEvent) => void,
): StreamHandle {
  const ac = new AbortController();

  const done = (async () => {
    const resp = await fetch("/api/experiments/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal: ac.signal,
    });
    if (!resp.ok || !resp.body) {
      throw new Error(`HTTP ${resp.status}`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        let nl: number;
        while ((nl = buffer.indexOf("\n")) >= 0) {
          const line = buffer.slice(0, nl).trim();
          buffer = buffer.slice(nl + 1);
          if (!line) continue;
          try {
            onEvent(JSON.parse(line) as StreamEvent);
          } catch (err) {
            console.warn("stream: failed to parse line", line, err);
          }
        }
      }
      if (buffer.trim()) {
        try {
          onEvent(JSON.parse(buffer) as StreamEvent);
        } catch {
          /* ignore trailing garbage */
        }
      }
    } finally {
      reader.releaseLock();
    }
  })();

  return {
    cancel: () => ac.abort(),
    done,
  };
}
