package service;

import dao.QuestionDao;
import dao.WrongQuestionDao;
import model.Question;
import model.WrongQuestion;
import util.ConsoleUtil;

import java.util.List;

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
        while (true) {
            List<WrongQuestion> wrongs = wrongQuestionDao.findByUserId(userId);
            if (wrongs.isEmpty()) {
                ConsoleUtil.printSuccess("错题本现在是空的。");
                return;
            }
            var questions = questionDao.findByIds(wrongs.stream().map(WrongQuestion::getQuestionId).toList());
            var visible = wrongs.stream().filter(w -> questions.containsKey(w.getQuestionId())).toList();
            if (visible.isEmpty()) {
                ConsoleUtil.printInfo("暂无可查看的错题。");
                return;
            }
            ConsoleUtil.printHeader("我的错题本（" + visible.size() + " 题）");
            for (int i = 0; i < visible.size(); i++) {
                WrongQuestion wrong = visible.get(i);
                Question question = questions.get(wrong.getQuestionId());
                System.out.printf("  %d. %s | 错 %d 次 | %s%n", i + 1,
                        truncate(question.getContent(), 50), wrong.getWrongCount(), wrong.getMasteryDisplay());
            }
            int choice = ConsoleUtil.readInt("输入序号查看答案和解析，0 返回", 0, visible.size(), 0);
            if (choice == 0) {
                return;
            }
            WrongQuestion wrong = visible.get(choice - 1);
            ConsoleUtil.printHeader("错题详情");
            QuestionService.getInstance().showQuestionDetails(questions.get(wrong.getQuestionId()));
            if (wrong.getMasteryLevel() < 3) {
                if (ConsoleUtil.selectFromMenuWithBack(0, "标记已掌握") == 0) {
                    return;
                }
                wrongQuestionDao.markResolved(userId, wrong.getQuestionId());
                ConsoleUtil.printSuccess("已标记为掌握，重做错题时会跳过这道题。");
            } else {
                ConsoleUtil.printInfo("这道题已掌握，答错后会重新加入待重做列表。");
                ConsoleUtil.pause();
            }
        }
    }

    private String truncate(String text, int maxLen) {
        if (text == null) return "";
        return text.length() > maxLen ? text.substring(0, maxLen) + "..." : text;
    }
}
