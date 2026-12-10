package service;

import dao.AnswerRecordDao;
import dao.DailyPlanDao;
import dao.QuestionDao;
import dao.StudySessionDao;
import dao.WrongQuestionDao;
import model.AnswerRecord;
import model.Question;
import model.StudySession;
import model.WrongQuestion;
import strategy.GradingStrategyFactory;
import util.ConsoleUtil;
import util.DbUtil;

import java.util.List;
import java.util.Objects;

public class QuizService {
    private static final QuizService INSTANCE = new QuizService();

    private final QuestionDao questions = QuestionDao.getInstance();
    private final AnswerRecordDao answers = AnswerRecordDao.getInstance();
    private final WrongQuestionDao wrongQuestions = WrongQuestionDao.getInstance();
    private final StudySessionDao sessions = StudySessionDao.getInstance();
    private final DailyPlanDao plans = DailyPlanDao.getInstance();

    public static QuizService getInstance() {
        return INSTANCE;
    }

    public void startPractice(int subjectId, int count) {
        SubjectService.getInstance().getSubject(subjectId);
        List<Question> practice = questions.findRandom(subjectId, count);
        if (practice.isEmpty()) {
            ConsoleUtil.printInfo("这个科目还没有题目。");
            return;
        }
        runQuiz(practice, "刷题", subjectId);
    }

    public void startUnansweredPractice(int subjectId, int count) {
        SubjectService.getInstance().getSubject(subjectId);
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        List<Question> practice = questions.findUnanswered(userId, subjectId, count);
        if (practice.isEmpty()) {
            ConsoleUtil.printInfo("这个科目没有未做题，可以选随机刷题再练一遍。");
            return;
        }
        runQuiz(practice, "只做未做题", subjectId);
    }

    public void startPracticeByType(int subjectId, Question.Type type, int count) {
        SubjectService.getInstance().getSubject(subjectId);
        List<Question> practice = questions.findRandomByType(subjectId, type.name(), count);
        if (practice.isEmpty()) {
            ConsoleUtil.printInfo("这个科目还没有" + type.getDisplayName() + "。");
            return;
        }
        runQuiz(practice, type.getDisplayName() + "练习", subjectId);
    }

    public void redoWrongQuestions(int count) {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        var ids = wrongQuestions.findUnresolved(userId, count).stream()
                .map(WrongQuestion::getQuestionId).toList();
        var byId = questions.findByIds(ids);
        List<Question> practice = ids.stream().map(byId::get).filter(Objects::nonNull).toList();
        if (practice.isEmpty()) {
            ConsoleUtil.printInfo("没有需要重做的错题。");
            return;
        }
        runQuiz(practice, "重做错题", null);
    }

    private void runQuiz(List<Question> practice, String title, Integer subjectId) {
        int userId = UserService.getInstance().getCurrentUser().getUserId();
        ConsoleUtil.printHeader(title);
        ConsoleUtil.printInfo("直接回车可以结束本轮。");
        ConsoleUtil.printInfo("选择题填 A/B/C/D，判断题填 T/F，多个填空用分号隔开。");
        ConsoleUtil.printInfo("同一空有多个可选答案时，填其中任意一个即可；多个空仍需分别填写。");
        long started = System.currentTimeMillis();
        int sessionId = sessions.insert(new StudySession(userId, subjectId));
        int answered = 0;
        int correct = 0;

        try {
            for (Question question : practice) {
                System.out.printf("%n第 %d/%d 题%n%s%n", answered + 1, practice.size(), question.formatDisplay());
                long shown = System.currentTimeMillis();
                String answer = ConsoleUtil.readLine("答案");
                if (answer.isEmpty()) {
                    break;
                }
                var strategy = GradingStrategyFactory.getStrategy(question.getTypeCode());
                boolean right = strategy.grade(question, answer);
                recordAnswer(userId, question, answer, right, System.currentTimeMillis() - shown);
                answered++;
                if (right) {
                    correct++;
                    ConsoleUtil.printInfo("答对了。");
                } else {
                    ConsoleUtil.printInfo("答错了。");
                    ConsoleUtil.printInfo(strategy.getCorrectAnswerDisplay(question));
                }
                if (question.getExplanation() != null && !question.getExplanation().isBlank()) {
                    ConsoleUtil.printInfo("解析：" + question.getExplanation());
                }
            }
        } finally {
            finishSession(userId, sessionId, started, answered);
        }
        ConsoleUtil.printHeader("本轮结果");
        System.out.printf("做了 %d 题，答对 %d 题，答错 %d 题。%n", answered, correct, answered - correct);
    }

    private void recordAnswer(int userId, Question question, String answer, boolean right, long elapsed) {
        DbUtil.getInstance().executeInTransaction(conn -> {
            int questionId = question.getQuestionId();
            answers.insert(new AnswerRecord(userId, questionId, answer, right, elapsed));
            if (right) {
                wrongQuestions.markResolved(userId, questionId);
            } else {
                wrongQuestions.addOrUpdate(userId, questionId);
            }
            return null;
        });
    }

    private void finishSession(int userId, int sessionId, long started, int answered) {
        DbUtil.getInstance().executeInTransaction(conn -> {
            sessions.endSession(sessionId, System.currentTimeMillis() - started, answered);
            if (answered > 0) {
                var today = plans.findToday(userId);
                if (!today.isEmpty()) {
                    plans.increaseActualCount(today.get(0).getPlanId(), answered);
                }
            }
            return null;
        });
    }
}
