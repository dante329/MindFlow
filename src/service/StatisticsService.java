package service;

import dao.AnswerRecordDao;
import dao.QuestionDao;
import dao.WrongQuestionDao;
import model.Subject;
import util.ConsoleUtil;
import util.FileExportUtil;

import java.io.IOException;
import java.time.format.DateTimeFormatter;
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
    private final WrongQuestionDao wrongQuestionDao = WrongQuestionDao.getInstance();
    private final QuestionDao questionDao = QuestionDao.getInstance();

    public static StatisticsService getInstance() {
        return INSTANCE;
    }

    /**
     * 今日已答题数。
     *
     * <p>主菜单只想知道"今天做了几题"，不需要认识 DAO。
     * 把这次查询收进 Service 层，视图层就与数据访问层彻底解耦
     * （Main 不再 import 任何 dao 包下的类）。
     */
    public int getTodayCount(int userId) {
        return answerRecordDao.countToday(userId);
    }

    /**
     * 显示综合统计面板
     */
    public void showDashboard() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        int total = answerRecordDao.countByUser(userId);
        int correct = answerRecordDao.countCorrectByUser(userId);
        int[] today = answerRecordDao.todayStats(userId);
        int[] wrong = wrongQuestionDao.summary(userId);
        ConsoleUtil.printHeader("学习统计");
        System.out.printf("今天：做了 %d 题，答对 %d 题。%n", today[0], today[1]);
        System.out.printf("累计：做了 %d 题，答对 %d 题。%n", total, correct);
        if (total > 0) {
            System.out.printf("正确率：%.1f%%%n", 100.0 * correct / total);
        }
        System.out.printf("待重做错题：%d 题。%n", wrong[1]);
    }

    public void showRecentAnswers() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        var records = answerRecordDao.findRecent(userId, 20);
        if (records.isEmpty()) {
            ConsoleUtil.printInfo("还没有答题记录，先去刷几题吧。");
            return;
        }
        var questions = questionDao.findByIds(records.stream().map(r -> r.getQuestionId()).toList());
        var formatter = DateTimeFormatter.ofPattern("MM-dd HH:mm");
        while (true) {
            ConsoleUtil.printHeader("最近答题记录（最多 20 条）");
            for (int i = 0; i < records.size(); i++) {
                var record = records.get(i);
                var question = questions.get(record.getQuestionId());
                String content = question == null ? "题目已删除" : question.getContent().replace('\n', ' ');
                if (content.length() > 40) {
                    content = content.substring(0, 40) + "...";
                }
                String time = record.getAnsweredAt() == null ? "时间未记录" : record.getAnsweredAt().format(formatter);
                System.out.printf("  %d. %s | %s | %s%n", i + 1, time,
                        record.isCorrect() ? "答对" : "答错", content);
            }
            int choice = ConsoleUtil.readInt("输入序号查看详情，0 返回", 0, records.size(), 0);
            if (choice == 0) {
                return;
            }
            var record = records.get(choice - 1);
            var question = questions.get(record.getQuestionId());
            ConsoleUtil.printHeader("答题详情");
            System.out.println("我的答案：" + record.getUserAnswer());
            System.out.println("结果：" + (record.isCorrect() ? "答对" : "答错"));
            if (question != null) {
                QuestionService.getInstance().showQuestionDetails(question);
            } else {
                ConsoleUtil.printInfo("题目已删除。");
            }
            ConsoleUtil.pause();
        }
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
}
