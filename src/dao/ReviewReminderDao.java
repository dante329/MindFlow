package dao;

import model.ReviewReminder;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;

/**
 * 复习提醒数据访问对象（艾宾浩斯遗忘曲线）
 */
public class ReviewReminderDao extends BaseDao<ReviewReminder> {

    private static final ReviewReminderDao INSTANCE = new ReviewReminderDao();

    public static ReviewReminderDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<ReviewReminder> ROW_MAPPER = this::mapRow;

    /**
     * 插入复习提醒
     */
    public int insert(ReviewReminder reminder) {
        String sql = "INSERT INTO review_reminders (user_id, question_id, review_date, review_stage) VALUES (?, ?, ?, ?)";
        return insertAndReturnKey(sql,
                reminder.getUserId(),
                reminder.getQuestionId(),
                reminder.getReviewDate(),
                reminder.getReviewStage());
    }

    /**
     * 幂等插入「待复习」提醒：若该用户该题已有未复习的提醒则忽略。
     *
     * <p>依赖 v2 迁移创建的部分唯一索引
     * {@code uk_review_pending ON review_reminders(user_id, question_id) WHERE is_reviewed = 0}，
     * 从数据库层面杜绝旧实现「每答一题就无脑 INSERT 一条 stage=1」造成的提醒表爆炸。
     *
     * @return 实际插入的行数（0 表示已存在待复习提醒）
     */
    public int insertPendingIfAbsent(ReviewReminder reminder) {
        String sql = "INSERT OR IGNORE INTO review_reminders (user_id, question_id, review_date, review_stage, is_reviewed) "
                + "VALUES (?, ?, ?, ?, 0)";
        return update(sql,
                reminder.getUserId(),
                reminder.getQuestionId(),
                reminder.getReviewDate(),
                reminder.getReviewStage());
    }

    /**
     * 查询某题当前待复习的提醒（可能为 null）
     */
    public ReviewReminder findPending(int userId, int questionId) {
        String sql = "SELECT * FROM review_reminders WHERE user_id = ? AND question_id = ? AND is_reviewed = 0 "
                + "ORDER BY review_date LIMIT 1";
        return queryOne(sql, ROW_MAPPER, userId, questionId);
    }

    /**
     * 把待复习提醒重置到第 1 阶段并顺延复习日期（复习时又答错的场景）
     */
    public int resetToStage(int reminderId, int stage, String reviewDate) {
        String sql = "UPDATE review_reminders SET review_stage = ?, review_date = ?, is_reviewed = 0 WHERE reminder_id = ?";
        return update(sql, stage, reviewDate, reminderId);
    }

    /**
     * 按用户 + 题目把待复习提醒重置到指定阶段（练习中再次答错时使用）
     */
    public int resetPendingByUserAndQuestion(int userId, int questionId, int stage, String reviewDate) {
        String sql = "UPDATE review_reminders SET review_stage = ?, review_date = ?, is_reviewed = 0 "
                + "WHERE user_id = ? AND question_id = ? AND is_reviewed = 0";
        return update(sql, stage, reviewDate, userId, questionId);
    }

    /**
     * 查询今天（含逾期）到期的复习提醒
     */
    public List<ReviewReminder> findDueToday(int userId) {
        String sql = "SELECT * FROM review_reminders WHERE user_id = ? AND review_date <= date('now', 'localtime') AND is_reviewed = 0 ORDER BY review_date";
        return queryList(sql, ROW_MAPPER, userId);
    }

    /**
     * 查询到期提醒（限制条数）
     */
    public List<ReviewReminder> findDueToday(int userId, int limit) {
        String sql = "SELECT * FROM review_reminders WHERE user_id = ? AND review_date <= date('now', 'localtime') AND is_reviewed = 0 ORDER BY review_date LIMIT ?";
        return queryList(sql, ROW_MAPPER, userId, limit);
    }

    /**
     * 标记为已复习
     */
    public void markReviewed(int reminderId) {
        String sql = "UPDATE review_reminders SET is_reviewed = 1 WHERE reminder_id = ?";
        update(sql, reminderId);
    }

    /**
     * 统计待复习数量
     */
    public int countDue(int userId) {
        String sql = "SELECT COUNT(*) FROM review_reminders WHERE user_id = ? AND review_date <= date('now', 'localtime') AND is_reviewed = 0";
        return queryCount(sql, userId);
    }

    /**
     * 统计全部未复习数量（含未来到期）
     */
    public int countPending(int userId) {
        String sql = "SELECT COUNT(*) FROM review_reminders WHERE user_id = ? AND is_reviewed = 0";
        return queryCount(sql, userId);
    }

    /**
     * 清理已复习的历史提醒（保留最近 N 条之外），防止表无限膨胀
     *
     * @return 删除的行数
     */
    public int purgeReviewed(int userId, int keepRecent) {
        String sql = "DELETE FROM review_reminders WHERE user_id = ? AND is_reviewed = 1 AND reminder_id NOT IN ("
                + "SELECT reminder_id FROM review_reminders WHERE user_id = ? AND is_reviewed = 1 "
                + "ORDER BY reminder_id DESC LIMIT ?)";
        return update(sql, userId, userId, keepRecent);
    }

    /**
     * 题目被删除时清理其提醒记录
     */
    public int deleteByQuestion(int questionId) {
        String sql = "DELETE FROM review_reminders WHERE question_id = ?";
        return update(sql, questionId);
    }

    private ReviewReminder mapRow(ResultSet rs) throws SQLException {
        ReviewReminder r = new ReviewReminder();
        r.setReminderId(rs.getInt("reminder_id"));
        r.setUserId(rs.getInt("user_id"));
        r.setQuestionId(rs.getInt("question_id"));
        r.setReviewDate(rs.getString("review_date"));
        r.setReviewStage(rs.getInt("review_stage"));
        r.setReviewed(rs.getInt("is_reviewed") == 1);
        return r;
    }
}
