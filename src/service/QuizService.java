package service;

import dao.AnswerRecordDao;
import dao.QuestionDao;
import dao.StudySessionDao;
import dao.WrongQuestionDao;
import exception.BusinessException;
import model.AnswerRecord;
import model.Question;
import model.ReviewReminder;
import model.StudySession;
import model.WrongQuestion;
import strategy.GradingStrategy;
import strategy.GradingStrategyFactory;
import util.ConsoleUtil;
import util.DbUtil;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 答题引擎业务服务
 *
 * <p>核心功能：随机抽题、判分、记录答题、更新错题本、维护艾宾浩斯复习排期、
 * 记录学习会话（用于时长统计）、更新当日计划进度。
 *
 * <p>本轮修复要点：
 * <ul>
 *   <li><b>事务化</b>：单题的「答题记录 + 错题本 + 复习排期」以及整轮的
 *       「学习会话 + 计划进度」均包裹在数据库事务中，杜绝中途异常造成的数据不一致；</li>
 *   <li><b>消除 N+1</b>：错题重做模式改用 {@link QuestionDao#findByIds(java.util.Collection)}
 *       批量取题，不再在 stream 中逐条 {@code findById}；</li>
 *   <li><b>错题重做随机化 + 限量下推</b>：由数据库 {@code LIMIT} 取最近错得最多的 N 题，
 *       而不是把整张错题表读进内存再 {@code limit}；</li>
 *   <li><b>新增复习模式</b>：{@link #startReview(int)} 拉取到期提醒，答对推进阶段、
 *       答错重置阶段，真正实现遗忘曲线闭环；</li>
 *   <li><b>学习会话落地</b>：旧代码从未写入 study_sessions，导致统计面板「今日时长」恒为 0，
 *       现在每轮练习都会记录会话与时长。</li>
 * </ul>
 */
public class QuizService {

    private static final QuizService INSTANCE = new QuizService();

    private final QuestionDao questionDao = QuestionDao.getInstance();
    private final AnswerRecordDao answerRecordDao = AnswerRecordDao.getInstance();
    private final WrongQuestionDao wrongQuestionDao = WrongQuestionDao.getInstance();
    private final StudySessionDao studySessionDao = StudySessionDao.getInstance();
    private final ReviewService reviewService = ReviewService.getInstance();

    public static QuizService getInstance() {
        return INSTANCE;
    }

    /**
     * 一道待作答题目；dueReminder 非空表示这是「到期复习」题
     */
    private record QuizItem(Question question, ReviewReminder dueReminder) {
    }

    /**
     * 开始一轮练习
     *
     * @param subjectId 科目 ID
     * @param count     题目数量
     * @param mode      练习模式: "random" / "wrong" / "by_type"
     */
    public void startQuiz(int subjectId, int count, String mode) {
        List<QuizItem> items;
        String title;

        switch (mode) {
            case "wrong" -> {
                items = loadWrongItems(count);
                if (items.isEmpty()) {
                    ConsoleUtil.printSuccess("太棒了！没有未掌握的错题 🎉");
                    return;
                }
                title = "错题重做 (" + items.size() + " 题)";
            }
            case "by_type" -> {
                String[] types = {"选择题", "判断题", "填空题"};
                int typeChoice = ConsoleUtil.selectFromMenuWithBack(types);
                if (typeChoice == 0) {
                    ConsoleUtil.printInfo("已取消练习");
                    return;
                }
                String typeCode = switch (typeChoice) {
                    case 1 -> "CHOICE";
                    case 2 -> "TRUE_FALSE";
                    default -> "FILL_BLANK";
                };
                items = questionDao.findRandomByType(subjectId, typeCode, count).stream()
                        .map(q -> new QuizItem(q, null))
                        .toList();
                title = types[typeChoice - 1] + "练习 (" + items.size() + " 题)";
            }
            default -> {
                items = questionDao.findRandom(subjectId, count).stream()
                        .map(q -> new QuizItem(q, null))
                        .toList();
                title = "随机练习 (" + items.size() + " 题)";
            }
        }

        if (items.isEmpty()) {
            ConsoleUtil.printWarning("没有足够的题目，请先添加题目");
            return;
        }

        runQuiz(items, title, subjectId);
    }

    /**
     * 艾宾浩斯复习模式：只做「到期该复习」的题。
     *
     * <p>答对 → 当前阶段标记完成并自动排入下一阶段（1/2/4/7/15/30/90 天）；
     * 答错 → 阶段重置为 1，次日重新复习。
     *
     * @param count 本次最多复习多少题
     * @return 实际复习的题数
     */
    public int startReview(int count) {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        List<ReviewReminder> due = reviewService.findDue(userId, count);
        if (due.isEmpty()) {
            ConsoleUtil.printSuccess("当前没有到期的复习任务 🎉");
            return 0;
        }

        // 批量取题，避免逐条 findById 的 N+1 查询
        List<Integer> questionIds = due.stream().map(ReviewReminder::getQuestionId).toList();
        Map<Integer, Question> questionMap = questionDao.findByIds(questionIds);

        List<QuizItem> items = new ArrayList<>(due.size());
        for (ReviewReminder reminder : due) {
            Question q = questionMap.get(reminder.getQuestionId());
            if (q != null) {
                items.add(new QuizItem(q, reminder));
            }
        }
        if (items.isEmpty()) {
            ConsoleUtil.printWarning("到期提醒对应的题目已被删除，已自动清理");
            due.forEach(r -> reviewService.completeReview(r, true));
            return 0;
        }

        runQuiz(items, "艾宾浩斯复习 (" + items.size() + " 题)", null);
        return items.size();
    }

    // ==================== 内部实现 ====================

    /**
     * 错题重做：数据库侧限量取「错得最多 / 最近错」的 N 题，再批量取题目详情
     */
    private List<QuizItem> loadWrongItems(int count) {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        List<WrongQuestion> wrongs = wrongQuestionDao.findUnresolved(userId, count);
        if (wrongs.isEmpty()) {
            return List.of();
        }
        List<Integer> ids = wrongs.stream().map(WrongQuestion::getQuestionId).toList();
        Map<Integer, Question> questionMap = questionDao.findByIds(ids);

        List<QuizItem> items = new ArrayList<>(ids.size());
        for (Integer id : ids) {
            Question q = questionMap.get(id);
            if (q != null) {
                items.add(new QuizItem(q, null));
            }
        }
        return items;
    }

    /**
     * 逐题作答的主循环
     */
    private void runQuiz(List<QuizItem> items, String title, Integer subjectId) {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        ConsoleUtil.printHeader(title);

        // 学习会话：记录本轮时长，供统计面板「今日时长」使用
        StudySession session = new StudySession(userId, subjectId);
        int sessionId = studySessionDao.insert(session);

        int correctCount = 0;
        long totalTime = 0;
        long quizStart = System.currentTimeMillis();

        for (int i = 0; i < items.size(); i++) {
            QuizItem item = items.get(i);
            Question q = item.question();

            System.out.println();
            ConsoleUtil.printSeparator();
            if (item.dueReminder() != null) {
                System.out.printf("%n  复习 %d/%d（第 %d 轮）%n%n",
                        i + 1, items.size(), item.dueReminder().getReviewStage());
            } else {
                System.out.printf("%n  第 %d/%d 题%n%n", i + 1, items.size());
            }
            System.out.println(q.formatDisplay());
            System.out.println();

            // 输入流已结束（管道跑完 / Ctrl+D）：停止本轮练习，避免空转刷完剩余题目
            if (ConsoleUtil.isInputExhausted()) {
                ConsoleUtil.printWarning("输入已结束，提前结束本轮练习");
                break;
            }

            // 计时
            long startTime = System.currentTimeMillis();
            String userAnswer = ConsoleUtil.readLine("你的答案");
            long elapsed = System.currentTimeMillis() - startTime;

            // 判分（策略模式）
            GradingStrategy strategy = GradingStrategyFactory.getStrategy(q.getTypeCode());
            boolean isCorrect = strategy.grade(q, userAnswer);

            if (isCorrect) {
                correctCount++;
                ConsoleUtil.printSuccess("回答正确！ ✓ (" + String.format("%.1f", elapsed / 1000.0) + "秒)");
            } else {
                ConsoleUtil.printError("回答错误 ✗ (" + String.format("%.1f", elapsed / 1000.0) + "秒)");
                System.out.println(strategy.getCorrectAnswerDisplay(q));
            }

            if (q.getExplanation() != null && !q.getExplanation().isEmpty()) {
                ConsoleUtil.printInfo("解析: " + q.getExplanation());
            }

            // 单题落库：一个事务内完成「答题记录 + 错题本 + 复习排期」
            persistAnswer(userId, q, userAnswer, isCorrect, elapsed, item.dueReminder());
            totalTime += elapsed;
        }

        // 收尾：结束会话 + 更新计划进度（同一事务）
        long durationMs = System.currentTimeMillis() - quizStart;
        int answered = items.size();
        DbUtil.getInstance().executeInTransaction(conn -> {
            studySessionDao.endSession(sessionId, durationMs, answered);
            updateDailyPlanProgress(userId, answered);
            return null;
        });

        // 本轮统计
        ConsoleUtil.printSeparator();
        ConsoleUtil.printHeader("本轮统计");
        double accuracy = answered == 0 ? 0 : (correctCount * 100.0 / answered);
        System.out.printf("  总题数: %d%n", answered);
        System.out.printf("  正确数: %d%n", correctCount);
        System.out.printf("  正确率: %.1f%%%n", accuracy);
        System.out.printf("  总用时: %.1f 秒%n", durationMs / 1000.0);
        System.out.printf("  平均每题: %.1f 秒%n", answered == 0 ? 0 : totalTime / 1000.0 / answered);
    }

    /**
     * 单题作答结果落库（事务）
     */
    private void persistAnswer(int userId, Question q, String userAnswer,
                               boolean isCorrect, long elapsedMs, ReviewReminder dueReminder) {
        AnswerRecord record = new AnswerRecord(userId, q.getQuestionId(),
                userAnswer == null ? "" : userAnswer, isCorrect, elapsedMs);

        DbUtil.getInstance().executeInTransaction(conn -> {
            answerRecordDao.insert(record);
            if (isCorrect) {
                wrongQuestionDao.improveMastery(userId, q.getQuestionId());
            } else {
                wrongQuestionDao.addOrUpdate(userId, q.getQuestionId());
            }
            if (dueReminder != null) {
                reviewService.completeReview(dueReminder, isCorrect);
            } else {
                reviewService.scheduleAfterPractice(userId, q.getQuestionId(), isCorrect);
            }
            return null;
        });
    }

    /**
     * 更新今日计划的实际完成数（增量累加，避免读改写互相覆盖）
     */
    private void updateDailyPlanProgress(int userId, int count) {
        var plans = dao.DailyPlanDao.getInstance().findToday(userId);
        if (plans.isEmpty()) {
            return;
        }
        // 只把增量记到当天的第一个计划上，避免同一批答题被多个计划重复计数
        dao.DailyPlanDao.getInstance().increaseActualCount(plans.get(0).getPlanId(), count);
    }

    /**
     * 查看某题详情
     */
    public void showQuestionDetail(int questionId) {
        Question q = questionDao.findById(questionId);
        if (q == null) {
            throw new BusinessException("题目不存在");
        }
        ConsoleUtil.printHeader("题目详情");
        System.out.println(q.formatDisplay());
        System.out.println();
        System.out.println("  答案: " + q.getAnswer());
        if (q.getExplanation() != null) {
            System.out.println("  解析: " + q.getExplanation());
        }
    }
}
