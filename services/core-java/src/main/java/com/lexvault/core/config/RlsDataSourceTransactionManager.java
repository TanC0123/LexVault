package com.lexvault.core.config;

import com.lexvault.core.security.RlsContextHolder;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.jdbc.datasource.ConnectionHolder;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionSynchronizationManager;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

/**
 * 事务级 PostgreSQL 行级安全（RLS）上下文注入器。
 *
 * <p>在 HikariCP 连接池复用场景下保障零跨租户、零跨律师数据泄漏：
 * 在 {@code super.doBegin()} 获取物理 JDBC 连接并关闭自动提交（auto-commit）后，
 * 本管理器立即通过 {@code set_config(..., true)}（等价于 {@code SET LOCAL}）
 * 注入 {@code app.current_firm_id}、{@code app.current_lawyer_id} 与 {@code app.current_role}。
 * PostgreSQL 会在事务 COMMIT 或 ROLLBACK 且连接归还连接池之前自动丢弃这些配置值，
 * 避免会话上下文污染后续复用的事务。
 */
public class RlsDataSourceTransactionManager extends DataSourceTransactionManager {

    private static final String SET_LOCAL_RLS_SQL =
            "SELECT set_config('app.current_firm_id', ?, true), " +
            "set_config('app.current_lawyer_id', ?, true), " +
            "set_config('app.current_role', ?, true)";

    public RlsDataSourceTransactionManager(DataSource dataSource) {
        super(dataSource);
    }

    @Override
    protected void doBegin(Object transaction, TransactionDefinition definition) {
        super.doBegin(transaction, definition);

        RlsContextHolder.RlsContext ctx = RlsContextHolder.get();
        if (ctx == null || ctx.systemBypass() || ctx.firmId() == null || ctx.lawyerId() == null) {
            return;
        }

        ConnectionHolder holder = (ConnectionHolder) TransactionSynchronizationManager.getResource(obtainDataSource());
        if (holder == null) {
            doCleanupAfterCompletion(transaction);
            throw new CannotCreateTransactionException("Missing JDBC ConnectionHolder after transaction begin");
        }

        Connection con = holder.getConnection();
        try (PreparedStatement ps = con.prepareStatement(SET_LOCAL_RLS_SQL)) {
            ps.setString(1, ctx.firmId().toString());
            ps.setString(2, ctx.lawyerId().toString());
            ps.setString(3, ctx.role());
            ps.execute();
            EngineTraceContext.setRlsContext(ctx.firmId(), ctx.lawyerId(), ctx.role());
        } catch (SQLException ex) {
            doCleanupAfterCompletion(transaction);
            throw new CannotCreateTransactionException(
                    "Failed to apply PostgreSQL SET LOCAL RLS context on transaction begin", ex);
        }
    }
}
