package service;

import dao.QuestionDao;
import exception.BusinessException;
import factory.QuestionFactory;
import model.ChoiceQuestion;
import model.FillBlankQuestion;
import model.KnowledgePoint;
import model.Question;
import model.TrueFalseQuestion;
import util.ConsoleUtil;
import util.DbUtil;
import util.JsonUtil;

import java.util.List;

/**
 * 题库管理业务服务
 * 处理题目的增删改查
 *
 * <p>修复要点：
 * <ul>
 *   <li>入参校验（题干非空、长度上限、答案格式），避免脏数据写库；</li>
 *   <li>删除题目走事务，并依赖外键 CASCADE 清理答题记录/错题本/复习提醒；</li>
 *   <li>填空题答案若为 JSON 格式，先用 {@link JsonUtil} 校验可解析性，
 *       避免录入错误答案导致后续判分永远失败。</li>
 * </ul>
 */
public class QuestionService {

    private static final QuestionService INSTANCE = new QuestionService();
    private final QuestionDao questionDao = QuestionDao.getInstance();

    /** 题干最大长度 */
    private static final int MAX_CONTENT_LENGTH = 2000;
    /** 选项/答案最大长度 */
    private static final int MAX_OPTION_LENGTH = 500;

    public static QuestionService getInstance() {
        return INSTANCE;
    }

    /**
     * 添加选择题
     */
    public Question addChoiceQuestion(int subjectId, Integer kpId, int difficulty,
                                       String content, String optA, String optB, String optC, String optD,
                                       String answer, String explanation) {
        validateContent(content);
        validateAnswer("A", answer, "选择题答案必须是 A/B/C/D");
        ChoiceQuestion q = QuestionFactory.createChoice(subjectId, difficulty, content.trim(),
                requireOption(optA, "A"), requireOption(optB, "B"),
                requireOption(optC, "C"), requireOption(optD, "D"),
                answer.trim().toUpperCase());
        q.setKpId(kpId);
        q.setExplanation(emptyToNull(explanation));
        int id = questionDao.insert(q);
        q.setQuestionId(id);
        ConsoleUtil.printSuccess("选择题添加成功 (ID: " + id + ")");
        return q;
    }

    /**
     * 添加判断题
     */
    public Question addTrueFalseQuestion(int subjectId, Integer kpId, int difficulty,
                                          String content, String answer, String explanation) {
        validateContent(content);
        validateAnswer("T", answer, "判断题答案必须是 T 或 F");
        TrueFalseQuestion q = QuestionFactory.createTrueFalse(subjectId, difficulty,
                content.trim(), answer.trim().toUpperCase());
        q.setKpId(kpId);
        q.setExplanation(emptyToNull(explanation));
        int id = questionDao.insert(q);
        q.setQuestionId(id);
        ConsoleUtil.printSuccess("判断题添加成功 (ID: " + id + ")");
        return q;
    }

    /**
     * 添加填空题
     */
    public Question addFillBlankQuestion(int subjectId, Integer kpId, int difficulty,
                                          String content, String answer, String explanation) {
        validateContent(content);
        if (answer == null || answer.isBlank()) {
            throw new BusinessException("填空题答案不能为空");
        }
        String trimmed = answer.trim();
        if (trimmed.startsWith("{") && JsonUtil.parseFlatObject(trimmed).isEmpty()) {
            throw new BusinessException("填空题答案 JSON 格式不正确，示例：{\"1\":\"答案1\",\"2\":\"答案2\"}");
        }
        FillBlankQuestion q = QuestionFactory.createFillBlank(subjectId, difficulty, content.trim(), trimmed);
        q.setKpId(kpId);
        q.setExplanation(emptyToNull(explanation));
        int id = questionDao.insert(q);
        q.setQuestionId(id);
        ConsoleUtil.printSuccess("填空题添加成功 (ID: " + id + ")");
        return q;
    }

