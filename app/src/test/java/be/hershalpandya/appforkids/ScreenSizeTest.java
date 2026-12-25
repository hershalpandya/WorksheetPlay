package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

/** Each layout limit holds on both of its sides. */
public final class ScreenSizeTest {
  private static ScreenSize size(int width, int height, float text) {
    return new ScreenSize(width, height, text, width > height);
  }

  @Test
  public void widthDecidesTheLayout() {
    assertFalse(size(839, 800, 1).wide());
    assertTrue(size(840, 800, 1).wide());
    assertFalse(size(1099, 800, 1).extraWide());
    assertTrue(size(1100, 800, 1).extraWide());
    assertTrue(size(899, 800, 1).speakerUnderWord());
    assertFalse(size(900, 800, 1).speakerUnderWord());
  }

  @Test
  public void aBoardAtExactly1000DpScrollsItsCardsButNotItsWords() {
    assertTrue(size(999, 600, 1).matchingWordsScroll());
    assertFalse(size(1000, 600, 1).matchingWordsScroll());
    assertTrue(size(1000, 600, 1).sortingCardsScroll());
    assertFalse(size(1001, 600, 1).sortingCardsScroll());
  }

  @Test
  public void onlyAWideTallScreenAtNormalTextIsRoomy() {
    assertTrue(size(1333, 700, 1.29f).roomy());
    assertFalse(size(1333, 699, 1).roomy());
    assertFalse(size(1333, 800, 1.3f).roomy());
    assertFalse(size(839, 800, 1).roomy());
  }

  @Test
  public void aZoomedTabletWithDoubledTextIsCramped() {
    assertTrue(size(1000, 600, 1.5f).cramped());
    assertFalse(size(1001, 600, 1.5f).cramped());
    assertFalse(size(1000, 600, 1.49f).cramped());
  }

  @Test
  public void namesBecomeTabsOnlyWhileTheyFit() {
    assertTrue(size(360, 800, 1).fitsTabs(2));
    assertFalse(size(479, 800, 1).fitsTabs(3));
    assertTrue(size(480, 800, 1).fitsTabs(3));
    assertFalse(size(1333, 800, 1).fitsTabs(4));
    assertFalse(size(1333, 800, 1.3f).fitsTabs(2));
  }

  @Test
  public void pagesStopGrowing() {
    assertEquals(411, size(411, 900, 1).fullWidth());
    assertEquals(720, size(800, 1280, 1).fullWidth());
    assertEquals(1000, size(1000, 600, 1).fullWidth());
    assertEquals(1200, size(1333, 800, 1).fullWidth());
    assertEquals(720, size(1333, 800, 1).readingWidth());
  }
}
