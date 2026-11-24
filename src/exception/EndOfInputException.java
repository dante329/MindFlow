package exception;

/**
 * 输入流结束异常
 *
 * <p>标准输入被关闭或耗尽（EOF）时抛出，例如管道输入跑完、Ctrl+D、
 * 自动化脚本喂完预设指令。上层据此<b>优雅退出</b>，
 * 而不是在「读不到输入 → 返回空串 → 重新提示」的循环里空转刷满 CPU。
 */
public class EndOfInputException extends BusinessException {

    public EndOfInputException() {
        super("END_OF_INPUT", "输入已结束");
    }
}
