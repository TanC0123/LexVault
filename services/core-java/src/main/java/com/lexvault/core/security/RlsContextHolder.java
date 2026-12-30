package com.lexvault.core.security;

import java.util.UUID;
import java.util.function.Supplier;

/**
 * 承载已认证律师 PostgreSQL RLS 会话上下文的线程局部（ThreadLocal）容器。
 * 由 {@link com.lexvault.core.config.RlsDataSourceTransactionManager} 在事务开启阶段消费，
 * 以执行事务作用域的 {@code set_config('app.current_*', ..., true)}（等价于 SET LOCAL）。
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
     * 在不携带用户 RLS 上下文的模式下执行系统级非 RLS 操作（例如 Outbox 发件箱中继、用户登录），
     * 同时确保所有受保护表上的 PostgreSQL RLS 策略严格保持 Fail-Closed（默认拒绝）状态。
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
