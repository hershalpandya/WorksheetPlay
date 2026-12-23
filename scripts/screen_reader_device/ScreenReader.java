import android.app.UiAutomation;
import android.graphics.Point;
import android.os.SystemClock;
import android.view.Display;
import android.view.accessibility.AccessibilityNodeInfo;
import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * {@code uiautomator dump} that stays running: one screen for each line on standard input, ending
 * with the input. It is test tooling that {@code scripts/screen_reader.py} builds and pushes to a
 * device; no APK holds it.
 *
 * <p>It takes the same steps with the same classes as the platform's command: connect, wait for one
 * second without accessibility events (ten at most), then write the active window with {@code
 * AccessibilityNodeInfoDumper}. Those classes are not in the SDK, hence the reflection.
 *
 * <p>Protocol: {@code ready} once, then for each request the number of bytes on a line followed by
 * the XML. A size of 0 means the screen never became idle or could not be read.
 */
public final class ScreenReader {
  private static final long IDLE_MS = 1_000;
  private static final long MOST_MS = 10_000;

  public static void main(String[] args) throws Exception {
    File file = new File(args[0]);
    Class<?> wrapperClass = Class.forName("com.android.uiautomator.core.UiAutomationShellWrapper");
    Object wrapper = wrapperClass.getConstructor().newInstance();
    wrapperClass.getMethod("connect").invoke(wrapper);
    try {
      wrapperClass.getMethod("setCompressedLayoutHierarchy", boolean.class).invoke(wrapper, false);
      UiAutomation automation =
          (UiAutomation) wrapperClass.getMethod("getUiAutomation").invoke(wrapper);
      serve(automation, file);
    } finally {
      wrapperClass.getMethod("disconnect").invoke(wrapper);
      file.delete();
    }
    System.exit(0);
  }

  private static void serve(UiAutomation automation, File file) throws Exception {
    BufferedReader requests =
        new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
    reply("ready\n", new byte[0]);
    while (requests.readLine() != null) {
      byte[] xml = dump(automation, file);
      reply(xml.length + "\n", xml);
    }
  }

  private static byte[] dump(UiAutomation automation, File file) throws Exception {
    file.delete();
    // A new process has seen no events, so it always waits a whole idle period from now. Sleeping
    // one first keeps that: the quiet second must lie after the request, not before it.
    SystemClock.sleep(IDLE_MS);
    try {
      automation.waitForIdle(IDLE_MS, MOST_MS - IDLE_MS);
    } catch (java.util.concurrent.TimeoutException busy) {
      return new byte[0];
    }
    // A new process has no cached nodes either.
    UiAutomation.class.getMethod("clearCache").invoke(automation);
    AccessibilityNodeInfo root = automation.getRootInActiveWindow();
    if (root == null) return new byte[0];
    Class<?> displays = Class.forName("android.hardware.display.DisplayManagerGlobal");
    Object global = displays.getMethod("getInstance").invoke(null);
    Display display =
        (Display)
            displays.getMethod("getRealDisplay", int.class).invoke(global, Display.DEFAULT_DISPLAY);
    Point size = new Point();
    display.getRealSize(size);
    Class.forName("com.android.uiautomator.core.AccessibilityNodeInfoDumper")
        .getMethod(
            "dumpWindowToFile",
            AccessibilityNodeInfo.class,
            File.class,
            int.class,
            int.class,
            int.class)
        .invoke(null, root, file, display.getRotation(), size.x, size.y);
    return file.exists() ? Files.readAllBytes(file.toPath()) : new byte[0];
  }

  private static void reply(String line, byte[] body) throws IOException {
    OutputStream out = System.out;
    out.write(line.getBytes(StandardCharsets.UTF_8));
    out.write(body);
    out.flush();
  }
}
