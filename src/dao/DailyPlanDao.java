package dao;

import model.DailyPlan;
import util.TimestampUtil;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * 每日计划数据访问对象
 */
public class DailyPlanDao extends BaseDao<DailyPlan> {

    private static final DailyPlanDao INSTANCE = new DailyPlanDao();

    /** 连续打卡回溯上限（天） */
    private static final int STREAK_LOOKBACK_DAYS = 400;

    public static DailyPlanDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<DailyPlan> ROW_MAPPER = this::mapRow;

    /**
     * 插入计划
     */
    public int insert(DailyPlan plan) {
        String sql = "INSERT INTO daily_plans (user_id, plan_date, subject_id, target_count, note) VALUES (?, ?, ?, ?, ?)";
        return insertAndReturnKey(sql,
                plan.getUserId(),
                plan.getPlanDate().toString(),
                plan.getSubjectId(),
                plan.getTargetCount(),
                plan.getNote());
    }

    /**
     * 查询某天的计划
     */
    public List<DailyPlan> findByDate(int userId, LocalDate date) {
        String sql = "SELECT * FROM daily_plans WHERE user_id = ? AND plan_date = ? ORDER BY created_at, plan_id";
        return queryList(sql, ROW_MAPPER, userId, date.toString());
    }

    /**
     * 查询今天的计划
     */
    public List<DailyPlan> findToday(int userId) {
        return findByDate(userId, LocalDate.now());
    }

    /**
     * 更新实际完成数
     */
    public void updateActualCount(int planId, int actualCount) {
        String sql = "UPDATE daily_plans SET actual_count = ?, is_completed = CASE WHEN ? >= target_count THEN 1 ELSE 0 END WHERE plan_id = ?";
        update(sql, actualCount, actualCount, planId);
    }

    public void updateTarget(int planId, int target, int actual) {
        String sql = "UPDATE daily_plans SET target_count = ?, actual_count = ?, is_completed = ? WHERE plan_id = ?";
        update(sql, target, actual, actual >= target ? 1 : 0, planId);
    }

    /**
     * 按增量累加实际完成数（避免「读出旧值 + 写回」在并发下互相覆盖）
     */
    public void increaseActualCount(int planId, int delta) {
        String sql = "UPDATE daily_plans SET actual_count = actual_count + ?, "
                + "is_completed = CASE WHEN actual_count + ? >= target_count THEN 1 ELSE 0 END "
                + "WHERE plan_id = ?";
        update(sql, delta, delta, planId);
    }

    /**
     * 更新学习时长
     */
    public void addStudyMinutes(int planId, int minutes) {
        String sql = "UPDATE daily_plans SET study_minutes = study_minutes + ? WHERE plan_id = ?";
        update(sql, minutes, planId);
    }

    /**
     * 查询最近 N 天的计划
     */
    public List<DailyPlan> findRecent(int userId, int days) {
        String sql = "SELECT * FROM daily_plans WHERE user_id = ? AND plan_date >= date('now', 'localtime', '-' || ? || ' days') ORDER BY plan_date DESC";
        return queryList(sql, ROW_MAPPER, userId, Math.max(0, days - 1));
    }

    /**
     * 统计<b>连续打卡天数</b>（真正的连续，而不是「近30天完成总天数」）。
     *
     * <p>旧实现虽然写了递归 CTE，但实际执行的是
     * {@code COUNT(DISTINCT plan_date) ... >= -30 days}，语义是「近30天完成过计划的天数」，
     * 与「连续打卡」不符（中间断几天也照算）。
     *
     * <p>现实现：一次取出最近 {@value #STREAK_LOOKBACK_DAYS} 天内所有已完成日期，
     * 在内存中从今天（今天还没完成时从昨天）向前逐日回溯，遇到断档即停止。
     * 只有 1 次 SQL、O(n) 内存计算，避免了递归 CTE 在 SQLite 上的兼容性与性能问题。
     */
    public int countStreak(int userId) {
        Set<LocalDate> doneDates = findCompletedDates(userId);
        if (doneDates.isEmpty()) {
            return 0;
        }

        LocalDate cursor = LocalDate.now();
        // 今天还没打卡不应把连续记录清零，从昨天开始回溯
        if (!doneDates.contains(cursor)) {
            cursor = cursor.minusDays(1);
        }

        int streak = 0;
        while (doneDates.contains(cursor)) {
            streak++;
            cursor = cursor.minusDays(1);
        }
        return streak;
    }

    /**
     * 统计最近 N 天内完成计划的天数
     */
    public int countCompletedDays(int userId, int days) {
        String sql = "SELECT COUNT(DISTINCT plan_date) FROM daily_plans "
                + "WHERE user_id = ? AND is_completed = 1 AND plan_date >= date('now', 'localtime', '-' || ? || ' days')";
        return queryCount(sql, userId, days);
    }

    /**
     * 取出最近 {@value #STREAK_LOOKBACK_DAYS} 天所有已完成的计划日期
     */
    private Set<LocalDate> findCompletedDates(int userId) {
        String sql = "SELECT DISTINCT plan_date FROM daily_plans "
                + "WHERE user_id = ? AND is_completed = 1 "
                + "AND plan_date >= date('now', 'localtime', '-' || ? || ' days') "
                + "ORDER BY plan_date DESC";
        List<String> dates = queryForList(sql, rs -> rs.getString("plan_date"), userId, STREAK_LOOKBACK_DAYS);
        Set<LocalDate> result = new HashSet<>(dates.size() * 2);
        for (String text : dates) {
            LocalDate date = TimestampUtil.parseDate(text);
            if (date != null) {
                result.add(date);
            }
        }
        return result;
    }

    private DailyPlan mapRow(ResultSet rs) throws SQLException {
        DailyPlan plan = new DailyPlan();
        plan.setPlanId(rs.getInt("plan_id"));
        plan.setUserId(rs.getInt("user_id"));
        LocalDate planDate = TimestampUtil.parseDate(rs.getString("plan_date"));
        plan.setPlanDate(planDate == null ? LocalDate.now() : planDate);
        int subjectId = rs.getInt("subject_id");
        plan.setSubjectId(rs.wasNull() ? null : subjectId);
        plan.setTargetCount(rs.getInt("target_count"));
        plan.setActualCount(rs.getInt("actual_count"));
        plan.setCompleted(rs.getInt("is_completed") == 1);
        plan.setStudyMinutes(rs.getInt("study_minutes"));
        plan.setNote(rs.getString("note"));

        LocalDateTime createdAt = TimestampUtil.parseDateTime(rs.getString("created_at"));
        if (createdAt != null) {
            plan.setCreatedAt(createdAt);
        }
        return plan;
    }
}
