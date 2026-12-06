import java.util.function.Supplier;
import org.apache.commons.io.IOCase;

public class IoCaseProbe {
    private static void emit(IOCase mode, String scenario, String left, String right, int offset) {
        observe(mode, scenario, "equals", () -> mode.checkEquals(left, right));
        observe(mode, scenario, "index", () -> mode.checkIndexOf(left, offset, right));
    }

    private static void observe(IOCase mode, String scenario, String api, Supplier<?> call) {
        Object result;
        try {
            result = call.get();
        } catch (NullPointerException error) {
            result = "NullPointerException";
        }
        System.out.printf("%s,%s,%s,%s%n", mode.name(), scenario, api, result);
    }

    public static void main(String[] args) {
        for (IOCase mode : new IOCase[]{IOCase.SENSITIVE, IOCase.INSENSITIVE}) {
            emit(mode, "both_null", null, null, 0);
            emit(mode, "null_text", null, "abc", 0);
            emit(mode, "null_search", "abc", null, 0);
            emit(mode, "mixed_case_exact", "AbC", "abc", 0);
            emit(mode, "offset_hit", "abcAbC", "abc", 1);
            emit(mode, "offset_miss", "abc", "abc", 1);
        }
    }
}
