package util;

import exception.DataAccessException;

import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

/**
 * 数据库工具类（单例模式）
 *
 * <p>职责：
 * <ol>
 *   <li><b>连接复用</b>：整个进程持有一个共享 SQLite 连接，避免每次 DAO 操作都建连/断连。</li>
 *   <li><b>事务管理</b>：{@link #executeInTransaction(TxAction)} 让同一业务动作内的多条写操作
 *       具备原子性；嵌套调用用 SAVEPOINT 隔离，内层失败只回滚到保存点。</li>
 *   <li><b>建表与增量迁移</b>：执行 schema.sql 建表，并按 {@code PRAGMA user_version}
 *       顺序应用迁移脚本，老库可平滑升级。</li>
 * </ol>
 *
 * <p><b>为什么没有连接池、全局锁和 ThreadLocal：</b>本系统是单用户命令行程序，
 * 所有数据库访问都发生在主线程这一条调用栈上（后台提醒线程已移除），
 * 不存在并发写入，因此事务状态用普通字段即可，无需为不存在的并发付复杂度。
 *
 * <p><b>日志模式：</b>使用 SQLite 默认的 DELETE 回滚日志，不产生 {@code -wal}/{@code -shm}
 * 侧车文件，整个项目目录可以直接拷贝到另一台电脑（Mac / Windows 通用）。
 *
 * <p>数据库文件路径可通过系统属性 {@code mindflow.db.path} 覆盖（单元测试使用临时库）。
 */
public class DbUtil {

    /**
     * 增量迁移脚本：MIGRATIONS[i] 表示「从版本 (BASELINE_VERSION + i) 升级到 (BASELINE_VERSION + i + 1)」。
     * 注意：必须声明在 SCHEMA_VERSION 之前，静态字段按文本顺序初始化。
     */
    private static final String[][] MIGRATIONS = {
            // ---- v1 → v2 ----
            // 今日答题统计高频查询的复合索引。
            // 原先此步还包含 review_reminders 去重与唯一索引；该表已在 v4 下线，
            // 相关语句一并移除，避免全新库（schema.sql 不再建该表）迁移时报「表不存在」。
            new String[]{
                    "CREATE INDEX IF NOT EXISTS idx_answer_records_user_time "
                            + "ON answer_records(user_id, answered_at)"
            },
            // ---- v2 → v3 ----
            new String[]{
                    "ALTER TABLE users ADD COLUMN exam_year INTEGER "
                            + "CHECK (exam_year IS NULL OR exam_year BETWEEN 1000 AND 9999)"
            },
            // ---- v3 → v4 ----
            // 定时复习提醒子系统已下线（改为错题本驱动复习），清理遗留空表，
            // 使 schema.sql、Java 代码与实际库结构三者一致。
            new String[]{
                    "DROP TABLE IF EXISTS review_reminders"
            }
    };

    /** schema.sql 建表脚本对应的基线版本 */
    public static final int BASELINE_VERSION = 1;

    /** 当前目标 schema 版本 = 基线 + 迁移数量 */
    public static final int SCHEMA_VERSION = BASELINE_VERSION + MIGRATIONS.length;

    private static DbUtil instance;

    private final String dbPath;
    private final String jdbcUrl;

    /** 进程内共享连接 */
    private Connection sharedConnection;

    /** 事务中绑定的连接；null 表示当前不在事务里 */
    private Connection txConnection;

    /** 事务嵌套深度（用于 savepoint 命名与释放） */
    private int txDepth;

    private DbUtil() {
        this(System.getProperty("mindflow.db.path", "mindflow.db"));
    }

    /** 供测试注入自定义库文件路径 */
    private DbUtil(String dbPath) {
        this.dbPath = dbPath;
        this.jdbcUrl = "jdbc:sqlite:" + dbPath;
        try {
            Class.forName("org.sqlite.JDBC");
        } catch (ClassNotFoundException e) {
            throw new IllegalStateException(
                    "SQLite JDBC 驱动未找到，请确保 lib/sqlite-jdbc.jar 在 classpath 中", e);
        }
    }

    /** 获取 DbUtil 单例实例 */
    public static synchronized DbUtil getInstance() {
        if (instance == null) {
            instance = new DbUtil();
        }
        return instance;
    }

