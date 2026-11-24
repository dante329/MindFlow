package exception;

/**
 * 账号锁定异常
 *
 * <p>登录失败次数过多触发限流时抛出，携带剩余锁定秒数，
 * 由控制台层格式化为用户可读提示。
 */
public class AccountLockedException extends BusinessException {

    private final long lockedSeconds;

    public AccountLockedException(String username, long lockedSeconds) {
        super("ACCOUNT_LOCKED", format(username, lockedSeconds));
        this.lockedSeconds = lockedSeconds;
    }

    public long getLockedSeconds() {
        return lockedSeconds;
    }

    private static String format(String username, long seconds) {
        if (seconds >= 60) {
            return "账号 '" + username + "' 因多次登录失败已被临时锁定，请在 "
                    + (seconds / 60) + " 分钟后重试";
        }
        return "账号 '" + username + "' 因多次登录失败已被临时锁定，请在 "
                + seconds + " 秒后重试";
    }
}
