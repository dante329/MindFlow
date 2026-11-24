package strategy;

import model.Question;
import util.JsonUtil;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 填空题判分策略
 *
 * <p>支持多空填空，用户答案用分号分隔。
 * <ul>
 *   <li>标准答案格式：{@code {"1":"答案1","2":"答案2"}}</li>
 *   <li>用户输入格式：{@code 答案1;答案2}</li>
 *   <li>单空题目也可直接存纯文本答案</li>
 * </ul>
 *
 * <p>答案解析统一走 {@link JsonUtil}（纯 JDK 手写解析器），
 * 修复了旧实现用 {@code split(",")} / {@code split(":")} 造成的缺陷：
 * 答案里含逗号（如 {@code {"1":"A,B"}）、含冒号（如 {@code {"1":"f(x):x>0"}）
 * 或含转义引号时会被错误拆分导致判分失败。
 *
 * <p>多空答案同时支持「/」分隔的等价答案（如 {@code rains / should rain}），
 * 与示例题库中已有的写法保持一致。
 */
public class FillBlankGrading implements GradingStrategy {

    /** 多空答案的分隔符（用户输入） */
    private static final String BLANK_SEPARATOR = ";";
    /** 同一空的多个等价答案分隔符 */
    private static final String ALTERNATIVE_SEPARATOR = "/";

    @Override
    public boolean grade(Question question, String userAnswer) {
        if (userAnswer == null || question.getAnswer() == null) {
            return false;
        }

        Map<String, String> correctAnswers = JsonUtil.parseFlatObject(question.getAnswer());
        if (correctAnswers.isEmpty()) {
            // 简单模式：整串直接比较（同样支持 "/" 等价答案）
            return matchesAny(question.getAnswer(), userAnswer);
        }

        String[] userAnswers = userAnswer.split(BLANK_SEPARATOR, -1);
        // 空数不足直接判错
        if (userAnswers.length < correctAnswers.size()) {
            return false;
        }

        List<String> keys = orderedKeys(correctAnswers);
        for (int i = 0; i < keys.size(); i++) {
            String correct = correctAnswers.getOrDefault(keys.get(i), "");
            if (!matchesAny(correct, userAnswers[i])) {
                return false;
            }
        }
        return true;
    }

    @Override
    public String getCorrectAnswerDisplay(Question question) {
        Map<String, String> answers = JsonUtil.parseFlatObject(question.getAnswer());
        if (answers.isEmpty()) {
            return "正确答案: " + question.getAnswer();
        }
        StringBuilder sb = new StringBuilder("正确答案:\n");
        for (String key : orderedKeys(answers)) {
            sb.append("  第").append(key).append("空: ").append(answers.get(key)).append("\n");
        }
        return sb.toString().trim();
    }

    @Override
    public String getTypeCode() {
        return "FILL_BLANK";
    }

    // ==================== 内部实现 ====================

    /**
     * 判断用户答案是否命中标准答案（或其任一等价写法）。
     * 规则：去首尾空白、忽略大小写；标准答案用 "/" 分隔多种可接受写法。
     */
    private boolean matchesAny(String correctAnswer, String userAnswer) {
        if (correctAnswer == null || userAnswer == null) {
            return false;
        }
        String user = normalize(userAnswer);
        if (user.isEmpty()) {
            return false;
        }
        for (String alternative : correctAnswer.split(ALTERNATIVE_SEPARATOR)) {
            String candidate = normalize(alternative);
            if (!candidate.isEmpty() && candidate.equals(user)) {
                return true;
            }
        }
        return false;
    }

    private String normalize(String text) {
        return text == null ? "" : text.trim().toLowerCase();
    }

    /**
     * 按键的自然顺序返回（"1","2",..."10"），避免 HashMap 迭代顺序造成展示错乱
     */
    private List<String> orderedKeys(Map<String, String> answers) {
        List<String> keys = new ArrayList<>(answers.keySet());
        keys.sort((a, b) -> {
            Integer ia = tryParseInt(a);
            Integer ib = tryParseInt(b);
            if (ia != null && ib != null) {
                return Integer.compare(ia, ib);
            }
            return a.compareTo(b);
        });
        return keys;
    }

    private Integer tryParseInt(String text) {
        try {
            return Integer.parseInt(text.trim());
        } catch (RuntimeException e) {
            return null;
        }
    }
}
