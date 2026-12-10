package util;

import exception.DataAccessException;

import java.io.BufferedReader;
import java.io.FileInputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.locks.ReentrantLock;

/**
 * 数据库工具类（单例模式）
 *
 * <p>职责：
 * <ol>
 *   <li><b>连接复用</b>：整个进程持有一个共享 SQLite 连接，避免每次 DAO 操作
 *       都 {@code DriverManager.getConnection()} 建连/断连（旧实现每答一题要建 4 次连接）。</li>
 *   <li><b>事务管理</b>：{@link #executeInTransaction(TxAction)} 通过 ThreadLocal 绑定连接，
 *       让同一业务动作内的多条写操作具备原子性（要么全成功，要么全回滚）。</li>
 *   <li><b>并发串行化</b>：SQLite 为单写者模型，所有数据库访问统一走一把可重入锁，
 *       保证主线程与后台复习提醒线程不会交错写入。</li>
 *   <li><b>建表与增量迁移</b>：执行 schema.sql 建表，并按 {@code PRAGMA user_version}
 *       顺序应用迁移脚本，老库可平滑升级。</li>
 * </ol>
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
            new String[]{
                    // 清理历史重复的待复习提醒（同题可能存在多条未复习记录）
                    "DELETE FROM review_reminders WHERE reminder_id NOT IN ("
                            + "SELECT MIN(reminder_id) FROM review_reminders "
                            + "WHERE is_reviewed = 0 GROUP BY user_id, question_id)",
                    // 同一用户同一题目最多只保留一条「待复习」提醒，从库层面杜绝重复插入
                    "CREATE UNIQUE INDEX IF NOT EXISTS uk_review_pending "
                            + "ON review_reminders(user_id, question_id) WHERE is_reviewed = 0",
                    // 今日答题统计高频查询的复合索引
                    "CREATE INDEX IF NOT EXISTS idx_answer_records_user_time "
                            + "ON answer_records(user_id, answered_at)"
            },
            // ---- v2 → v3 ----
            new String[]{
                    "ALTER TABLE users ADD COLUMN exam_year INTEGER "
                            + "CHECK (exam_year IS NULL OR exam_year BETWEEN 1000 AND 9999)"
            }
    };

    /** schema.sql 建表脚本对应的基线版本 */
    public static final int BASELINE_VERSION = 1;

    /** 当前目标 schema 版本 = 基线 + 迁移数量 */
    public static final int SCHEMA_VERSION = BASELINE_VERSION + MIGRATIONS.length;

    private static volatile DbUtil instance;

    private final String dbPath;
    private final String jdbcUrl;

    /** 进程内共享连接 */
    private Connection sharedConnection;

    /** 事务中绑定的连接（按线程隔离） */
    private final ThreadLocal<Connection> txConnection = new ThreadLocal<>();

    /** 当前线程的事务嵌套深度（用于 savepoint 支持） */
    private final ThreadLocal<Integer> txDepth = ThreadLocal.withInitial(() -> 0);

    /**
     * 全局数据库访问锁（可重入 + 公平）。
     * BaseDao 的每次操作与事务体都持有它，保证 SQLite 单写者语义下的线程安全。
     */
    private final ReentrantLock dbLock = new ReentrantLock(true);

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

    /**
     * 获取 DbUtil 单例实例（双重检查锁）
     */
    public static DbUtil getInstance() {
        if (instance == null) {
            synchronized (DbUtil.class) {
                if (instance == null) {
                    instance = new DbUtil();
                }
            }
        }
        return instance;
    }

    /**
     * 重置单例（仅单元测试使用：切换临时数据库文件）
     */
    public static synchronized void resetInstanceForTest() {
        if (instance != null) {
            instance.shutdown();
        }
        instance = null;
    }

    public String getDbPath() {
        return dbPath;
    }

    public ReentrantLock getDbLock() {
        return dbLock;
    }

    // ==================== 连接管理 ====================

    /**
     * 获取数据库连接。
     *
     * <p><b>注意：调用方不得关闭返回的连接。</b>
     * 若当前线程处于事务中，返回事务绑定的连接；否则返回进程共享连接。
     * 连接的释放由 {@link #shutdown()} 统一负责。
     */
    public Connection getConnection() throws SQLException {
        Connection bound = txConnection.get();
        if (bound != null) {
            return bound;
        }
        dbLock.lock();
        try {
            if (sharedConnection == null || sharedConnection.isClosed()) {
                sharedConnection = openConnection();
            }
            return sharedConnection;
        } finally {
            dbLock.unlock();
        }
    }

    private Connection openConnection() throws SQLException {
        Connection conn = DriverManager.getConnection(jdbcUrl);
        try (Statement stmt = conn.createStatement()) {
            stmt.execute("PRAGMA foreign_keys = ON");     // 外键约束
            stmt.execute("PRAGMA journal_mode = WAL");    // 写前日志：读写并发更好、崩溃可恢复
            stmt.execute("PRAGMA synchronous = NORMAL");  // WAL 下的推荐折中
            stmt.execute("PRAGMA busy_timeout = 5000");   // 锁等待 5s，避免立即抛 SQLITE_BUSY
        }
        LogUtil.debug("SQLite 连接已建立: {}", jdbcUrl);
        return conn;
    }

    /**
     * 判断连接是否由 DbUtil 托管（托管连接不允许业务代码关闭）
     */
    public boolean isManaged(Connection conn) {
        return conn == sharedConnection || conn == txConnection.get();
    }

    /**
     * 关闭共享连接（程序退出时调用）。
     *
     * <p>可重复调用：主线程退出路径与 JVM shutdown hook 都会调，
     * 第二次调用时连接已为 null，直接返回。
     *
     * <p>注意 {@code finally} 中<b>必须</b>释放 {@code dbLock}：
     * 漏掉会让公平锁永久持有一个已死线程的许可，
     * 随后 shutdown hook 再次 lock() 时永久 park，导致 JVM 无法退出。
     */
    public void shutdown() {
        dbLock.lock();
        try {
            if (sharedConnection != null && !sharedConnection.isClosed()) {
                sharedConnection.close();
                LogUtil.debug("SQLite 连接已关闭");
            }
        } catch (SQLException e) {
            LogUtil.warn("关闭数据库连接失败: {}", e.getMessage());
        } finally {
            sharedConnection = null;
            txConnection.remove();
            txDepth.remove();
            dbLock.unlock();
        }
    }

    /**
     * 安全关闭非托管资源（PreparedStatement / ResultSet 等）。
     * 传入 Connection 时，仅在该连接非托管的情况下才真正关闭。
     */
    public void close(AutoCloseable... resources) {
        for (AutoCloseable resource : resources) {
            if (resource == null) {
                continue;
            }
            try {
                if (resource instanceof Connection conn && isManaged(conn)) {
                    continue; // 托管连接由 shutdown() 统一释放
                }
                resource.close();
            } catch (Exception e) {
                LogUtil.warn("关闭资源失败: {}", e.getMessage());
            }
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
     * <p>支持嵌套：内层调用会创建 SAVEPOINT，内层失败只回滚到该保存点。
     * <p>事务体内<b>不要</b>包含控制台交互等阻塞操作，否则会长时间持有数据库锁。
     */
    public <R> R executeInTransaction(TxAction<R> action) {
        dbLock.lock();
        boolean owner = false;
        Connection conn = null;
        String savepoint = null;
        try {
            conn = txConnection.get();
            int depth = txDepth.get();
            if (conn == null) {
                conn = getConnection();
                conn.setAutoCommit(false);
                txConnection.set(conn);
                owner = true;
            } else {
                savepoint = "sp_" + depth;
                try (Statement st = conn.createStatement()) {
                    st.execute("SAVEPOINT " + savepoint);
                }
            }
            txDepth.set(depth + 1);

            R result = action.doInTransaction(conn);

            if (owner) {
                conn.commit();
            } else {
                try (Statement st = conn.createStatement()) {
                    st.execute("RELEASE SAVEPOINT " + savepoint);
                }
            }
            return result;
        } catch (Exception e) {
            rollbackQuietly(conn, owner, savepoint);
            if (e instanceof RuntimeException re) {
                throw re;
            }
            throw new DataAccessException("事务执行", e.getMessage(), e);
        } finally {
            int depth = txDepth.get() - 1;
            if (depth <= 0) {
                txDepth.remove();
            } else {
                txDepth.set(depth);
            }
            if (owner && conn != null) {
                txConnection.remove();
                try {
                    conn.setAutoCommit(true);
                } catch (SQLException ignored) {
                    // 连接状态异常时忽略，下次 getConnection 会重建
                }
            }
            dbLock.unlock();
        }
    }

    /**
     * 无返回值版本的事务执行。
     *
     * <p>注意：方法名与 {@link #executeInTransaction(TxAction)} 刻意区分开，
     * 不做重载。因为「以 throw 结尾」的 lambda 同时兼容两个函数式接口，
     * 重载会让编译器报「引用不明确」。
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

    /** 当前线程是否处于事务中 */
    public boolean inTransaction() {
        return txConnection.get() != null;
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
            ensureBaselineVersion();
            migrate();
            LogUtil.info("数据库初始化完成: {}", dbPath);
        } catch (Exception e) {
            throw new DataAccessException("数据库初始化", e.getMessage(), e);
        }
    }

    /**
     * 全新库（user_version = 0）直接标记为基线版本，
     * 老库（已有表但从未记录版本）同样按基线处理。
     */
    private void ensureBaselineVersion() throws SQLException {
        if (getUserVersion() == 0) {
            setUserVersion(BASELINE_VERSION);
        }
    }

    /**
     * 按 user_version 顺序应用迁移脚本，每步在独立事务中完成并写入新版本号。
     * 幂等：脚本内部均使用 IF NOT EXISTS / 幂等 DELETE，可重复执行。
     */
    private void migrate() throws SQLException {
        int currentVersion = getUserVersion();
        while (currentVersion < SCHEMA_VERSION) {
            int index = currentVersion - BASELINE_VERSION; // 迁移脚本下标
            if (index < 0 || index >= MIGRATIONS.length) {
                LogUtil.warn("缺少 v{} → v{} 的迁移脚本，跳过", currentVersion, currentVersion + 1);
                break;
            }
            String[] scripts = MIGRATIONS[index];
            final int targetVersion = currentVersion + 1;
            executeInTransaction(conn -> {
                try (Statement stmt = conn.createStatement()) {
                    for (String script : scripts) {
                        stmt.execute(script);
                    }
                    stmt.execute("PRAGMA user_version = " + targetVersion);
                }
                return null;
            });
            LogUtil.info("数据库迁移完成: v{} → v{}", currentVersion, targetVersion);
            currentVersion = targetVersion;
        }
    }

    private int getUserVersion() throws SQLException {
        dbLock.lock();
        try {
            Connection conn = getConnection();
            try (Statement stmt = conn.createStatement();
                 ResultSet rs = stmt.executeQuery("PRAGMA user_version")) {
                return rs.next() ? rs.getInt(1) : 0;
            }
        } finally {
            dbLock.unlock();
        }
    }

    private void setUserVersion(int version) throws SQLException {
        dbLock.lock();
        try {
            Connection conn = getConnection();
            try (Statement stmt = conn.createStatement()) {
                stmt.execute("PRAGMA user_version = " + version);
            }
        } finally {
            dbLock.unlock();
        }
    }

    private String loadSchemaSql() throws Exception {
        InputStream is = getClass().getClassLoader().getResourceAsStream("resources/schema.sql");
        if (is == null) {
            is = new FileInputStream("src/resources/schema.sql"); // 开发环境回退
        }
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(is, StandardCharsets.UTF_8))) {
            StringBuilder sb = new StringBuilder();
            String line;
            while ((line = reader.readLine()) != null) {
                sb.append(line).append('\n');
            }
            return sb.toString();
        } finally {
            is.close();
        }
    }

    /**
     * 拆分 SQL 脚本为独立语句。
     * 相比旧实现的 {@code sql.split(";")}，这里会跳过单引号字符串内与注释中的分号，
     * 避免包含分号的字面量被错误切断。
     */
    static List<String> splitStatements(String sql) {
        List<String> statements = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        boolean inSingleQuote = false;
        boolean inLineComment = false;

        for (int i = 0; i < sql.length(); i++) {
            char c = sql.charAt(i);
            char next = i + 1 < sql.length() ? sql.charAt(i + 1) : '\0';

            if (inLineComment) {
                if (c == '\n') {
                    inLineComment = false;
                    current.append(c);
                }
                continue;
            }
            if (!inSingleQuote && c == '-' && next == '-') {
                inLineComment = true;
                i++;
                continue;
            }
            if (c == '\'') {
                // '' 表示转义的单引号
                if (inSingleQuote && next == '\'') {
                    current.append("''");
                    i++;
                    continue;
                }
                inSingleQuote = !inSingleQuote;
                current.append(c);
                continue;
            }
            if (c == ';' && !inSingleQuote) {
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

    // ==================== 兼容旧 API ====================

    /**
     * 执行一条无参数更新语句（迁移、维护用途）
     */
    public int executeUpdate(String sql, Object... params) {
        dbLock.lock();
        try {
            Connection conn = getConnection();
            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                for (int i = 0; i < params.length; i++) {
                    ps.setObject(i + 1, params[i]);
                }
                return ps.executeUpdate();
            }
        } catch (SQLException e) {
            throw new DataAccessException("执行更新", e.getMessage(), e);
        } finally {
            dbLock.unlock();
        }
    }
}
