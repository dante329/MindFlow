package service;

import dao.AnswerRecordDao;
import dao.DailyPlanDao;
import dao.QuestionDao;
import dao.StudySessionDao;
import dao.WrongQuestionDao;
import model.Subject;
import util.ConsoleUtil;
import util.FileExportUtil;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 学习统计业务服务
 * 提供各科正确率、学习时长、连续打卡等统计数据
 *
 * <p>修复要点：
 * <ul>
 *   <li>各科正确率由「每科 2 次 COUNT」的 N+1 查询改为 1 次 GROUP BY 批量统计；</li>
 *   <li>题目总数同样批量统计；</li>
 *   <li>「近30天完成天数」与「连续打卡天数」是两个不同指标，旧代码把后者的方法名
 *       用成了前者的语义，现在分别展示。</li>
 * </ul>
 */
public class StatisticsService {

    private static final StatisticsService INSTANCE = new StatisticsService();
    private final AnswerRecordDao answerRecordDao = AnswerRecordDao.getInstance();
    private final StudySessionDao sessionDao = StudySessionDao.getInstance();
    private final WrongQuestionDao wrongQuestionDao = WrongQuestionDao.getInstance();
    private final DailyPlanDao planDao = DailyPlanDao.getInstance();
    private final QuestionDao questionDao = QuestionDao.getInstance();

    public static StatisticsService getInstance() {
        return INSTANCE;
    }

    /**
     * 显示综合统计面板
     */
    public void showDashboard() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();

        ConsoleUtil.printHeader("学习统计面板");

        // 总体数据
        int totalAnswered = answerRecordDao.countByUser(userId);
        int totalCorrect = answerRecordDao.countCorrectByUser(userId);
        double overallAccuracy = totalAnswered > 0 ? (totalCorrect * 100.0 / totalAnswered) : 0;

        System.out.println("  ┌─── 总体数据 ───┐");
        System.out.printf("  │ 总答题数:  %5d  │%n", totalAnswered);
        System.out.printf("  │ 总正确数:  %5d  │%n", totalCorrect);
        System.out.printf("  │ 总正确率:  %5.1f%% │%n", overallAccuracy);
        System.out.println("  └─────────────────┘");
        System.out.println();

        // 今日数据
        int[] todayStats = answerRecordDao.todayStats(userId); // 1 次查询取回答题数与正确数
        long todayMinutes = sessionDao.sumTodayDuration(userId) / 60000;

        System.out.println("  ┌─── 今日数据 ───");
        System.out.printf("  │ 今日答题:  %5d  │%n", todayStats[0]);
        System.out.printf("  │ 今日正确:  %5d  │%n", todayStats[1]);
        System.out.printf("  │ 今日时长:  %5d分 │%n", todayMinutes);
        System.out.println("  └─────────────────┘");
        System.out.println();

        // 各科数据（批量统计，消除 N+1）
        List<Subject> subjects = SubjectService.getInstance().getMySubjects();
        if (!subjects.isEmpty()) {
            List<Integer> subjectIds = subjects.stream().map(Subject::getSubjectId).toList();
            Map<Integer, int[]> stats = answerRecordDao.statsBySubjects(userId, subjectIds);
            Map<Integer, Integer> questionCounts = questionDao.countBySubjects(subjectIds);

            System.out.println("  ┌─── 各科正确率 ───┐");
            for (Subject s : subjects) {
                int[] stat = stats.getOrDefault(s.getSubjectId(), new int[]{0, 0});
                int sTotal = stat[0];
                int sCorrect = stat[1];
                double sAcc = sTotal > 0 ? (sCorrect * 100.0 / sTotal) : 0;
                String bar = renderBar(sAcc, 20);
                System.out.printf("  │ %-6s %5.1f%% %s │ 题库%d题%n",
                        s.getName(), sAcc, bar, questionCounts.getOrDefault(s.getSubjectId(), 0));
            }
            System.out.println("  └────────────────────┘");
        }

        // 错题数据
        int[] wrongSummary = wrongQuestionDao.summary(userId);
        System.out.println();
        System.out.printf("  错题: %d 题 (未掌握: %d)%n", wrongSummary[0], wrongSummary[1]);

        // 复习数据
        System.out.printf("  待复习: %d 题 (今日到期: %d)%n",
                ReviewService.getInstance().countPending(userId),
                ReviewService.getInstance().countDue(userId));

        // 打卡数据：连续 vs 近30天完成
        System.out.printf("  连续打卡: %d 天 | 近30天完成: %d 天%n",
                planDao.countStreak(userId), planDao.countCompletedDays(userId, 30));
    }

    /**
     * 导出学习报告为 CSV
     */
    public void exportReport() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();

        try {
            List<Subject> subjects = SubjectService.getInstance().getMySubjects();
            String[] headers = {"科目", "题库题数", "答题总数", "正确数", "正确率"};
            List<String[]> rows = new ArrayList<>();

            if (!subjects.isEmpty()) {
                List<Integer> subjectIds = subjects.stream().map(Subject::getSubjectId).toList();
                Map<Integer, int[]> stats = answerRecordDao.statsBySubjects(userId, subjectIds);
                Map<Integer, Integer> questionCounts = questionDao.countBySubjects(subjectIds);

                for (Subject s : subjects) {
                    int[] stat = stats.getOrDefault(s.getSubjectId(), new int[]{0, 0});
                    int total = stat[0];
                    int correct = stat[1];
                    double acc = total > 0 ? (correct * 100.0 / total) : 0;
                    rows.add(new String[]{
                            s.getName(),
                            String.valueOf(questionCounts.getOrDefault(s.getSubjectId(), 0)),
                            String.valueOf(total),
                            String.valueOf(correct),
                            String.format("%.1f%%", acc)
                    });
                }
            }

            String path = FileExportUtil.exportCsv("学习统计", headers, rows);
            ConsoleUtil.printSuccess("报告已导出到: " + path);
        } catch (IOException e) {
            ConsoleUtil.printError("导出失败: " + e.getMessage());
        }
    }

    /**
     * 渲染简易进度条
     */
    private String renderBar(double percent, int width) {
        int filled = (int) (percent / 100 * width);
        int empty = width - filled;
        return "█".repeat(Math.max(0, filled)) + "░".repeat(Math.max(0, empty));
    }
}
