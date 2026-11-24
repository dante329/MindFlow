package dao;

import model.WrongQuestion;
import util.TimestampUtil;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 错题本数据访问对象
 */
public class WrongQuestionDao extends BaseDao<WrongQuestion> {

    private static final WrongQuestionDao INSTANCE = new WrongQuestionDao();

    public static WrongQuestionDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<WrongQuestion> ROW_MAPPER = this::mapRow;

    /**
     * 添加或更新错题（已存在则 wrong_count + 1、掌握度清零）。
     *
     * <p>使用 SQLite 原生 UPSERT（{@code ON CONFLICT ... DO UPDATE}）一条语句完成，
     * 取代旧实现「先 SELECT 再 INSERT/UPDATE」的写法，消除并发下的 TOCTOU 竞态
     * （旧写法在两个线程同时答错同一题时会因 UNIQUE 约束直接抛异常）。
     */
    public void addOrUpdate(int userId, int questionId) {
        String sql = """
                INSERT INTO wrong_questions (user_id, question_id, wrong_count, mastery_level, last_wrong_at)
                VALUES (?, ?, 1, 0, datetime('now', 'localtime'))
                ON CONFLICT(user_id, question_id) DO UPDATE SET
                    wrong_count = wrong_count + 1,
                    mastery_level = 0,
                    resolved_at = NULL,
                    last_wrong_at = datetime('now', 'localtime')
                """;
        update(sql, userId, questionId);
    }

    /**
     * 答对时提升掌握程度；达到 3 级时标记为已掌握
     */
    public void improveMastery(int userId, int questionId) {
        String sql = """
                UPDATE wrong_questions
                SET mastery_level = MIN(mastery_level + 1, 3),
                    resolved_at = CASE WHEN mastery_level + 1 >= 3
                                       THEN datetime('now', 'localtime')
                                       ELSE resolved_at END
                WHERE user_id = ? AND question_id = ? AND mastery_level < 3
                """;
        update(sql, userId, questionId);
    }

    /**
     * 查询用户的所有错题
     */
    public List<WrongQuestion> findByUserId(int userId) {
        String sql = "SELECT * FROM wrong_questions WHERE user_id = ? ORDER BY mastery_level ASC, wrong_count DESC";
        return queryList(sql, ROW_MAPPER, userId);
    }

    /**
     * 查询未掌握的错题
     */
    public List<WrongQuestion> findUnresolved(int userId) {
        String sql = "SELECT * FROM wrong_questions WHERE user_id = ? AND mastery_level < 3 ORDER BY wrong_count DESC";
        return queryList(sql, ROW_MAPPER, userId);
    }

    /**
     * 分页查询未掌握的错题（错题重做模式使用，避免一次拉全表）
     */
    public List<WrongQuestion> findUnresolved(int userId, int limit) {
        String sql = "SELECT * FROM wrong_questions WHERE user_id = ? AND mastery_level < 3 "
                + "ORDER BY wrong_count DESC, last_wrong_at DESC LIMIT ?";
        return queryList(sql, ROW_MAPPER, userId, limit);
    }

    /**
     * 一次性取回「错题总数 / 未掌握数」，替代两次独立查询
     *
     * @return int[2]{总数, 未掌握数}
     */
    public int[] summary(int userId) {
        String sql = "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN mastery_level < 3 THEN 1 ELSE 0 END), 0) AS unresolved "
                + "FROM wrong_questions WHERE user_id = ?";
        List<int[]> rows = queryForList(sql, rs -> new int[]{rs.getInt("total"), rs.getInt("unresolved")}, userId);
        return rows.isEmpty() ? new int[]{0, 0} : rows.get(0);
    }

    /**
     * 统计错题数量
     */
    public int countByUser(int userId) {
        String sql = "SELECT COUNT(*) FROM wrong_questions WHERE user_id = ?";
        return queryCount(sql, userId);
    }

    public int countUnresolved(int userId) {
        String sql = "SELECT COUNT(*) FROM wrong_questions WHERE user_id = ? AND mastery_level < 3";
        return queryCount(sql, userId);
    }

    /**
     * 删除错题记录
     */
    public int delete(int wqId) {
        String sql = "DELETE FROM wrong_questions WHERE wq_id = ?";
        return update(sql, wqId);
    }

    /**
     * 按用户 + 题目删除错题记录（题目被删除时清理残留）
     */
    public int deleteByUserAndQuestion(int userId, int questionId) {
        String sql = "DELETE FROM wrong_questions WHERE user_id = ? AND question_id = ?";
        return update(sql, userId, questionId);
    }

    private WrongQuestion mapRow(ResultSet rs) throws SQLException {
        WrongQuestion wq = new WrongQuestion();
        wq.setWqId(rs.getInt("wq_id"));
        wq.setUserId(rs.getInt("user_id"));
        wq.setQuestionId(rs.getInt("question_id"));
        wq.setWrongCount(rs.getInt("wrong_count"));
        wq.setMasteryLevel(rs.getInt("mastery_level"));

        LocalDateTime lastWrongAt = TimestampUtil.parseDateTime(rs.getString("last_wrong_at"));
        if (lastWrongAt != null) {
            wq.setLastWrongAt(lastWrongAt);
        }
        LocalDateTime resolvedAt = TimestampUtil.parseDateTime(rs.getString("resolved_at"));
        if (resolvedAt != null) {
            wq.setResolvedAt(resolvedAt);
        }
        return wq;
    }
}
