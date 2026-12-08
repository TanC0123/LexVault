package com.lexvault.core.xray;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

/**
 * Collects per-request database observability metadata emitted via the {@code X-Engine-Trace}
 * HTTP response header for the frontend Engine X-Ray drawer.
 */
public final class EngineTraceContext {

    private static final ThreadLocal<TraceState> HOLDER = new ThreadLocal<>();

    private EngineTraceContext() {
    }

    public static void start() {
        HOLDER.set(new TraceState(System.nanoTime()));
    }

    public static void setRlsContext(UUID firmId, UUID lawyerId, String role) {
        TraceState state = ensure();
        Map<String, Object> rls = new LinkedHashMap<>();
        rls.put("firm_id", firmId != null ? firmId.toString() : null);
        rls.put("lawyer_id", lawyerId != null ? lawyerId.toString() : null);
        rls.put("role", role);
        rls.put("scope", "SET LOCAL (tx-bound)");
        state.rlsContext = rls;
    }

    public static void record(String sqlOrProc, String indexPath, Integer rowsReturned) {
        TraceState state = ensure();
        if (sqlOrProc != null) {
            state.sqlOrProc = sqlOrProc;
        }
        if (indexPath != null) {
            state.indexPath = indexPath;
        }
        if (rowsReturned != null) {
            state.rowsReturned = rowsReturned;
        }
    }

    public static void setCache(String cacheInfo) {
        ensure().cache = cacheInfo;
    }

    public static Map<String, Object> snapshot() {
        TraceState state = HOLDER.get();
        if (state == null) {
            return null;
        }
        double latencyMs = Math.round(((System.nanoTime() - state.startNanos) / 1_000_000.0) * 100.0) / 100.0;
        Map<String, Object> map = new LinkedHashMap<>();
        map.put("service", "core-java");
        map.put("rls_context", state.rlsContext != null ? state.rlsContext : Map.of("scope", "NONE (Fail-Closed)"));
        map.put("sql_or_proc", state.sqlOrProc != null ? state.sqlOrProc : "N/A");
        map.put("index_path", state.indexPath != null ? state.indexPath : "PostgreSQL 17 B-Tree / RLS");
        map.put("cache", state.cache != null ? state.cache : "PG Direct");
        if (state.rowsReturned != null) {
            map.put("rows_returned", state.rowsReturned);
        }
        map.put("latency_ms", latencyMs);
        return map;
    }

    public static void clear() {
        HOLDER.remove();
    }

    private static TraceState ensure() {
        TraceState state = HOLDER.get();
        if (state == null) {
            state = new TraceState(System.nanoTime());
            HOLDER.set(state);
        }
        return state;
    }

    private static final class TraceState {
        final long startNanos;
        Map<String, Object> rlsContext;
        String sqlOrProc;
        String indexPath;
        String cache;
        Integer rowsReturned;

        TraceState(long startNanos) {
            this.startNanos = startNanos;
        }
    }
}
