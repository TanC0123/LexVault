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
 * Transaction-level PostgreSQL Row-Level Security (RLS) context injector.
 *
 * <p>Guarantees zero connection-pool cross-tenant / cross-lawyer leakage under HikariCP:
 * immediately after {@code super.doBegin()} acquires a physical JDBC connection and disables
 * auto-commit, this manager injects {@code app.current_firm_id}, {@code app.current_lawyer_id},
 * and {@code app.current_role} via {@code set_config(..., true)} (equivalent to {@code SET LOCAL}).
 * PostgreSQL automatically discards these values on COMMIT or ROLLBACK before the connection
 * returns to the pool.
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
