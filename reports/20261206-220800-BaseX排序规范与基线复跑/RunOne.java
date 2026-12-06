import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;
import org.junit.runner.notification.Failure;

public final class RunOne {
  public static void main(String[] args) throws Exception {
    Result result = new JUnitCore().run(Request.method(Class.forName(args[0]), "sort"));
    for (Failure failure : result.getFailures()) {
      System.out.println(failure.getMessage());
    }
    System.out.printf("tests=%d failures=%d%n", result.getRunCount(), result.getFailureCount());
    System.exit(result.wasSuccessful() && result.getRunCount() == 1 ? 0 : 1);
  }
}