    /** 重置单例（仅单元测试使用：切换临时数据库文件） */
    public static synchronized void resetInstanceForTest() {
        if (instance != null) {
            instance.shutdown();
        }
        instance = null;
    }

    public String getDbPath() {
        return dbPath;
    }

    // ==================== 连接管理 ====================

    /**
     * 获取数据库连接。
     *
     * <p><b>调用方不得关闭返回的连接</b>：它由 {@link #shutdown()} 统一释放。
     * 处于事务中时返回事务绑定的连接，否则返回进程共享连接。
     */
    public Connection getConnection() throws SQLException {
        if (txConnection != null) {
            return txConnection;
        }
        if (sharedConnection == null || sharedConnection.isClosed()) {
            sharedConnection = openConnection();
        }
        return sharedConnection;
    }

    private Connection openConnection() throws SQLException {
        Connection conn = DriverManager.getConnection(jdbcUrl);
        try (Statement stmt = conn.createStatement()) {
            stmt.execute("PRAGMA foreign_keys = ON");      // 外键约束：删账号/删题目时级联清理
            stmt.execute("PRAGMA journal_mode = DELETE");  // 不产生 -wal/-shm 侧车文件
            stmt.execute("PRAGMA synchronous = FULL");     // 单用户场景下优先保证落盘可靠
            stmt.execute("PRAGMA busy_timeout = 5000");    // 外部工具占用库文件时等待而非立即报错
        }
        LogUtil.debug("SQLite 连接已建立: {}", jdbcUrl);
        return conn;
    }

    /** 关闭共享连接（程序退出时调用，可重复调用） */
    public void shutdown() {
        try {
            if (sharedConnection != null && !sharedConnection.isClosed()) {
                sharedConnection.close();
                LogUtil.debug("SQLite 连接已关闭");
            }
        } catch (SQLException e) {
            LogUtil.warn("关闭数据库连接失败: {}", e.getMessage());
        } finally {
            sharedConnection = null;
            txConnection = null;
            txDepth = 0;
        }
    }

    // ==================== 事务支持 ====================

    /** 事务体（有返回值） */
    @FunctionalInterface
    public interface TxAction<R> {
        R doInTransaction(Connection conn) throws Exception;
    }

    /** 事务体（无返回值） */
    @FunctionalInterface
    public interface TxVoid {
        void doInTransaction(Connection conn) throws Exception;
    }

    /**
     * 在事务中执行一组数据库操作，任一步失败则整体回滚。
     *
     * <p>支持嵌套：内层调用创建 SAVEPOINT，内层失败只回滚到该保存点。
     * <p>事务体内<b>不要</b>包含控制台交互等阻塞操作，否则会长时间占用数据库。
     */
    public <R> R executeInTransaction(TxAction<R> action) {
        boolean owner = false;
        Connection conn = null;
        String savepoint = null;
        try {
            conn = txConnection;
            if (conn == null) {
                conn = getConnection();
                conn.setAutoCommit(false);
                txConnection = conn;
                owner = true;
            } else {
                savepoint = "sp_" + txDepth;
                try (Statement st = conn.createStatement()) {
                    st.execute("SAVEPOINT " + savepoint);
                }
            }
            txDepth++;

            R result = action.doInTransaction(conn);

            try (Statement st = conn.createStatement()) {
                st.execute(owner ? "COMMIT" : "RELEASE SAVEPOINT " + savepoint);
            }
            return result;
        } catch (Exception e) {
            rollbackQuietly(conn, owner, savepoint);
            if (e instanceof RuntimeException re) {
                throw re;
            }
            throw new DataAccessException("事务执行", e.getMessage(), e);
        } finally {
            txDepth--;
            if (owner && conn != null) {
                txConnection = null;
                try {
                    conn.setAutoCommit(true);
                } catch (SQLException ignored) {
                    // 连接状态异常时忽略，下次 getConnection 会重建
                }
            }
        }
    }

    /**
     * 无返回值版本的事务执行。
     *
     * <p>方法名与 {@link #executeInTransaction(TxAction)} 刻意区分、不做重载：
     * 「以 throw 结尾」的 lambda 同时兼容两个函数式接口，重载会让编译器报「引用不明确」。
     */
    public void runInTransaction(TxVoid action) {
        executeInTransaction(conn -> {
            action.doInTransaction(conn);
            return null;
        });
    }

