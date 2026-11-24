package service;

import dao.QuestionDao;
import dao.WrongQuestionDao;
import model.Question;
import model.WrongQuestion;
import util.ConsoleUtil;

import java.util.List;
import java.util.Map;

/**
 * 错题本业务服务
 *
 * <p>修复：旧实现在遍历错题列表时对每条记录调用 {@code questionDao.findById()}，
 * 100 条错题就是 100 次独立 SQL（N+1 查询）。现改为
 * {@link QuestionDao#findByIds(java.util.Collection)} 一次批量取回。
 */
public class WrongBookService {

    private static final WrongBookService INSTANCE = new WrongBookService();
    private final WrongQuestionDao wrongQuestionDao = WrongQuestionDao.getInstance();
    private final QuestionDao questionDao = QuestionDao.getInstance();

    public static WrongBookService getInstance() {
        return INSTANCE;
    }

    /**
     * 查看所有错题
     */
    public void listWrongQuestions() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        List<WrongQuestion> wrongs = wrongQuestionDao.findByUserId(userId);

        if (wrongs.isEmpty()) {
            ConsoleUtil.printSuccess("错题本为空，继续保持！ 🎉");
            return;
        }

        Map<Integer, Question> questions = batchLoadQuestions(wrongs);

        ConsoleUtil.printHeader("我的错题本 (" + wrongs.size() + " 题)");
        int index = 0;
        for (WrongQuestion wq : wrongs) {
            Question q = questions.get(wq.getQuestionId());
            if (q == null) {
                continue; // 题目已被删除，跳过
            }
            index++;
            System.out.printf("  [%d] %s | 错%d次 | %s%n",
                    index,
                    q.getQuestionType().getDisplayName(),
                    wq.getWrongCount(),
                    wq.getMasteryDisplay());
            System.out.println("      " + truncate(q.getContent(), 50));
        }
    }

    /**
     * 查看未掌握的错题
     */
    public void listUnresolved() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        List<WrongQuestion> unresolved = wrongQuestionDao.findUnresolved(userId);
        int[] summary = wrongQuestionDao.summary(userId); // 一次查询取回总数与未掌握数
        int total = summary[0];

        ConsoleUtil.printInfo(String.format("错题总数: %d | 未掌握: %d | 已掌握: %d",
                total, unresolved.size(), total - unresolved.size()));

        if (unresolved.isEmpty()) {
            ConsoleUtil.printSuccess("所有错题都已掌握！");
            return;
        }

        Map<Integer, Question> questions = batchLoadQuestions(unresolved);
        int index = 0;
        for (WrongQuestion wq : unresolved) {
            Question q = questions.get(wq.getQuestionId());
            if (q == null) {
                continue;
            }
            index++;
            System.out.printf("  [%d] 错%d次 | %s | %s%n",
                    index, wq.getWrongCount(), wq.getMasteryDisplay(),
                    truncate(q.getContent(), 40));
        }
    }

    /**
     * 错题统计摘要
     */
    public void showSummary() {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        int[] summary = wrongQuestionDao.summary(userId);
        int total = summary[0];
        int unresolved = summary[1];

        ConsoleUtil.printHeader("错题统计");
        System.out.printf("  总错题数: %d%n", total);
        System.out.printf("  未掌握:   %d%n", unresolved);
        System.out.printf("  已掌握:   %d%n", total - unresolved);
        if (total > 0) {
            System.out.printf("  掌握率:   %.1f%%%n", (total - unresolved) * 100.0 / total);
        }
    }

    /**
     * 批量加载错题对应的题目详情（1 次 SQL 取代 N 次）
     */
    private Map<Integer, Question> batchLoadQuestions(List<WrongQuestion> wrongs) {
        List<Integer> ids = wrongs.stream().map(WrongQuestion::getQuestionId).toList();
        return questionDao.findByIds(ids);
    }

    private String truncate(String text, int maxLen) {
        if (text == null) return "";
        return text.length() > maxLen ? text.substring(0, maxLen) + "..." : text;
    }
}
