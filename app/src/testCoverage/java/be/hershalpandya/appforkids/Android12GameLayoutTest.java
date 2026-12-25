package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_TILES;

import java.util.List;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.ParameterizedRobolectricTestRunner;
import org.robolectric.ParameterizedRobolectricTestRunner.Parameters;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * The game screens on Android 12, the family tablet's version, at the tablet size and text sizes.
 *
 * <p>Android 14 and later scale large text less than the font scale (a 34sp heading grows about 1.3
 * times at 200%), so the SDK 35 screenshots understate the tablet, where text grows the full 2
 * times. These checks record no screenshots: they fail on layout and accessibility faults, and on a
 * game control that needs scrolling to reach. At the largest display size a scroll is allowed
 * (#210), and at the tablet's maximum zoom (360 dpi, about 889×533 dp, #238), where the selected
 * word stays visible.
 */
@RunWith(ParameterizedRobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 31)
public final class Android12GameLayoutTest {
  @Rule public final TestHooks hooks = new TestHooks();

  @Parameters(name = "{0}")
  public static List<Object[]> devices() {
    return List.of(
        new Object[] {Device.TABLET_100},
        new Object[] {Device.TABLET_130},
        new Object[] {Device.TABLET_200},
        new Object[] {Device.TABLET_LARGEST},
        new Object[] {Device.TABLET_MAX_ZOOM});
  }

  private final Device device;
  private final AppScreens app;

  public Android12GameLayoutTest(Device device) {
    this.device = device;
    app = new AppScreens(device);
  }

  /** Every label on the first screen, except at the largest display size, where a scroll may do. */
  private AppScreens first(String... labels) {
    return device == Device.TABLET_LARGEST || device == Device.TABLET_MAX_ZOOM
        ? app
        : app.onFirstScreen(labels);
  }

  @Before
  public void open() {
    app.launch().addChild("Zoe").tap("Zoe");
  }

  @Test
  public void p1Game() {
    app.tap(P1_GAME);
    first("Jouer").checkLayout("p1-instructions");
    app.tap("Jouer");
    first("3", "4", "5").checkLayout("p1-round");
    app.tap("4");
    first("Suivant").checkLayout("p1-right-answer");
    app.tap("Suivant").tap("5");
    first("5", "7", "6").checkLayout("p1-wrong-answer");
    app.tap("6").tap("Suivant").tap("8");
    first("Terminer").checkLayout("p1-last");
    app.tap("Terminer");
    first("Rejouer").checkLayout("results");
  }

  @Test
  public void p3Game() {
    app.tap(P3_GAME);
    first("Jouer").checkLayout("p3-instructions");
    app.tap("Jouer");
    first(P3_TILES).checkLayout("p3-round");
    app.tap("content");
    app.textOnFirstScreen("Mot choisi : content");
    first(P3_TILES).checkLayout("p3-selected-tile");
    app.tap("débuter");
    first(P3_TILES).checkLayout("p3-wrong-match");
    app.tap("heureux").tap("commencer").tap("débuter").tap("joli").tap("beau");
    first("Terminer").checkLayout("p3-all-matched");
    app.tap("Terminer");
    first("Rejouer").checkLayout("results");
  }
}
