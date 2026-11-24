package exception;

/**
 * 数据访问层异常
 *
 * <p>DAO 层捕获 {@link java.sql.SQLException} 后统一转换为本异常，
 * 目的是：
 * <ol>
 *   <li>把底层 SQL 细节（表名、字段、驱动信息）与用户可见消息隔离，避免信息泄露；</li>
 *   <li>让上层（Service / Main）可以区分「业务错误」与「基础设施错误」并分别处理。</li>
 * </ol>
 *
 * <p>{@link #getMessage()} 返回面向用户的模糊描述，
 * 详细原因通过 {@link #getCause()} 保留给日志。
 */
public class DataAccessException extends RuntimeException {

    private final String detail;

    public DataAccessException(String operation, String detail, Throwable cause) {
        super("数据操作失败（" + operation + "），请稍后重试或联系管理员", cause);
        this.detail = detail;
    }

    public DataAccessException(String operation, Throwable cause) {
        this(operation, cause == null ? "unknown" : cause.getMessage(), cause);
    }

    /**
     * 供日志记录使用的详细信息（不直接展示给终端用户）
     */
    public String getDetail() {
        return detail;
    }
}
