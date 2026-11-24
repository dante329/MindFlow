package service;

import dao.ReviewReminderDao;
import model.ReviewReminder;
import util.DbUtil;
import util.LogUtil;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;

/**
 * 复习提醒业务服务（艾宾浩斯遗忘曲线）
 *
 * <p>旧实现只会在每次答题后插入一条 {@code review_stage = 1} 的提醒，
 * {@code markReviewed()} 也只是把 {@code is_reviewed} 置 1，<b>从不推进到第 2~7 阶段</b>，
 * 导致「1/2/4/7/15/30/90 天」的遗忘曲线模型形同虚设，同时提醒表被重复数据撑爆。
 *
 * <p>本服务补齐完整闭环：
 * <ol>
 *   <li>练习后按题目状态<b>幂等</b>建立第 1 阶段提醒（同一题目最多一条待复习记录）；</li>
 *   <li>复习时答对 → 标记已复习并自动排入下一阶段（间隔按曲线递增）；</li>
 *   <li>复习时答错 → 阶段重置为 1，次日重新复习；</li>
 *   <li>第 7 阶段完成 → 记忆周期结束，不再排期；</li>
 *   <li>上述多步写操作统一包裹在数据库事务中，保证原子性。</li>
 * </ol>
 */
public class ReviewService {

    private static final ReviewService INSTANCE = new ReviewService();

    private final ReviewReminderDao reminderDao = ReviewReminderDao.getInstance();

    public static ReviewService getInstance() {
        return INSTANCE;
    }

    // ==================== 查询 ====================

    /** 到期（含逾期）待复习数量 */
    public int countDue(int userId) {
        return reminderDao.countDue(userId);
    }

    /** 到期提醒列表（限制条数） */
    public List<ReviewReminder> findDue(int userId, int limit) {
        return reminderDao.findDueToday(userId, limit);
    }

    /** 全部待复习数量（含未来到期） */
    public int countPending(int userId) {
        return reminderDao.countPending(userId);
    }

    // ==================== 排期 ====================

    /**
     * 练习作答后排期（幂等）。
     *
     * @param correct 本次是否答对
     */
    public void scheduleAfterPractice(int userId, int questionId, boolean correct) {
        DbUtil.getInstance().executeInTransaction(conn -> {
            ReviewReminder pending = reminderDao.findPending(userId, questionId);
            if (pending == null) {
                // 无论对错都排入第 1 阶段复习（次日），与原有产品行为一致
                reminderDao.insertPendingIfAbsent(
                        new ReviewReminder(userId, questionId, dateAfterDays(1), 1));
            } else if (!correct) {
                // 再次答错：阶段归零，从第 1 阶段重新开始
                reminderDao.resetPendingByUserAndQuestion(userId, questionId, 1, dateAfterDays(1));
            }
            // 答对且已有待复习提醒：保持原阶段，等到期复习时再推进
            return null;
        });
    }

    /**
     * 复习完成后推进艾宾浩斯阶段。
     *
     * @param reminder 本次复习对应的到期提醒
     * @param correct  复习时是否答对
     * @return 新排入的提醒；若已完成全部阶段或答错重置，返回 null
     */
    public ReviewReminder completeReview(ReviewReminder reminder, boolean correct) {
        if (reminder == null) {
            return null;
        }
        return DbUtil.getInstance().executeInTransaction(conn -> {
            if (!correct) {
                // 答错 → 回到第 1 阶段，次日再来
                reminderDao.resetToStage(reminder.getReminderId(), 1, dateAfterDays(1));
                LogUtil.debug("复习答错，题目 {} 重置到第1阶段", reminder.getQuestionId());
                return null;
            }

            reminderDao.markReviewed(reminder.getReminderId());

            int nextStage = reminder.getReviewStage() + 1;
            if (nextStage > ReviewReminder.MAX_STAGE) {
                LogUtil.debug("题目 {} 已完成全部 {} 轮复习", reminder.getQuestionId(), ReviewReminder.MAX_STAGE);
                return null;
            }

            ReviewReminder next = new ReviewReminder(
                    reminder.getUserId(),
                    reminder.getQuestionId(),
                    dateAfterDays(ReviewReminder.getIntervalDays(nextStage)),
                    nextStage);
            reminderDao.insertPendingIfAbsent(next);
            LogUtil.debug("题目 {} 进入第 {} 轮复习，日期 {}",
                    next.getQuestionId(), nextStage, next.getReviewDate());

            // 必须回读持久化后的记录：INSERT OR IGNORE 不返回自增主键，
            // 直接返回内存对象会带着 reminderId = 0，导致后续
            // markReviewed / resetToStage 匹配不到任何行（复习闭环断掉）
            return reminderDao.findPending(reminder.getUserId(), reminder.getQuestionId());
        });
    }

    /**
     * 清理历史已复习记录（仅保留最近 keepRecent 条），防止提醒表无限膨胀
     */
    public int purgeReviewed(int userId, int keepRecent) {
        return reminderDao.purgeReviewed(userId, keepRecent);
    }

    // ==================== 内部工具 ====================

    /** 距今 days 天后的日期（yyyy-MM-dd，与 review_date 存储格式一致） */
    static String dateAfterDays(int days) {
        return LocalDate.now().plusDays(days).format(DateTimeFormatter.ISO_LOCAL_DATE);
    }
}
