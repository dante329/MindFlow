package strategy;

import model.Question;
import util.JsonUtil;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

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
 * <p>同一空用「/」或「／」分隔的等价答案任选一个即可；
 * {@code (should) start} 同时接受 {@code start} 和 {@code should start}。
 * 多个空仍需逐空填写。
 */
public class FillBlankGrading implements GradingStrategy {

    /** 多空答案的分隔符（用户输入） */
    private static final String BLANK_SEPARATOR = "[;；]";
    /** 同一空的多个等价答案分隔符 */
    private static final String ALTERNATIVE_SEPARATOR = "[/／]";
    private static final Pattern OPTIONAL_SHOULD = Pattern.compile("(?i)[(（]\\s*should\\s*[)）]\\s*");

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
            return "正确答案: " + displayAlternatives(question.getAnswer());
        }
        StringBuilder sb = new StringBuilder("正确答案:\n");
        for (String key : orderedKeys(answers)) {
            sb.append("  第").append(key).append("空: ").append(displayAlternatives(answers.get(key))).append("\n");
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
     * 忽略大小写和多余空白；同一空的任意等价答案均可命中。
     */
    private boolean matchesAny(String correctAnswer, String userAnswer) {
        if (correctAnswer == null || userAnswer == null) {
            return false;
        }
        String user = normalize(userAnswer);
        if (user.isEmpty()) {
            return false;
        }
        if (normalize(correctAnswer).equals(user)) {
            return true;
        }
        for (String alternative : alternatives(correctAnswer)) {
            String candidate = normalize(alternative);
            if (!candidate.isEmpty() && candidate.equals(user)) {
                return true;
            }
        }
        return false;
    }

    private String normalize(String text) {
        return text == null ? "" : text.replaceAll("[\\s\\p{Zs}]+", " ").trim().toLowerCase(Locale.ROOT);
    }

    private List<String> alternatives(String answer) {
        List<String> alternatives = new ArrayList<>();
        if (answer == null) {
            return alternatives;
        }
        for (String alternative : answer.split(ALTERNATIVE_SEPARATOR)) {
            if (OPTIONAL_SHOULD.matcher(alternative).find()) {
                alternatives.add(OPTIONAL_SHOULD.matcher(alternative).replaceAll("").trim());
                alternatives.add(OPTIONAL_SHOULD.matcher(alternative).replaceAll("should ").trim());
            } else if (!alternative.isBlank()) {
                alternatives.add(alternative.trim());
            }
        }
        return alternatives;
    }

    private String displayAlternatives(String answer) {
        List<String> alternatives = alternatives(answer);
        return String.join(" / ", alternatives) + (alternatives.size() > 1 ? "（任选一个）" : "");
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
