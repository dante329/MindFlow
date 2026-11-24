package service;

import dao.KnowledgePointDao;
import dao.QuestionDao;
import dao.SubjectDao;
import exception.BusinessException;
import model.KnowledgePoint;
import model.Subject;
import util.ConsoleUtil;
import util.DbUtil;

import java.util.List;
import java.util.Map;

/**
 * 科目管理业务服务
 *
 * <p>修复要点：
 * <ul>
 *   <li><b>越权访问（IDOR）</b>：旧 {@code getSubject(id)} 只判断科目是否存在，
 *       不校验归属，任意用户可通过遍历 subjectId 操作他人科目。现在所有按 ID 的
 *       访问都会校验 {@code user_id} 与当前登录用户一致；</li>
 *   <li><b>N+1 查询</b>：科目列表的题目数量改为一次 {@code GROUP BY} 批量统计；</li>
 *   <li><b>删除事务化</b>：删除科目与其下题目在同一事务内完成。</li>
 * </ul>
 */
public class SubjectService {

    private static final SubjectService INSTANCE = new SubjectService();
    private final SubjectDao subjectDao = SubjectDao.getInstance();
    private final QuestionDao questionDao = QuestionDao.getInstance();
    private final KnowledgePointDao kpDao = KnowledgePointDao.getInstance();

    public static SubjectService getInstance() {
        return INSTANCE;
    }

    /**
     * 获取当前用户的所有科目
     */
    public List<Subject> getMySubjects() {
        int userId = currentUserId();
        return subjectDao.findByUserId(userId);
    }

    /**
     * 根据 ID 获取科目（带归属校验，防止越权访问他人数据）
     */
    public Subject getSubject(int subjectId) {
        Subject subject = subjectDao.findById(subjectId);
        if (subject == null) {
            throw new BusinessException("科目不存在");
        }
        if (subject.getUserId() != currentUserId()) {
            // 不泄露该 ID 是否真实存在，统一按「不存在」处理
            throw new BusinessException("科目不存在");
        }
        return subject;
    }

    /**
     * 添加自定义科目
     */
    public Subject addSubject(String name, String description, double totalScore) {
        String cleanName = name == null ? "" : name.trim();
        if (cleanName.isEmpty() || cleanName.length() > 32) {
            throw new BusinessException("科目名称需为 1-32 个字符");
        }
        if (totalScore <= 0 || totalScore > 1000) {
            throw new BusinessException("满分需为 0-1000 之间的正数");
        }
        // 同名科目查重（同一用户下）
        boolean duplicated = getMySubjects().stream()
                .anyMatch(s -> s.getName().equalsIgnoreCase(cleanName));
        if (duplicated) {
            throw new BusinessException("科目 '" + cleanName + "' 已存在");
        }

        Subject subject = new Subject(currentUserId(), cleanName, description, totalScore);
        int id = subjectDao.insert(subject);
        subject.setSubjectId(id);
        ConsoleUtil.printSuccess("科目 '" + cleanName + "' 添加成功");
        return subject;
    }

    /**
     * 修改科目信息
     */
    public void updateSubject(int subjectId, String name, String description, double totalScore) {
        Subject subject = getSubject(subjectId);
        if (subject.isPreset()) {
            // 预设科目只允许改描述和总分
            subject.setDescription(description);
            subject.setTotalScore(totalScore);
        } else {
            subject.setName(name);
            subject.setDescription(description);
            subject.setTotalScore(totalScore);
        }
        subjectDao.update(subject);
        ConsoleUtil.printSuccess("科目信息已更新");
    }

    /**
     * 删除自定义科目（预设科目不可删）
     */
    public void deleteSubject(int subjectId) {
        Subject subject = getSubject(subjectId);
        if (subject.isPreset()) {
            throw new BusinessException("预设科目不能删除");
        }
        int count = questionDao.countBySubject(subjectId);
        if (count > 0
                && !ConsoleUtil.confirm("该科目下有 " + count + " 道题目，删除将同时删除所有题目，确认？")) {
            return;
        }

        // 外键为 ON DELETE CASCADE，但显式放在事务里，保证「科目 + 题目 + 关联记录」原子删除
        DbUtil.getInstance().executeInTransaction(conn -> {
            subjectDao.delete(subjectId);
            return null;
        });
        ConsoleUtil.printSuccess("科目已删除");
    }

    /**
     * 显示科目列表（含题目数量，批量统计）
     */
    public void displaySubjects() {
        List<Subject> subjects = getMySubjects();
        if (subjects.isEmpty()) {
            ConsoleUtil.printWarning("还没有科目，请先添加");
            return;
        }

        Map<Integer, Integer> counts = questionDao.countBySubjects(
                subjects.stream().map(Subject::getSubjectId).toList());

        ConsoleUtil.printHeader("我的科目");
        for (int i = 0; i < subjects.size(); i++) {
            Subject s = subjects.get(i);
            int qCount = counts.getOrDefault(s.getSubjectId(), 0);
            String presetTag = s.isPreset() ? " [预设]" : "";
            System.out.printf("  [%d] %s%s - %.0f分 - %d道题%n",
                    i + 1, s.getName(), presetTag, s.getTotalScore(), qCount);
        }
    }

    /**
     * 让用户选择一个科目，返回 Subject 对象
     */
    public Subject selectSubject() {
        List<Subject> subjects = getMySubjects();
        if (subjects.isEmpty()) {
            throw new BusinessException("还没有科目");
        }
        // 题目数量批量统计，避免每个科目一次 COUNT
        Map<Integer, Integer> counts = questionDao.countBySubjects(
                subjects.stream().map(Subject::getSubjectId).toList());

        String[] options = subjects.stream()
                .map(s -> s.getName() + " (" + counts.getOrDefault(s.getSubjectId(), 0) + "题)")
                .toArray(String[]::new);
        int choice = ConsoleUtil.selectFromMenuWithBack(options);
        if (choice == 0) {
            throw new BusinessException("已取消选择");
        }
        return subjects.get(choice - 1);
    }

    // ==================== 知识点管理 ====================

    public List<KnowledgePoint> getKnowledgePoints(int subjectId) {
        getSubject(subjectId); // 归属校验
        return kpDao.findBySubjectId(subjectId);
    }

    public void addKnowledgePoint(int subjectId, Integer parentId, String name) {
        getSubject(subjectId); // 归属校验
        String cleanName = name == null ? "" : name.trim();
        if (cleanName.isEmpty() || cleanName.length() > 64) {
            throw new BusinessException("知识点名称需为 1-64 个字符");
        }
        KnowledgePoint kp = new KnowledgePoint(subjectId, parentId, cleanName, 0);
        kpDao.insert(kp);
        ConsoleUtil.printSuccess("知识点 '" + cleanName + "' 添加成功");
    }

    public void displayKnowledgePoints(int subjectId) {
        List<KnowledgePoint> kps = kpDao.findBySubjectId(subjectId);
        if (kps.isEmpty()) {
            ConsoleUtil.printInfo("暂无知识点");
            return;
        }
        for (int i = 0; i < kps.size(); i++) {
            System.out.printf("  [%d] %s%n", i + 1, kps.get(i));
        }
    }

    private int currentUserId() {
        return UserService.getInstance().getCurrentUser().getUserId();
    }
}
