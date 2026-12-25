package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

/**
 * The page header, built without {@link MainActivity}: who is playing shows beside the app's name,
 * and only when a child is playing.
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35, qualifiers = "fr-w1280dp-h800dp-land")
public final class PageHeaderTest {
  private static final String APP_NAME = "Nom de l’application";

  @Rule public final TestHooks hooks = new TestHooks();

  private final AtomicInteger changes = new AtomicInteger();

  private PageHeader header(ScreenRig rig) {
    PageHeader header =
        new PageHeader(
            rig.activity,
            rig.views,
            rig.pictures,
            rig.host.speakers,
            APP_NAME,
            () -> {},
            changes::incrementAndGet);
    header.addNameRow(rig.content);
    return header;
  }

  @Test
  public void theChildsNameShowsAndChangingChildCallsBack() throws Exception {
    ScreenRig rig = new ScreenRig();
    rig.host.localData.addChild("Léa");

    header(rig).addChild(rig.content, rig.host.localData.children().get(0));

    assertTrue(rig.hasText(APP_NAME));
    assertTrue(rig.hasText(rig.activity.getString(R.string.playing_for, "Léa")));
    rig.tap(rig.activity.getString(R.string.change_child));
    assertEquals(1, changes.get());
  }

  @Test
  public void withoutAChildOnlyTheAppsNameShows() throws Exception {
    ScreenRig rig = new ScreenRig();

    header(rig).addChild(rig.content, null);

    assertTrue(rig.hasText(APP_NAME));
    assertFalse(rig.hasText(rig.activity.getString(R.string.change_child)));
    assertEquals(1, rig.content.getChildCount());
  }
}
