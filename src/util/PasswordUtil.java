package util;

import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.security.spec.InvalidKeySpecException;
import java.util.Base64;

/**
 * 密码工具类
 *
 * <p>当前算法：<b>PBKDF2WithHmacSHA256</b>（慢哈希 / 加盐 / 高迭代次数），
 * 输出格式为自描述的版本化字符串：
 * <pre>pbkdf2-sha256$迭代次数$Base64(salt)$Base64(hash)</pre>
 *
 * <p>历史兼容：旧版本使用 {@code Base64(salt):SHA256(salt+password)} 格式，
 * {@link #verifyPassword(String, String)} 仍能校验旧格式；
 * {@link #needsRehash(String)} 用于在用户登录成功后判断是否需要透明升级为 PBKDF2。
 *
 * <p>所有比较均使用 {@link MessageDigest#isEqual(byte[], byte[])} 常量时间比较，
 * 避免通过响应时间差推断哈希前缀（计时攻击）。
 */
public class PasswordUtil {

    /** 算法标识（写入哈希串，便于将来平滑升级到 Argon2id 等） */
    public static final String ALGORITHM_ID = "pbkdf2-sha256";

    /** PBKDF2 迭代次数：OWASP 2023 对 HMAC-SHA256 的最低建议为 600_000，
     *  考虑到本项目为本地 CLI + 低配机器可用性，取 210_000（PBKDF2-HMAC-SHA256 常见工程下限）。
     *  可通过系统属性 mindflow.pbkdf2.iterations 覆盖（测试用）。 */
    public static final int DEFAULT_ITERATIONS = 210_000;

    private static final String PBKDF2_ALGORITHM = "PBKDF2WithHmacSHA256";
    private static final int SALT_LENGTH = 16;      // 128 bit
    private static final int KEY_LENGTH_BITS = 256; // 256 bit

    /** 旧版（SHA-256）格式的分隔符，仅用于兼容识别与校验 */
    private static final String LEGACY_SEPARATOR = ":";

    private static final SecureRandom RANDOM = new SecureRandom();

    /** 密码强度策略：最小长度 */
    public static final int MIN_PASSWORD_LENGTH = 8;
    /** 密码强度策略：最大长度（防止 DoS 型超长输入） */
    public static final int MAX_PASSWORD_LENGTH = 128;

    private PasswordUtil() {
        // 工具类不允许实例化
    }

    // ==================== 哈希 / 校验 ====================

    /**
     * 对密码进行加盐慢哈希（PBKDF2WithHmacSHA256）
     *
     * @param rawPassword 原始密码
     * @return "pbkdf2-sha256$iterations$salt$hash" 格式字符串
     */
    public static String hashPassword(String rawPassword) {
        return hashPassword(rawPassword, currentIterations());
    }

    /**
     * 指定迭代次数进行哈希（主要供测试使用，避免测试过慢）
     */
    public static String hashPassword(String rawPassword, int iterations) {
        if (rawPassword == null) {
            throw new IllegalArgumentException("密码不能为 null");
        }
        byte[] salt = new byte[SALT_LENGTH];
        RANDOM.nextBytes(salt);
        byte[] hash = pbkdf2(rawPassword.toCharArray(), salt, iterations);
        return ALGORITHM_ID + "$" + iterations + "$"
                + b64(salt) + "$" + b64(hash);
    }

    /**
     * 验证密码是否匹配（同时兼容 PBKDF2 新格式与 SHA-256 旧格式）
     *
     * @param rawPassword    用户输入的原始密码
     * @param storedPassword 数据库中存储的哈希串
     * @return 是否匹配
     */
    public static boolean verifyPassword(String rawPassword, String storedPassword) {
        if (rawPassword == null || storedPassword == null || storedPassword.isBlank()) {
            return false;
        }
        if (isPbkdf2Format(storedPassword)) {
            return verifyPbkdf2(rawPassword, storedPassword);
        }
        return verifyLegacySha256(rawPassword, storedPassword);
    }

