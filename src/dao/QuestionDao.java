package dao;

import factory.QuestionFactory;
import model.Question;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Collection;
import java.util.Collections;
import java.util.List;
import java.util.Map;

/**
 * 题目数据访问对象
 */
public class QuestionDao extends BaseDao<Question> {

    private static final QuestionDao INSTANCE = new QuestionDao();

    public static QuestionDao getInstance() {
        return INSTANCE;
    }

    private final RowMapper<Question> ROW_MAPPER = this::mapRow;

    /**
     * 根据科目查询所有题目
     */
    public List<Question> findBySubjectId(int subjectId) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? ORDER BY question_type, difficulty";
        return queryList(sql, ROW_MAPPER, subjectId);
    }

    /**
     * 根据 ID 查询题目
     */
    public Question findById(int questionId) {
        String sql = "SELECT * FROM questions WHERE question_id = ?";
        return queryOne(sql, ROW_MAPPER, questionId);
    }

    /**
     * 批量按 ID 查询题目（消除错题本、错题重做等场景的 N+1 查询）
     *
     * @param questionIds 题目 ID 集合
     * @return ID → 题目 的映射；入参为空时返回空 Map
     */
    public Map<Integer, Question> findByIds(Collection<Integer> questionIds) {
        if (questionIds == null || questionIds.isEmpty()) {
            return Collections.emptyMap();
        }
        List<Integer> ids = List.copyOf(questionIds);
        String sql = "SELECT * FROM questions WHERE question_id IN (" + placeholders(ids.size()) + ")";
        List<Question> questions = queryList(sql, ROW_MAPPER, toArray(ids));
        return questions.stream().collect(java.util.stream.Collectors.toMap(
                Question::getQuestionId, q -> q, (a, b) -> a));
    }

    /**
     * 按题型查询
     */
    public List<Question> findByType(int subjectId, String questionType) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? AND question_type = ? ORDER BY difficulty";
        return queryList(sql, ROW_MAPPER, subjectId, questionType);
    }

    /**
     * 按题型随机查询（避免旧实现「取前 N 条」永远只练最简单题目）
     */
    public List<Question> findRandomByType(int subjectId, String questionType, int limit) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? AND question_type = ? ORDER BY RANDOM() LIMIT ?";
        return queryList(sql, ROW_MAPPER, subjectId, questionType, limit);
    }

    /**
     * 按知识点查询
     */
    public List<Question> findByKnowledgePoint(int kpId) {
        String sql = "SELECT * FROM questions WHERE kp_id = ? ORDER BY question_type, difficulty";
        return queryList(sql, ROW_MAPPER, kpId);
    }

    /**
     * 随机抽取题目
     */
    public List<Question> findRandom(int subjectId, int limit) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? ORDER BY RANDOM() LIMIT ?";
        return queryList(sql, ROW_MAPPER, subjectId, limit);
    }

    public List<Question> findUnanswered(int userId, int subjectId, int limit) {
        String sql = """
                SELECT q.* FROM questions q
                JOIN subjects s ON s.subject_id = q.subject_id
                WHERE s.user_id = ? AND q.subject_id = ?
                  AND NOT EXISTS (
                    SELECT 1 FROM answer_records ar
                    WHERE ar.user_id = ? AND ar.question_id = q.question_id
                  )
                ORDER BY RANDOM() LIMIT ?
                """;
        return queryList(sql, ROW_MAPPER, userId, subjectId, userId, limit);
    }

    /**
     * 按难度随机抽题
     */
    public List<Question> findRandomByDifficulty(int subjectId, int difficulty, int limit) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? AND difficulty = ? ORDER BY RANDOM() LIMIT ?";
        return queryList(sql, ROW_MAPPER, subjectId, difficulty, limit);
    }

    /**
     * 搜索题目（按内容关键词）
     *
     * <p>关键词经过 {@link #escapeLike(String)} 转义，用户输入的 {@code %}、{@code _}
     * 只作为普通字符匹配，不会被当作通配符（LIKE 通配符注入）。
     */
    public List<Question> search(int subjectId, String keyword) {
        String sql = "SELECT * FROM questions WHERE subject_id = ? AND content LIKE ? ESCAPE '\\' ORDER BY question_type";
        return queryList(sql, ROW_MAPPER, subjectId, "%" + escapeLike(keyword) + "%");
    }

    /**
     * 统计科目题目数量
     */
    public int countBySubject(int subjectId) {
        String sql = "SELECT COUNT(*) FROM questions WHERE subject_id = ?";
        return queryCount(sql, subjectId);
    }

    /**
     * 一次性统计多个科目的题目数量（替代「循环里逐个 COUNT」的 N+1 写法）
     *
     * @return 科目 ID → 题目数；没有题目的科目不会出现在结果中
     */
    public Map<Integer, Integer> countBySubjects(Collection<Integer> subjectIds) {
        if (subjectIds == null || subjectIds.isEmpty()) {
            return Collections.emptyMap();
        }
        List<Integer> ids = List.copyOf(subjectIds);
        String sql = "SELECT subject_id, COUNT(*) AS cnt FROM questions WHERE subject_id IN ("
                + placeholders(ids.size()) + ") GROUP BY subject_id";
        return queryGrouped(sql,
                rs -> rs.getInt("subject_id"),
                rs -> rs.getInt("cnt"),
                toArray(ids));
    }

    /**
     * 插入题目（通用，根据题型设置不同字段）
     */
    public int insert(Question question) {
        String sql = "INSERT INTO questions (subject_id, kp_id, question_type, difficulty, content, option_a, option_b, option_c, option_d, answer, explanation) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)";

        String optA = null, optB = null, optC = null, optD = null;
        if (question instanceof model.ChoiceQuestion cq) {
            optA = cq.getOptionA();
            optB = cq.getOptionB();
            optC = cq.getOptionC();
            optD = cq.getOptionD();
        }

        return insertAndReturnKey(sql,
                question.getSubjectId(),
                question.getKpId(),
                question.getTypeCode(),
                question.getDifficulty(),
                question.getContent(),
                optA, optB, optC, optD,
                question.getAnswer(),
                question.getExplanation());
    }

    /**
     * 删除题目
     */
    public int delete(int questionId) {
        String sql = "DELETE FROM questions WHERE question_id = ?";
        return update(sql, questionId);
    }

    /**
     * ResultSet → Question 子类（使用工厂模式）
     */
    private Question mapRow(ResultSet rs) throws SQLException {
        return QuestionFactory.createFromResultSet(rs);
    }
}
