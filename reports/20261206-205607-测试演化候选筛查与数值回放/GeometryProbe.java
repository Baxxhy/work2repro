import java.lang.reflect.InvocationTargetException;
import org.hipparchus.geometry.spherical.oned.S1Point;
import org.hipparchus.geometry.spherical.twod.S2Point;

public class GeometryProbe {
    private static String ieeeEquals(Object a, Object b) throws ReflectiveOperationException {
        try {
            return a.getClass().getMethod("equalsIeee754", Object.class).invoke(a, b).toString();
        } catch (NoSuchMethodException e) {
            return "unavailable";
        } catch (InvocationTargetException e) {
            throw new IllegalStateException(e.getCause());
        }
    }

    private static void emit(String type, String scenario, Object a, Object b)
            throws ReflectiveOperationException {
        System.out.printf("%s,%s,%s,%s%n", type, scenario, a.equals(b), ieeeEquals(a, b));
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        S1Point s1NaN = new S1Point(Double.NaN);
        emit("S1Point", "same_object_nan", s1NaN, s1NaN);
        emit("S1Point", "distinct_objects_nan", s1NaN, new S1Point(Double.NaN));
        emit("S1Point", "one_nan", new S1Point(1), s1NaN);
        emit("S1Point", "finite_equal", new S1Point(1), new S1Point(1));
        emit("S1Point", "finite_unequal", new S1Point(1), new S1Point(2));

        S2Point s2NaN = new S2Point(Double.NaN, 1);
        emit("S2Point", "same_object_nan", s2NaN, s2NaN);
        emit("S2Point", "distinct_objects_nan", s2NaN, new S2Point(Double.NaN, 1));
        emit("S2Point", "one_nan", new S2Point(1, 1), s2NaN);
        emit("S2Point", "finite_equal", new S2Point(1, 1), new S2Point(1, 1));
        emit("S2Point", "finite_unequal", new S2Point(1, 1), new S2Point(2, 1));
    }
}
