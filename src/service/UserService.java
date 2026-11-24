package service;

import dao.SubjectDao;
import dao.UserDao;
import exception.AccountLockedException;
import exception.BusinessException;
import exception.DuplicateException;
import model.Subject;
import model.User;
import util.ConsoleUtil;
import util.DbUtil;
import util.LogUtil;
import util.LoginAttemptGuard;
import util.PasswordUtil;

import java.util.regex.Pattern;

/**
 * 用户业务服务
 * 处理注册、登录、个人信息管理
 *
 * <p>安全要点：
 * <ul>
 *   <li>登录失败信息统一为「用户名或密码错误」，不区分用户是否存在，避免账号枚举；</li>
 *   <li>用户不存在时同样执行一次哈希校验，抹平响应时间差（计时攻击）；</li>
 *   <li>通过 {@link LoginAttemptGuard} 做失败计数与指数退避锁定，抵御暴力破解；</li>
 *   <li>老用户的 SHA-256 哈希在登录成功后被透明升级为 PBKDF2；</li>
 *   <li>注册时「插入用户 + 初始化预设科目」在同一事务内完成，避免半成品账号。</li>
 * </ul>
 */
public class UserService {

    private static final UserService INSTANCE = new UserService();

    /** 用户名规则：2~32 位，字母/数字/下划线/中划线/中文，不允许空格与控制字符 */
    private static final Pattern USERNAME_PATTERN = Pattern.compile("^[\\w\\u4e00-\\u9fa5-]{2,32}$");

    /** 昵称最大长度 */
    private static final int MAX_NICKNAME_LENGTH = 32;

    /** 文本字段最大长度（防止超长输入写库） */
    private static final int MAX_TEXT_LENGTH = 64;

    /**
     * 用于「用户不存在」场景的等价耗时校验，抹平计时差异。
     * 延迟初始化，避免拖慢程序启动。
     */
    private static final class DummyHashHolder {
        private static final String DUMMY_HASH = PasswordUtil.hashPassword("timing-equalizer-dummy");
    }

    private final UserDao userDao = UserDao.getInstance();
    private final SubjectDao subjectDao = SubjectDao.getInstance();
    private final LoginAttemptGuard loginGuard = LoginAttemptGuard.getInstance();

    /** 当前登录用户（会话级别）。volatile 保证后台提醒线程可见 */
    private volatile User currentUser;

    public static UserService getInstance() {
        return INSTANCE;
    }

    /**
     * 用户注册
     */
    public User register(String username, String password, String nickname) {
        String cleanUsername = validateUsername(username);
        String cleanNickname = validateNickname(nickname);
        validatePassword(password);

        if (userDao.existsByUsername(cleanUsername)) {
            throw new DuplicateException("用户", "用户名", cleanUsername);
        }

        User user = new User(cleanUsername, PasswordUtil.hashPassword(password), cleanNickname);

        // 插入用户 + 初始化四科预设科目：同一事务，要么全成功要么全回滚
        DbUtil.getInstance().executeInTransaction(conn -> {
            int userId = userDao.insert(user);
            user.setUserId(userId);
            initPresetSubjects(userId);
            return null;
        });

        LogUtil.info("新用户注册成功: userId={}", user.getUserId());
        ConsoleUtil.printSuccess("注册成功！欢迎 " + cleanNickname);
        return user;
    }

    /**
     * 用户登录
     *
     * @throws AccountLockedException 失败次数过多，账号处于锁定期
     * @throws BusinessException      用户名或密码错误
     */
    public User login(String username, String password) {
        String name = username == null ? "" : username.trim();

        // 1) 限流检查：锁定期内直接拒绝，连密码都不校验
        long lockedSeconds = loginGuard.lockedSecondsRemaining(name);
        if (lockedSeconds > 0) {
            throw new AccountLockedException(name, lockedSeconds);
        }

        User user = userDao.findByUsername(name);

        // 2) 用户不存在时也做一次真实哈希校验，使响应时间与「密码错误」一致
        if (user == null) {
            PasswordUtil.verifyPassword(password == null ? "" : password, DummyHashHolder.DUMMY_HASH);
            handleFailure(name);
        }

        if (!PasswordUtil.verifyPassword(password == null ? "" : password, user.getPassword())) {
            handleFailure(name);
        }

        // 3) 登录成功：清除失败计数 + 透明升级历史弱哈希
        loginGuard.recordSuccess(name);
        if (PasswordUtil.needsRehash(user.getPassword())) {
            String upgraded = PasswordUtil.hashPassword(password);
            userDao.updatePassword(user.getUserId(), upgraded);
            user.setPassword(upgraded);
            LogUtil.info("用户 {} 的密码哈希已升级为 {}", name, PasswordUtil.ALGORITHM_ID);
        }

        this.currentUser = user;
        ConsoleUtil.printSuccess("登录成功！欢迎回来，" + user.getNickname());
        return user;
    }

    /**
     * 记录一次登录失败，必要时抛出锁定异常。
     * 统一错误文案，避免暴露「用户名是否存在」。
     */
    private void handleFailure(String username) {
        long lockSeconds = loginGuard.recordFailure(username);
        if (lockSeconds > 0) {
            throw new AccountLockedException(username, lockSeconds);
        }
        int remaining = loginGuard.remainingAttempts(username);
        throw new BusinessException("AUTH_FAILED",
                "用户名或密码错误" + (remaining > 0 ? "（还可尝试 " + remaining + " 次）" : ""));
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
        if (PasswordUtil.verifyPassword(newPassword, user.getPassword())) {
            throw new BusinessException("新密码不能与原密码相同");
        }

        String hashed = PasswordUtil.hashPassword(newPassword);
        userDao.updatePassword(user.getUserId(), hashed);
        user.setPassword(hashed); // 同步内存态，避免后续再次触发「需要升级」判断
        ConsoleUtil.printSuccess("密码修改成功");
    }

    /**
     * 更新个人信息
     */
    public void updateProfile(String nickname, String targetSchool, String targetMajor, String examDate) {
        User user = getCurrentUser();
        if (nickname != null && !nickname.isBlank()) {
            user.setNickname(validateNickname(nickname));
        }
        user.setTargetSchool(truncate(targetSchool));
        user.setTargetMajor(truncate(targetMajor));
        user.setExamDate(examDate);
        userDao.update(user);
        ConsoleUtil.printSuccess("个人信息已更新");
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
     * 密码强度校验：长度 8~128，且必须同时包含字母和数字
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