    /**
     * 判断存储的哈希是否需要重新计算（旧格式，或迭代次数低于当前策略）。
     * 登录成功后调用，用于把老用户透明升级到最新算法。
     */
    public static boolean needsRehash(String storedPassword) {
        if (storedPassword == null || !isPbkdf2Format(storedPassword)) {
            return true;
        }
        String[] parts = storedPassword.split("\\$");
        try {
            int iterations = Integer.parseInt(parts[1]);
            return iterations < currentIterations();
        } catch (RuntimeException e) {
            return true;
        }
    }

    /**
     * 校验密码强度：长度 [8,128]，且至少包含字母与数字。
     *
     * @return null 表示通过；否则返回不通过的原因（可直接展示给用户）
     */
    public static String checkPasswordPolicy(String rawPassword) {
        if (rawPassword == null || rawPassword.length() < MIN_PASSWORD_LENGTH) {
            return "密码至少 " + MIN_PASSWORD_LENGTH + " 个字符";
        }
        if (rawPassword.length() > MAX_PASSWORD_LENGTH) {
            return "密码最多 " + MAX_PASSWORD_LENGTH + " 个字符";
        }
        boolean hasLetter = false;
        boolean hasDigit = false;
        for (int i = 0; i < rawPassword.length(); i++) {
            char c = rawPassword.charAt(i);
            if (Character.isLetter(c)) hasLetter = true;
            else if (Character.isDigit(c)) hasDigit = true;
        }
        if (!hasLetter || !hasDigit) {
            return "密码需同时包含字母和数字";
        }
        return null;
    }

    // ==================== 内部实现 ====================

    private static int currentIterations() {
        String override = System.getProperty("mindflow.pbkdf2.iterations");
        if (override != null) {
            try {
                int v = Integer.parseInt(override.trim());
                if (v > 0) return v;
            } catch (NumberFormatException ignored) {
                // 忽略非法覆盖值，使用默认
            }
        }
        return DEFAULT_ITERATIONS;
    }

    private static boolean isPbkdf2Format(String stored) {
        return stored.startsWith(ALGORITHM_ID + "$") && stored.split("\\$").length == 4;
    }

    private static boolean verifyPbkdf2(String rawPassword, String storedPassword) {
        String[] parts = storedPassword.split("\\$");
        try {
            int iterations = Integer.parseInt(parts[1]);
            byte[] salt = Base64.getDecoder().decode(parts[2]);
            byte[] expected = Base64.getDecoder().decode(parts[3]);
            byte[] actual = pbkdf2(rawPassword.toCharArray(), salt, iterations);
            return MessageDigest.isEqual(expected, actual); // 常量时间比较
        } catch (IllegalArgumentException | IndexOutOfBoundsException e) {
            return false;
        }
    }

    /**
     * 旧版 SHA-256 校验，仅用于兼容存量数据（登录成功后会被透明升级）
     */
    private static boolean verifyLegacySha256(String rawPassword, String storedPassword) {
        if (!storedPassword.contains(LEGACY_SEPARATOR)) {
            return false;
        }
        String[] parts = storedPassword.split(LEGACY_SEPARATOR, 2);
        String salt = parts[0];
        String expectedHash = parts[1];
        String actualHash = sha256Hex(salt + rawPassword);
        return MessageDigest.isEqual(
                expectedHash.getBytes(StandardCharsets.UTF_8),
                actualHash.getBytes(StandardCharsets.UTF_8));
    }

    private static byte[] pbkdf2(char[] password, byte[] salt, int iterations) {
        try {
            PBEKeySpec spec = new PBEKeySpec(password, salt, iterations, KEY_LENGTH_BITS);
            SecretKeyFactory factory = SecretKeyFactory.getInstance(PBKDF2_ALGORITHM);
            return factory.generateSecret(spec).getEncoded();
        } catch (NoSuchAlgorithmException | InvalidKeySpecException e) {
            throw new IllegalStateException("PBKDF2 计算失败: " + e.getMessage(), e);
        }
    }

    private static String sha256Hex(String input) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hashBytes = digest.digest(input.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(hashBytes.length * 2);
            for (byte b : hashBytes) {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 算法不可用", e);
        }
    }

    private static String b64(byte[] data) {
        return Base64.getEncoder().encodeToString(data);
    }
}
