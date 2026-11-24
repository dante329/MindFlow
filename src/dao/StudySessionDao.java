package dao;

import model.StudySession;
import util.TimestampUtil;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 学习会话数据访问对象
 */
public class StudySessionDao extends BaseDao<StudySession> {

    private static final StudySessionDao INSTANCE = new StudySessionDao();

    public static StudySessionDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<StudySession> ROW_MAPPER = this::mapRow;

    /**
     * 插入新会话
     */
    public int insert(StudySession session) {
        String sql = "INSERT INTO study_sessions (user_id, subject_id, start_time) VALUES (?, ?, ?)";
        return insertAndReturnKey(sql,
                session.getUserId(),
                session.getSubjectId(),
                TimestampUtil.format(session.getStartTime()));
    }

    /**
     * 结束会话
     */
    public void endSession(int sessionId, long durationMs, int questionsDone) {
        String sql = "UPDATE study_sessions SET end_time = datetime('now', 'localtime'), duration_ms = ?, questions_done = ? WHERE session_id = ?";
        update(sql, durationMs, questionsDone, sessionId);
    }

    /**
     * 查询用户今天的学习总时长（毫秒）
     *
     * <p>改用 BaseDao 的聚合查询模板，不再手工管理 Connection
     * （旧实现绕过 BaseDao 直接建连接，风格不一致且存在资源泄漏风险）。
     */
    public long sumTodayDuration(int userId) {
        String sql = "SELECT COALESCE(SUM(duration_ms), 0) FROM study_sessions WHERE user_id = ? AND date(start_time) = date('now', 'localtime')";
        return queryLong(sql, userId);
    }

    /**
     * 查询最近 N 天的学习会话
     */
    public List<StudySession> findRecent(int userId, int days) {
        String sql = "SELECT * FROM study_sessions WHERE user_id = ? AND start_time >= datetime('now', 'localtime', '-' || ? || ' days') ORDER BY start_time DESC";
        return queryList(sql, ROW_MAPPER, userId, days);
    }

    private StudySession mapRow(ResultSet rs) throws SQLException {
        StudySession session = new StudySession();
        session.setSessionId(rs.getInt("session_id"));
        session.setUserId(rs.getInt("user_id"));
        int subjectId = rs.getInt("subject_id");
        session.setSubjectId(rs.wasNull() ? null : subjectId);
        session.setDurationMs(rs.getLong("duration_ms"));
        session.setQuestionsDone(rs.getInt("questions_done"));

        LocalDateTime startTime = TimestampUtil.parseDateTime(rs.getString("start_time"));
        if (startTime != null) {
            session.setStartTime(startTime);
        }
        LocalDateTime endTime = TimestampUtil.parseDateTime(rs.getString("end_time"));
        if (endTime != null) {
            session.setEndTime(endTime);
        }
        return session;
    }
}