    private void rollbackQuietly(Connection conn, boolean owner, String savepoint) {
        if (conn == null) {
            return;
        }
        try (Statement st = conn.createStatement()) {
            if (owner) {
                st.execute("ROLLBACK");
            } else if (savepoint != null) {
                st.execute("ROLLBACK TO SAVEPOINT " + savepoint);
            }
        } catch (SQLException ex) {
            LogUtil.error("事务回滚失败: {}", ex.getMessage());
        }
    }

    // ==================== 初始化与迁移 ====================

    /**
     * 初始化数据库：执行 schema.sql 建表脚本 + 增量迁移。
     * 表已存在时跳过（IF NOT EXISTS），可重复执行。
     */
    public void initDatabase() {
        try {
            String sql = loadSchemaSql();
            executeInTransaction(conn -> {
                try (Statement stmt = conn.createStatement()) {
                    for (String s : splitStatements(sql)) {
                        stmt.execute(s);
                    }
                }
                return null;
            });
            if (getUserVersion() == 0) {
                setUserVersion(BASELINE_VERSION);   // 全新库直接标记为基线版本
            }
            migrate();
            LogUtil.info("数据库初始化完成: {}", dbPath);
        } catch (Exception e) {
            throw new DataAccessException("数据库初始化", e.getMessage(), e);
        }
    }

    /** 按 user_version 顺序应用迁移脚本，每步在独立事务中完成并写入新版本号 */
    private void migrate() throws SQLException {
        int current = getUserVersion();
        while (current < SCHEMA_VERSION) {
            int index = current - BASELINE_VERSION;
            if (index < 0 || index >= MIGRATIONS.length) {
                LogUtil.warn("缺少 v{} → v{} 的迁移脚本，跳过", current, current + 1);
                break;
            }
            String[] scripts = MIGRATIONS[index];
            final int target = current + 1;
            executeInTransaction(conn -> {
                try (Statement stmt = conn.createStatement()) {
                    for (String script : scripts) {
                        stmt.execute(script);
                    }
                    stmt.execute("PRAGMA user_version = " + target);
                }
                return null;
            });
            LogUtil.info("数据库迁移完成: v{} → v{}", current, target);
            current = target;
        }
    }

    private int getUserVersion() throws SQLException {
        try (Statement stmt = getConnection().createStatement();
             ResultSet rs = stmt.executeQuery("PRAGMA user_version")) {
            return rs.next() ? rs.getInt(1) : 0;
        }
    }

    private void setUserVersion(int version) throws SQLException {
        try (Statement stmt = getConnection().createStatement()) {
            stmt.execute("PRAGMA user_version = " + version);
        }
    }

    private String loadSchemaSql() throws IOException {
        InputStream is = getClass().getClassLoader().getResourceAsStream("resources/schema.sql");
        if (is == null) {
            is = new FileInputStream("src/resources/schema.sql"); // 开发环境回退
        }
        try (InputStream in = is) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    /**
     * 拆分 SQL 脚本为独立语句：跳过 {@code --} 行注释与单引号字符串内的分号，
     * 避免 {@code datetime('now','localtime')} 这类字面量或注释被错误切断。
     */
    static List<String> splitStatements(String sql) {
        List<String> statements = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        boolean inQuote = false;
        for (int i = 0; i < sql.length(); i++) {
            char c = sql.charAt(i);
            if (!inQuote && c == '-' && i + 1 < sql.length() && sql.charAt(i + 1) == '-') {
                while (i < sql.length() && sql.charAt(i) != '\n') {
                    i++;
                }
                continue;
            }
            if (c == '\'') {
                inQuote = !inQuote;   // '' 转义会翻转两次，状态不变
            }
            if (c == ';' && !inQuote) {
                addIfNotBlank(statements, current);
                continue;
            }
            current.append(c);
        }
        addIfNotBlank(statements, current);
        return statements;
    }

    private static void addIfNotBlank(List<String> list, StringBuilder sb) {
        String trimmed = sb.toString().trim();
        if (!trimmed.isEmpty()) {
            list.add(trimmed);
        }
        sb.setLength(0);
    }
}