    /**
     * 交互式添加题目
     */
    public void addQuestionInteractive(int subjectId) {
        ConsoleUtil.printHeader("添加题目");

        String[] types = {"选择题", "判断题", "填空题"};
        int typeChoice = ConsoleUtil.selectFromMenuWithBack(types);

        if (typeChoice == 0) {
            ConsoleUtil.printInfo("已取消添加");
            return;
        }

        String content = ConsoleUtil.readLine("题目内容");
        int difficulty = ConsoleUtil.readInt("难度 (1-5)", Question.MIN_DIFFICULTY, Question.MAX_DIFFICULTY);

        // 知识点（可选）
        Integer kpId = null;
        List<KnowledgePoint> kps = SubjectService.getInstance().getKnowledgePoints(subjectId);
        if (!kps.isEmpty() && ConsoleUtil.confirm("是否关联知识点？")) {
            SubjectService.getInstance().displayKnowledgePoints(subjectId);
            int kpChoice = ConsoleUtil.readInt("知识点编号", 1, kps.size());
            kpId = kps.get(kpChoice - 1).getKpId();
        }

        String explanation = ConsoleUtil.readLine("解析（可留空）");

        switch (typeChoice) {
            case 1 -> {
                String optA = ConsoleUtil.readLine("选项 A");
                String optB = ConsoleUtil.readLine("选项 B");
                String optC = ConsoleUtil.readLine("选项 C");
                String optD = ConsoleUtil.readLine("选项 D");
                String answer = ConsoleUtil.readLine("正确答案 (A/B/C/D)").toUpperCase();
                addChoiceQuestion(subjectId, kpId, difficulty, content, optA, optB, optC, optD, answer, explanation);
            }
            case 2 -> {
                String answer = ConsoleUtil.readLine("答案 (T=正确 / F=错误)").toUpperCase();
                addTrueFalseQuestion(subjectId, kpId, difficulty, content, answer, explanation);
            }
            case 3 -> {
                ConsoleUtil.printInfo("多个空的答案用 JSON 格式: {\"1\":\"答案1\",\"2\":\"答案2\"}");
                ConsoleUtil.printInfo("单个空直接写答案即可");
                String answer = ConsoleUtil.readLine("答案");
                addFillBlankQuestion(subjectId, kpId, difficulty, content, answer, explanation);
            }
            default -> ConsoleUtil.printInfo("已取消添加");
        }
    }

    /**
     * 查看科目下的题目列表
     */
    public void listQuestions(int subjectId) {
        List<Question> questions = questionDao.findBySubjectId(subjectId);
        if (questions.isEmpty()) {
            ConsoleUtil.printInfo("该科目下暂无题目");
            return;
        }
        ConsoleUtil.printHeader("题目列表 (" + questions.size() + " 题)");
        for (int i = 0; i < questions.size(); i++) {
            Question q = questions.get(i);
            System.out.printf("  [%d] %s | 难度:%s | ID:%d%n",
                    i + 1,
                    q.getQuestionType().getDisplayName(),
                    "★".repeat(q.getDifficulty()),
                    q.getQuestionId());
            System.out.println("      " + truncate(q.getContent(), 60));
        }
    }

    /**
     * 删除题目（事务内执行，关联的答题记录/错题/复习提醒由外键 CASCADE 清理）
     */
    public void deleteQuestion(int questionId) {
        Question q = questionDao.findById(questionId);
        if (q == null) {
            throw new BusinessException("题目不存在");
        }
        // 归属校验：题目所属科目必须属于当前用户
        SubjectService.getInstance().getSubject(q.getSubjectId());

        if (ConsoleUtil.confirm("确认删除这道题？")) {
            DbUtil.getInstance().executeInTransaction(conn -> {
                questionDao.delete(questionId);
                return null;
            });
            ConsoleUtil.printSuccess("题目已删除");
        }
    }

    /**
     * 搜索题目（关键词已做 LIKE 通配符转义）
     */
    public List<Question> searchQuestions(int subjectId, String keyword) {
        return questionDao.search(subjectId, keyword == null ? "" : keyword.trim());
    }

    // ==================== 校验 ====================

    private void validateContent(String content) {
        if (content == null || content.isBlank()) {
            throw new BusinessException("题目内容不能为空");
        }
        if (content.trim().length() > MAX_CONTENT_LENGTH) {
            throw new BusinessException("题目内容最多 " + MAX_CONTENT_LENGTH + " 个字符");
        }
    }

    private void validateAnswer(String sample, String answer, String errorMessage) {
        if (answer == null || answer.isBlank()) {
            throw new BusinessException(errorMessage);
        }
        String upper = answer.trim().toUpperCase();
        boolean valid = switch (sample) {
            case "A" -> List.of("A", "B", "C", "D").contains(upper);
            case "T" -> "T".equals(upper) || "F".equals(upper);
            default -> true;
        };
        if (!valid) {
            throw new BusinessException(errorMessage);
        }
    }

    private String requireOption(String option, String label) {
        if (option == null || option.isBlank()) {
            throw new BusinessException("选项 " + label + " 不能为空");
        }
        String trimmed = option.trim();
        if (trimmed.length() > MAX_OPTION_LENGTH) {
            throw new BusinessException("选项 " + label + " 最多 " + MAX_OPTION_LENGTH + " 个字符");
        }
        return trimmed;
    }

    private String emptyToNull(String text) {
        if (text == null) {
            return null;
        }
        String trimmed = text.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private String truncate(String text, int maxLen) {
        if (text == null) return "";
        return text.length() > maxLen ? text.substring(0, maxLen) + "..." : text;
    }
}
