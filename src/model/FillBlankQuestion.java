package model;

import util.JsonUtil;

/**
 * 填空题实体类
 * 继承 Question，答案可能包含多个空，用 JSON 格式存储
 * 例如: {"1":"马克思主义","2":"毛泽东思想"}
 */
public class FillBlankQuestion extends Question {

    public FillBlankQuestion() {
        setQuestionType(Type.FILL_BLANK);
    }

    public FillBlankQuestion(int subjectId, int difficulty, String content, String answer) {
        super(subjectId, Type.FILL_BLANK, difficulty, content, answer);
    }

    @Override
    public String formatDisplay() {
        return super.formatDisplay() + "\n  请填写空白处的答案（多个空用分号 ; 分隔，同一空有多个可选答案时任选一个）";
    }

    /**
     * 获取空白数量。
     *
     * <p>改用 {@link JsonUtil}（纯 JDK 手写解析器）统计键数量，替代旧实现
     * 「扫描引号后是否紧跟数字」的粗略计数：旧写法遇到值为纯数字的答案
     * （如 {@code {"1":"2024"}}）会把值误判为键，导致空数虚增。
     * 非 JSON 的单空答案返回 1。
     */
    public int getBlankCount() {
        String answer = getAnswer();
        if (answer == null || answer.isBlank()) {
            return 0;
        }
        int keys = JsonUtil.countKeys(answer);
        return keys > 0 ? keys : 1;
    }
}
