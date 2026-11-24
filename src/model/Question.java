package model;

import java.time.LocalDateTime;

/**
 * 题目抽象基类
 *
 * <p>使用模板方法模式定义题目的通用行为，子类：
 * ChoiceQuestion、TrueFalseQuestion、FillBlankQuestion。
 *
 * <p>字段全部为 {@code private} 并通过 getter/setter 访问（旧实现为 {@code protected}，
 * 子类可直接改字段，破坏封装且难以在赋值处加校验）。
 * 子类需要读取时使用 {@link #getAnswer()}、{@link #getContent()} 等方法。
 */
public abstract class Question {

    /** 题型枚举 */
    public enum Type {
        CHOICE("选择题"),
        TRUE_FALSE("判断题"),
        FILL_BLANK("填空题");

        private final String displayName;

        Type(String displayName) {
            this.displayName = displayName;
        }

        public String getDisplayName() {
            return displayName;
        }
    }

    /** 难度下限 */
    public static final int MIN_DIFFICULTY = 1;
    /** 难度上限 */
    public static final int MAX_DIFFICULTY = 5;

    private int questionId;
    private int subjectId;
    private Integer kpId;
    private Type questionType;
    private int difficulty = 3;
    private String content;
    private String answer;
    private String explanation;
    private LocalDateTime createdAt;

    protected Question() {
    }

    protected Question(int subjectId, Type questionType, int difficulty, String content, String answer) {
        this.subjectId = subjectId;
        this.questionType = questionType;
        setDifficulty(difficulty);
        this.content = content;
        this.answer = answer;
    }

    /**
     * 格式化显示题目（模板方法，子类可重写并调用 super 复用骨架）
     */
    public String formatDisplay() {
        int level = getDifficulty();
        StringBuilder sb = new StringBuilder();
        sb.append("[").append(getQuestionType().getDisplayName()).append("] ");
        sb.append("(难度:").append("★".repeat(level))
                .append("☆".repeat(MAX_DIFFICULTY - level)).append(") ");
        sb.append("\n").append(getContent());
        return sb.toString();
    }

    /**
     * 获取题型标识字符串（用于数据库存储）
     */
    public String getTypeCode() {
        return getQuestionType().name();
    }

    // ==================== Getters & Setters ====================

    public int getQuestionId() {
        return questionId;
    }

    public void setQuestionId(int questionId) {
        this.questionId = questionId;
    }

    public int getSubjectId() {
        return subjectId;
    }

    public void setSubjectId(int subjectId) {
        this.subjectId = subjectId;
    }

    public Integer getKpId() {
        return kpId;
    }

    public void setKpId(Integer kpId) {
        this.kpId = kpId;
    }

    public Type getQuestionType() {
        return questionType;
    }

    public void setQuestionType(Type questionType) {
        this.questionType = questionType;
    }

    public int getDifficulty() {
        return difficulty;
    }

    /**
     * 设置难度，自动收敛到 [1,5]（数据库有 CHECK 约束，越界会导致插入失败）
     */
    public void setDifficulty(int difficulty) {
        this.difficulty = Math.max(MIN_DIFFICULTY, Math.min(MAX_DIFFICULTY, difficulty));
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }

    public String getAnswer() {
        return answer;
    }

    public void setAnswer(String answer) {
        this.answer = answer;
    }

    public String getExplanation() {
        return explanation;
    }

    public void setExplanation(String explanation) {
        this.explanation = explanation;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
