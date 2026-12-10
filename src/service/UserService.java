package service;

import dao.SubjectDao;
import dao.UserDao;
import exception.BusinessException;
import exception.DuplicateException;
import model.Subject;
import model.User;
import util.ConsoleUtil;
import util.DbUtil;
import util.LogUtil;
import util.PasswordUtil;

import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.time.temporal.ChronoUnit;
import java.util.regex.Pattern;

/** 管理注册、登录和账号设置。 */
public class UserService {

    private static final UserService INSTANCE = new UserService();

    /** 用户名规则：2~32 位，字母/数字/下划线/中划线/中文，不允许空格与控制字符 */
    private static final Pattern USERNAME_PATTERN = Pattern.compile("^[\\w\\u4e00-\\u9fa5-]{2,32}$");

    /** 昵称最大长度 */
    private static final int MAX_NICKNAME_LENGTH = 32;

    /** 文本字段最大长度（防止超长输入写库） */
    private static final int MAX_TEXT_LENGTH = 64;

    private final UserDao userDao = UserDao.getInstance();
    private final SubjectDao subjectDao = SubjectDao.getInstance();
    private User currentUser;

    public static UserService getInstance() {
        return INSTANCE;
    }

    /**
     * 用户注册
     */
    public User register(String username, String password) {
        return register(username, password, null, null, null);
    }

    public User register(String username, String password, String targetSchool,
                         String targetMajor, Integer examYear) {
        String cleanUsername = validateUsername(username);
        validatePassword(password);
        Integer cleanExamYear = normalizeExamYear(examYear);

        if (userDao.existsByUsername(cleanUsername)) {
            throw new DuplicateException("用户", "用户名", cleanUsername);
        }

        User user = new User(cleanUsername, PasswordUtil.hashPassword(password), cleanUsername);
        user.setTargetSchool(truncate(targetSchool));
        user.setTargetMajor(truncate(targetMajor));
        user.setExamYear(cleanExamYear);

        // 插入用户 + 初始化四科预设科目：同一事务，要么全成功要么全回滚
        DbUtil.getInstance().executeInTransaction(conn -> {
            int userId = userDao.insert(user);
            user.setUserId(userId);
            initPresetSubjects(userId);
            return null;
        });

        LogUtil.info("新用户注册成功: userId={}", user.getUserId());
        currentUser = user;
        return user;
    }

    public User login(String username, String password) {
        User user = userDao.findByUsername(username == null ? "" : username.trim());
        if (user == null || !PasswordUtil.verifyPassword(password, user.getPassword())) {
            throw new BusinessException("AUTH_FAILED", "用户名或密码不正确，请重试。");
        }
        if (PasswordUtil.needsRehash(user.getPassword())) {
            String upgraded = PasswordUtil.hashPassword(password);
            userDao.updatePassword(user.getUserId(), upgraded);
            user.setPassword(upgraded);
        }
        currentUser = user;
        return user;
    }

    /**
     * 登出
     */
    public void logout() {
        User user = this.currentUser;
        if (user != null) {
            ConsoleUtil.printInfo(user.getNickname() + " 已退出登录");
        }
        this.currentUser = null;
    }

    /**
     * 获取当前登录用户
     */
    public User getCurrentUser() {
        User user = this.currentUser;
        if (user == null) {
            throw new BusinessException("NOT_LOGGED_IN", "请先登录");
        }
        return user;
    }

    public boolean isLoggedIn() {
        return currentUser != null;
    }

    /**
     * 修改密码
     */
    public void changePassword(String oldPassword, String newPassword) {
        User user = getCurrentUser();
        if (!PasswordUtil.verifyPassword(oldPassword == null ? "" : oldPassword, user.getPassword())) {
            throw new BusinessException("原密码错误");
        }
        validatePassword(newPassword);

        String hashed = PasswordUtil.hashPassword(newPassword);
        userDao.updatePassword(user.getUserId(), hashed);
        user.setPassword(hashed); // 同步内存态，避免后续再次触发「需要升级」判断
        ConsoleUtil.printSuccess("密码修改成功");
    }

    public void deleteCurrentAccount(String password) {
        User user = getCurrentUser();
        if (!PasswordUtil.verifyPassword(password, user.getPassword())) {
            throw new BusinessException("密码不正确，账号未删除。");
        }
        if (userDao.deleteById(user.getUserId()) == 0) {
            throw new BusinessException("账号已不存在。");
        }
        currentUser = null;
    }

