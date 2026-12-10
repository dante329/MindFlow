package strategy;

import model.FillBlankQuestion;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 填空题判分策略单元测试
 */
class FillBlankGradingTest {

    private FillBlankGrading grading;

    @BeforeEach
    void setUp() {
        grading = new FillBlankGrading();
    }

    @Test
    void singleBlankCorrectShouldReturnTrue() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "Java的父类是___", "Object");
        assertTrue(grading.grade(q, "Object"));
    }

    @Test
    void singleBlankCaseInsensitiveShouldPass() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "Java的父类是___", "Object");
        assertTrue(grading.grade(q, "object"));
    }

    @Test
    void singleBlankWrongShouldReturnFalse() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "Java的父类是___", "Object");
        assertFalse(grading.grade(q, "String"));
    }

    @Test
    void multiBlankAllCorrectShouldReturnTrue() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"马克思主义\",\"2\":\"毛泽东思想\"}");
        assertTrue(grading.grade(q, "马克思主义;毛泽东思想"));
    }

    @Test
    void multiBlankPartialWrongShouldReturnFalse() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"马克思主义\",\"2\":\"毛泽东思想\"}");
        assertFalse(grading.grade(q, "马克思主义;邓小平理论"));
    }

    @Test
    void multiBlankMissingAnswerShouldReturnFalse() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"马克思主义\",\"2\":\"毛泽东思想\"}");
        assertFalse(grading.grade(q, "马克思主义"));
    }

    @Test
    void nullUserAnswerShouldReturnFalse() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "填空", "Object");
        assertFalse(grading.grade(q, null));
    }

    @Test
    void typeCodeShouldBeFILL_BLANK() {
        assertEquals("FILL_BLANK", grading.getTypeCode());
    }

    // ==================== 本轮修复的回归测试 ====================

    @Test
    void valueContainingCommaShouldBeGradedCorrectly() {
        // 旧实现用 split(",") 拆 JSON，会把 "A,B" 拆坏导致永远判错
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"A,B\",\"2\":\"C\"}");
        assertTrue(grading.grade(q, "A,B;C"));
        assertFalse(grading.grade(q, "A;B;C"));
    }

    @Test
    void valueContainingColonShouldBeGradedCorrectly() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"f(x): x>0\",\"2\":\"y\"}");
        assertTrue(grading.grade(q, "f(x): x>0;y"));
    }

    @Test
    void alternativeAnswersSeparatedBySlashShouldAllPass() {
        // 示例题库中存在 "rains / should rain / were to rain" 这类等价答案
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"rains / should rain\",\"2\":\"would be put / will be put\"}");
        assertTrue(grading.grade(q, "rains;would be put"));
        assertTrue(grading.grade(q, "should rain;will be put"));
        assertFalse(grading.grade(q, "rain;would be put"));
    }

    @Test
    void singleBlankAlternativeAnswerShouldPass() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "填空", "start / should start");
        assertTrue(grading.grade(q, "should start"));
        assertTrue(grading.grade(q, "START"));
        assertFalse(grading.grade(q, "started"));
    }

    @Test
    void anyOfThreeAlternativesForOneBlankShouldPass() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"rains / should rain / were to rain\"}");
        for (String answer : new String[]{"rains", "should rain", "were to rain"}) {
            assertTrue(grading.grade(q, answer), answer);
        }
        assertFalse(grading.grade(q, "rain"));
        assertFalse(grading.grade(q, "should"));
    }

    @Test
    void everyCombinationOfThreeAndTwoAlternativesShouldPass() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"rains / should rain / were to rain\",\"2\":\"would be put / will be put\"}");
        for (String first : new String[]{"rains", "should rain", "were to rain"}) {
            for (String second : new String[]{"would be put", "will be put"}) {
                assertTrue(grading.grade(q, first + ";" + second), first + ";" + second);
            }
        }
        assertFalse(grading.grade(q, "rains"));
        assertFalse(grading.grade(q, "will be put"));
        assertFalse(grading.grade(q, "rains;wrong"));
        assertFalse(grading.grade(q, "wrong;will be put"));
    }

    @Test
    void optionalShouldInExistingQuestionsShouldAcceptBothForms() {
        for (String verb : new String[]{"start", "attend"}) {
            FillBlankQuestion q = new FillBlankQuestion(1, 2, "填空",
                    "{\"1\":\"(should) " + verb + "\"}");
            assertTrue(grading.grade(q, verb));
            assertTrue(grading.grade(q, "should " + verb));
            assertFalse(grading.grade(q, verb + "ed"));
            assertFalse(grading.grade(q, "should"));
            assertTrue(grading.getCorrectAnswerDisplay(q).contains(verb + " / should " + verb + "（任选一个）"));
        }
    }

    @Test
    void fullWidthSeparatorsAndRepeatedWhitespaceShouldPass() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"rains／should rain／were to rain\",\"2\":\"would be put／will be put\"}");
        assertTrue(grading.grade(q, "  SHOULD　 RAIN ； WILL  BE\tPUT　"));
        assertTrue(grading.grade(q, "were to rain;would be put"));
        assertFalse(grading.grade(q, "rains；"));
    }

    @Test
    void optionalShouldShouldNotChangeMathematicalParentheses() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空", "eˣ(sinx + cosx)");
        assertTrue(grading.grade(q, "eˣ(sinx + cosx)"));
        assertFalse(grading.grade(q, "eˣ"));
    }

    @Test
    void extraUserBlanksShouldNotBreakGrading() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"1\":\"a\",\"2\":\"b\"}");
        assertTrue(grading.grade(q, "a;b;"));
    }

    @Test
    void emptyUserAnswerShouldReturnFalse() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "填空", "Object");
        assertFalse(grading.grade(q, ""));
        assertFalse(grading.grade(q, "   "));
    }

    @Test
    void answerDisplayShouldListEveryBlankInOrder() {
        FillBlankQuestion q = new FillBlankQuestion(1, 3, "填空",
                "{\"2\":\"第二空\",\"1\":\"第一空\",\"10\":\"第十空\"}");
        String display = grading.getCorrectAnswerDisplay(q);
        assertTrue(display.contains("第1空: 第一空"), display);
        assertTrue(display.contains("第2空: 第二空"), display);
        assertTrue(display.contains("第10空: 第十空"), display);
        // 顺序应为 1 → 2 → 10（数字序而非字典序）
        assertTrue(display.indexOf("第1空") < display.indexOf("第2空"));
        assertTrue(display.indexOf("第2空") < display.indexOf("第10空"));
    }

    @Test
    void malformedJsonAnswerShouldFallBackToPlainCompare() {
        FillBlankQuestion q = new FillBlankQuestion(1, 2, "填空", "{\"1\":\"未闭合");
        // 解析失败时按整串文本比较，不抛异常
        assertFalse(grading.grade(q, "未闭合"));
        assertTrue(grading.grade(q, "{\"1\":\"未闭合"));
    }
}
