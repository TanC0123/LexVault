import { useSyncExternalStore } from 'react';
import type { EngineTraceEntry, EngineTracePayload } from '@/types/api';

const MAX_TRACES = 80;

let traces: EngineTraceEntry[] = [];
const listeners = new Set<() => void>();

function emit() {
  for (const listener of listeners) {
    listener();
  }
}

export function decodeEngineTraceHeader(headerValue: string | null): EngineTracePayload | null {
  if (!headerValue) return null;
  try {
    const raw = headerValue.trim();
    if (raw.startsWith('{')) {
      return JSON.parse(raw) as EngineTracePayload;
    }
    const binary = atob(raw);
    const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
    const jsonText = new TextDecoder('utf-8').decode(bytes);
    return JSON.parse(jsonText) as EngineTracePayload;
  } catch {
    return null;
  }
}

export function pushEngineTrace(params: {
  method: string;
  path: string;
  status: number;
  transport: 'REST' | 'SSE';
  trace: EngineTracePayload;
}) {
  const entry: EngineTraceEntry = {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    timestamp: new Date().toLocaleTimeString('zh-CN', { hour12: false }),
    ...params,
  };
  traces = [entry, ...traces].slice(0, MAX_TRACES);
  emit();
}

export function clearEngineTraces() {
  traces = [];
  emit();
}

export function useEngineTraces(): EngineTraceEntry[] {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => traces,
  );
}
