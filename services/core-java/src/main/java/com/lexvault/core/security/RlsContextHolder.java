package com.lexvault.core.security;

import java.util.UUID;
import java.util.function.Supplier;

/**
 * Thread-local holder carrying the authenticated lawyer's PostgreSQL RLS session context.
 * Consumed by {@link com.lexvault.core.config.RlsDataSourceTransactionManager} on transaction begin
 * to execute transaction-scoped {@code set_config('app.current_*', ..., true)} (SET LOCAL).
 */
public final class RlsContextHolder {

    private static final ThreadLocal<RlsContext> CONTEXT = new ThreadLocal<>();

    private RlsContextHolder() {
    }

    public record RlsContext(UUID firmId, UUID lawyerId, String role, boolean systemBypass) {
    }

    public static void set(UUID firmId, UUID lawyerId, String role) {
        CONTEXT.set(new RlsContext(firmId, lawyerId, role, false));
    }

    public static RlsContext get() {
        return CONTEXT.get();
    }

    public static boolean hasUserContext() {
        RlsContext ctx = CONTEXT.get();
        return ctx != null && !ctx.systemBypass() && ctx.firmId() != null && ctx.lawyerId() != null;
    }

    public static void clear() {
        CONTEXT.remove();
    }

    /**
     * Executes system-level non-RLS operations (e.g., Outbox Relay, Login) with no RLS context,
     * keeping PostgreSQL RLS strictly Fail-Closed on all protected tables.
     */
    public static <T> T runWithoutRlsContext(Supplier<T> supplier) {
        RlsContext previous = CONTEXT.get();
        CONTEXT.set(new RlsContext(null, null, null, true));
        try {
            return supplier.get();
        } finally {
            if (previous == null) {
                CONTEXT.remove();
            } else {
                CONTEXT.set(previous);
            }
        }
    }

    public static void runWithoutRlsContext(Runnable runnable) {
        runWithoutRlsContext(() -> {
            runnable.run();
            return null;
        });
    }
}