    /**
     * 更新个人信息
     */
    public void updateProfile(String nickname, String targetSchool, String targetMajor, String examDate) {
        updateProfile(nickname, targetSchool, targetMajor, getCurrentUser().getExamYear(), examDate);
    }

    public void updateProfile(String nickname, String targetSchool, String targetMajor,
                              Integer examYear, String examDate) {
        User user = getCurrentUser();
        String cleanExamDate = normalizeExamDate(examDate);
        Integer cleanExamYear = normalizeExamYear(examYear);
        if (nickname != null && !nickname.isBlank()) {
            user.setNickname(validateNickname(nickname));
        }
        user.setTargetSchool(truncate(targetSchool));
        user.setTargetMajor(truncate(targetMajor));
        user.setExamYear(cleanExamYear);
        user.setExamDate(cleanExamDate);
        userDao.update(user);
        ConsoleUtil.printSuccess("个人信息已更新");
    }

    public void setExamDate(String examDate) {
        User user = getCurrentUser();
        String date = normalizeExamDate(examDate);
        userDao.updateExamDate(user.getUserId(), date);
        user.setExamDate(date);
        ConsoleUtil.printSuccess(date == null ? "考试日期已清除。" : "考试日期已保存。");
    }

    public String getExamCountdown() {
        String value = getCurrentUser().getExamDate();
        if (value == null || value.isBlank()) {
            return "还没设置考试日期，可在每日计划里设置。";
        }
        try {
            LocalDate date = LocalDate.parse(value);
            long days = ChronoUnit.DAYS.between(LocalDate.now(), date);
            if (days > 0) {
                return "距离考试还有 " + days + " 天（" + date + "）。";
            }
            if (days == 0) {
                return "今天是设置的考试日期（" + date + "）。";
            }
            return "设置的考试日期已过去 " + (-days) + " 天，可在每日计划里修改。";
        } catch (DateTimeParseException e) {
            return "考试日期格式不正确，请在每日计划里重新设置。";
        }
    }

    private Integer normalizeExamYear(Integer examYear) {
        if (examYear != null && (examYear < 1000 || examYear > 9999)) {
            throw new BusinessException("考试年份需为四位数字，例如 2027。");
        }
        return examYear;
    }

    private String normalizeExamDate(String examDate) {
        if (examDate == null || examDate.isBlank()) {
            return null;
        }
        try {
            return LocalDate.parse(examDate.trim()).toString();
        } catch (DateTimeParseException e) {
            throw new BusinessException("日期格式不正确，请按 2027-12-25 这样的格式填写。");
        }
    }

    // ==================== 校验 ====================

    private String validateUsername(String username) {
        String name = username == null ? "" : username.trim();
        if (!USERNAME_PATTERN.matcher(name).matches()) {
            throw new BusinessException("用户名需为 2-32 位字母、数字、下划线、中划线或中文，且不含空格");
        }
        return name;
    }

    private String validateNickname(String nickname) {
        String name = nickname == null ? "" : nickname.trim();
        if (name.isEmpty()) {
            throw new BusinessException("昵称不能为空");
        }
        if (name.length() > MAX_NICKNAME_LENGTH) {
            throw new BusinessException("昵称最多 " + MAX_NICKNAME_LENGTH + " 个字符");
        }
        return name;
    }

    /**
     * 检查密码长度
     */
    private void validatePassword(String password) {
        String reason = PasswordUtil.checkPasswordPolicy(password);
        if (reason != null) {
            throw new BusinessException(reason);
        }
    }

    private String truncate(String text) {
        if (text == null) {
            return null;
        }
        String trimmed = text.trim();
        return trimmed.length() > MAX_TEXT_LENGTH ? trimmed.substring(0, MAX_TEXT_LENGTH) : trimmed;
    }

    /**
     * 初始化考研四大预设科目
     */
    private void initPresetSubjects(int userId) {
        if (subjectDao.hasPresetSubjects(userId)) {
            return;
        }
        String[][] presets = {
                {"政治", "马克思主义基本原理、毛泽东思想等", "100"},
                {"英语", "英语一/英语二", "100"},
                {"数学", "数学一/数学二/数学三", "150"},
                {"专业课", "根据报考专业确定", "150"}
        };
        for (String[] preset : presets) {
            Subject subject = new Subject(userId, preset[0], preset[1], Double.parseDouble(preset[2]));
            subject.setPreset(true);
            subjectDao.insert(subject);
        }
    }
}
