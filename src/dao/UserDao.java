package dao;

import exception.DuplicateException;
import model.User;
import util.TimestampUtil;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 用户数据访问对象
 */
public class UserDao extends BaseDao<User> {

    private static final UserDao INSTANCE = new UserDao();

    public static UserDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<User> ROW_MAPPER = this::mapRow;

    /**
     * 根据用户名查询用户
     */
    public User findByUsername(String username) {
        String sql = "SELECT * FROM users WHERE username = ?";
        return queryOne(sql, ROW_MAPPER, username);
    }

    /**
     * 根据 ID 查询用户
     */
    public User findById(int userId) {
        String sql = "SELECT * FROM users WHERE user_id = ?";
        return queryOne(sql, ROW_MAPPER, userId);
    }

    /**
     * 检查用户名是否存在
     */
    public boolean existsByUsername(String username) {
        String sql = "SELECT COUNT(*) FROM users WHERE username = ?";
        return queryCount(sql, username) > 0;
    }

    /**
     * 插入新用户，返回自增 ID。
     *
     * <p>用户名唯一性最终由数据库 UNIQUE 约束保证：即使业务层的
     * {@link #existsByUsername(String)} 预检查与插入之间存在并发窗口（TOCTOU），
     * 约束冲突也会被转换为 {@link DuplicateException}，不会产生重复账号。
     */
    public int insert(User user) {
        String sql = "INSERT INTO users (username, password, nickname, target_school, target_major, exam_year, exam_date) VALUES (?, ?, ?, ?, ?, ?, ?)";
        try {
            return insertAndReturnKey(sql,
                    user.getUsername(),
                    user.getPassword(),
                    user.getNickname(),
                    user.getTargetSchool(),
                    user.getTargetMajor(),
                    user.getExamYear(),
                    user.getExamDate());
        } catch (RuntimeException e) {
            if (isUniqueConstraintViolation(e)) {
                throw new DuplicateException("用户", "用户名", user.getUsername());
            }
            throw e;
        }
    }

    /**
     * 更新用户信息
     */
    public int update(User user) {
        String sql = "UPDATE users SET nickname = ?, target_school = ?, target_major = ?, exam_year = ?, exam_date = ?, updated_at = datetime('now', 'localtime') WHERE user_id = ?";
        return update(sql,
                user.getNickname(),
                user.getTargetSchool(),
                user.getTargetMajor(),
                user.getExamYear(),
                user.getExamDate(),
                user.getUserId());
    }

    /**
     * 更新密码（登录成功后透明升级哈希算法时也走这里）
     */
    public int updatePassword(int userId, String hashedPassword) {
        String sql = "UPDATE users SET password = ?, updated_at = datetime('now', 'localtime') WHERE user_id = ?";
        return update(sql, hashedPassword, userId);
    }

    public int updateExamDate(int userId, String examDate) {
        return update("UPDATE users SET exam_date = ?, updated_at = datetime('now', 'localtime') WHERE user_id = ?",
                examDate, userId);
    }

    public int deleteById(int userId) {
        return update("DELETE FROM users WHERE user_id = ?", userId);
    }

    /**
     * 查询所有用户
     */
    public List<User> findAll() {
        String sql = "SELECT * FROM users ORDER BY created_at DESC";
        return queryList(sql, ROW_MAPPER);
    }

    /** 判断异常链中是否包含 SQLite 唯一约束冲突（SQLITE_CONSTRAINT, errorCode=19） */
    private boolean isUniqueConstraintViolation(Throwable e) {
        for (Throwable t = e; t != null; t = t.getCause()) {
            if (t instanceof SQLException sqlEx) {
                if (sqlEx.getErrorCode() == 19) {
                    return true;
                }
                String msg = sqlEx.getMessage();
                return msg != null && msg.contains("UNIQUE constraint failed");
            }
        }
        return false;
    }

    private User mapRow(ResultSet rs) throws SQLException {
        User user = new User();
        user.setUserId(rs.getInt("user_id"));
        user.setUsername(rs.getString("username"));
        user.setPassword(rs.getString("password"));
        user.setNickname(rs.getString("nickname"));
        user.setTargetSchool(rs.getString("target_school"));
        user.setTargetMajor(rs.getString("target_major"));
        int examYear = rs.getInt("exam_year");
        user.setExamYear(rs.wasNull() ? null : examYear);
        user.setExamDate(rs.getString("exam_date"));

        LocalDateTime createdAt = TimestampUtil.parseDateTime(rs.getString("created_at"));
        if (createdAt != null) {
            user.setCreatedAt(createdAt);
        }
        LocalDateTime updatedAt = TimestampUtil.parseDateTime(rs.getString("updated_at"));
        if (updatedAt != null) {
            user.setUpdatedAt(updatedAt);
        }
        return user;
    }
}
