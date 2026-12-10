package dao;

import exception.DataAccessException;
import util.DbUtil;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * DAO 基类
 *
 * <p>提供通用的数据库操作方法，减少重复代码。相比旧实现的三处关键改进：
 * <ol>
 *   <li><b>连接不再每次新建/关闭</b>：统一从 {@link DbUtil#getConnection()} 获取进程共享连接，
 *       或事务中绑定的连接；try-with-resources 只包裹 Statement / ResultSet。</li>
 *   <li><b>并发安全</b>：所有操作持有 DbUtil 的全局可重入锁，
 *       保证主线程与后台复习提醒线程对 SQLite 的访问被串行化。</li>
 *   <li><b>异常隔离</b>：{@link SQLException} 统一转换为 {@link DataAccessException}，
 *       用户可见消息不含表名/SQL 细节，原始异常保留在 cause 中供日志使用。</li>
 * </ol>
 *
 * @param <T> 实体类型
 */
public abstract class BaseDao<T> {

    /** LIKE 查询使用的转义符 */
    private static final char LIKE_ESCAPE_CHAR = '\\';

    /**
     * 执行查询，返回实体列表
     */
    protected List<T> queryList(String sql, RowMapper<T> mapper, Object... params) {
        return queryForList(sql, mapper, params);
    }

    /**
     * 执行查询，返回<b>任意类型</b>的列表。
     *
     * <p>用于聚合/投影查询（如 {@code SELECT plan_date ...}、{@code SELECT COUNT(*), SUM(...)}），
     * 这类结果并不是 DAO 的实体类型 T，因此不能走 {@link #queryList(String, RowMapper, Object...)}。
     */
    protected <R> List<R> queryForList(String sql, RowMapper<R> mapper, Object... params) {
        List<R> results = new ArrayList<>();
        DbUtil db = DbUtil.getInstance();
        db.getDbLock().lock();
        try {
            Connection conn = db.getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                setParameters(ps, params);
                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        results.add(mapper.mapRow(rs));
                    }
                }
            }
        } catch (SQLException e) {
            throw new DataAccessException("查询", e.getMessage(), e);
        } finally {
            db.getDbLock().unlock();
        }
        return results;
    }

    /**
     * 执行查询，返回单个实体（可能为 null）
     */
    protected T queryOne(String sql, RowMapper<T> mapper, Object... params) {
        List<T> results = queryList(sql, mapper, params);
        return results.isEmpty() ? null : results.get(0);
    }

    /**
     * 执行更新（INSERT/UPDATE/DELETE），返回影响行数
     */
    protected int update(String sql, Object... params) {
        DbUtil db = DbUtil.getInstance();
        db.getDbLock().lock();
        try {
            Connection conn = db.getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                setParameters(ps, params);
                return ps.executeUpdate();
            }
        } catch (SQLException e) {
            throw new DataAccessException("更新", e.getMessage(), e);
        } finally {
            db.getDbLock().unlock();
        }
    }

    /**
     * 执行插入并返回自增主键
     */
    protected int insertAndReturnKey(String sql, Object... params) {
        DbUtil db = DbUtil.getInstance();
        db.getDbLock().lock();
        try {
            Connection conn = db.getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql, PreparedStatement.RETURN_GENERATED_KEYS)) {
                setParameters(ps, params);
                ps.executeUpdate();
                try (ResultSet keys = ps.getGeneratedKeys()) {
                    if (keys.next()) {
                        return keys.getInt(1);
                    }
                }
            }
        } catch (SQLException e) {
            throw new DataAccessException("插入", e.getMessage(), e);
        } finally {
            db.getDbLock().unlock();
        }
        return -1;
    }

    /**
     * 查询计数
     */
    protected int queryCount(String sql, Object... params) {
        return (int) queryLong(sql, params);
    }

    /**
     * 查询单列 long 值（SUM / COUNT 等聚合）
     */
    protected long queryLong(String sql, Object... params) {
        DbUtil db = DbUtil.getInstance();
        db.getDbLock().lock();
        try {
            Connection conn = db.getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                setParameters(ps, params);
                try (ResultSet rs = ps.executeQuery()) {
                    if (rs.next()) {
                        return rs.getLong(1);
                    }
                }
            }
        } catch (SQLException e) {
            throw new DataAccessException("聚合查询", e.getMessage(), e);
        } finally {
            db.getDbLock().unlock();
        }
        return 0L;
    }

    /**
     * 分组查询：把「key 列 + 多个数值列」的结果聚合成 Map，用于一次性取回多个实体的统计值，
     * 消除循环内逐条查询造成的 N+1 问题。
     *
     * @param sql        形如 {@code SELECT subject_id, COUNT(*), SUM(is_correct) FROM ... GROUP BY subject_id}
     * @param keyMapper  把结果行映射为 Map 的 key
     * @param valueMapper 把结果行映射为 Map 的 value
     */
    protected <K, V> Map<K, V> queryGrouped(String sql, RowMapper<K> keyMapper,
                                            RowMapper<V> valueMapper, Object... params) {
        Map<K, V> results = new HashMap<>();
        DbUtil db = DbUtil.getInstance();
        db.getDbLock().lock();
        try {
            Connection conn = db.getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                setParameters(ps, params);
                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        results.put(keyMapper.mapRow(rs), valueMapper.mapRow(rs));
                    }
                }
            }
        } catch (SQLException e) {
            throw new DataAccessException("分组查询", e.getMessage(), e);
        } finally {
            db.getDbLock().unlock();
        }
        return results;
    }

    /**
     * 构造 IN 子句占位符："?, ?, ?"
     *
     * @param size 元素个数
     * @throws IllegalArgumentException size &lt;= 0
     */
    protected static String placeholders(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("IN 子句至少需要一个元素");
        }
        return String.join(", ", java.util.Collections.nCopies(size, "?"));
    }

    /**
     * 转义 LIKE 模式中的通配符（% _ \），防止用户输入被当作通配符
     * 造成全表匹配或语义偏差（LIKE 通配符注入）。
     *
     * <p>使用时 SQL 需写成 {@code ... LIKE ? ESCAPE '\'}
     */
    protected static String escapeLike(String keyword) {
        if (keyword == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder(keyword.length() + 8);
        for (int i = 0; i < keyword.length(); i++) {
            char c = keyword.charAt(i);
            if (c == LIKE_ESCAPE_CHAR || c == '%' || c == '_') {
                sb.append(LIKE_ESCAPE_CHAR);
            }
            sb.append(c);
        }
        return sb.toString();
    }

    /**
     * 把集合展开为参数数组（配合 {@link #placeholders(int)} 使用）
     */
    protected static Object[] toArray(Collection<?> values) {
        return values.toArray();
    }

    /**
     * 设置 PreparedStatement 参数
     */
    private void setParameters(PreparedStatement ps, Object... params) throws SQLException {
        for (int i = 0; i < params.length; i++) {
            ps.setObject(i + 1, params[i]);
        }
    }

    /**
     * 行映射器函数式接口
     */
    @FunctionalInterface
    protected interface RowMapper<R> {
        R mapRow(ResultSet rs) throws SQLException;
    }
}
