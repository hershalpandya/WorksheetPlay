package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertTrue;

import android.graphics.Bitmap;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/** The look keeps the agreed contrast rules (R2 in docs/proposed-visual-direction.md). */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
public final class LookTest {
  private static final double TEXT = 4.5;
  private static final double LARGE_TEXT_OR_EDGE = 3.0;
  private static final int WHITE = 0xffffffff;

  @Test
  public void theLookKeepsTheContrastRules() {
    List<String> faults = new ArrayList<>();
    Look.Palette c = Look.COLORS;
    need(faults, "words on panels", c.ink(), c.surface(), TEXT);
    need(faults, "words in the play area", c.ink(), c.task(), TEXT);
    need(faults, "words on the waiting tiles", c.ink(), c.waiting(), TEXT);
    need(faults, "words on the backdrop colour", c.onPage(), c.page(), TEXT);
    need(faults, "the app name", c.brand(), c.page(), TEXT);
    // Main buttons use 26sp text or larger.
    need(faults, "main button words", c.onPrimary(), c.primary(), LARGE_TEXT_OR_EDGE);
    need(faults, "button edges on panels", c.edge(), c.surface(), LARGE_TEXT_OR_EDGE);
    need(faults, "matched words", c.goodInk(), c.goodSoft(), TEXT);
    need(faults, "matched tile edges", c.goodDepth(), c.goodSoft(), LARGE_TEXT_OR_EDGE);
    need(faults, "the right answer's number", WHITE, c.good(), LARGE_TEXT_OR_EDGE);
    need(faults, "the chosen word", WHITE, c.selection(), TEXT);
    need(faults, "the mathematics label", WHITE, c.mathematics(), TEXT);
    need(faults, "the language label", WHITE, c.language(), TEXT);
    need(faults, "a retry hint", c.ink(), Look.ATTENTION, TEXT);
    need(faults, "a retry card's edge", Look.ATTENTION_EDGE, Look.ATTENTION, 3.0);
    assertTrue(String.join("\n", faults), faults.isEmpty());
  }

  @Test
  public void allNineClaySpritesExistAndDecodeAsBitmaps() {
    Pictures pictures = new Pictures(RuntimeEnvironment.getApplication().getAssets());
    List<String> paths =
        List.of(
            Look.basket(0),
            Look.basket(1),
            Look.basket(2),
            Look.mascotCurious(),
            Look.mascotProud(),
            Look.subjectMedallion(null),
            Look.subjectMedallion("mathematics"),
            Look.subjectMedallion("french"),
            Look.subjectMedallion("science"));
    assertEquals(Look.basket(0), Look.basket(3));
    assertEquals(Look.basket(2), Look.basket(-1));
    assertEquals(Look.subjectMedallion(null), Look.subjectMedallion(""));
    assertEquals(Look.subjectMedallion("french"), Look.subjectMedallion("language"));
    for (String path : paths) {
      Bitmap bitmap = pictures.get(path);
      assertNotNull("Expected clay sprite bitmap at " + path, bitmap);
      assertTrue("Empty width for " + path, bitmap.getWidth() > 0);
      assertTrue("Empty height for " + path, bitmap.getHeight() > 0);
    }
  }

  @Test
  public void allAvatarAccentsKeepTheContrastRules() {
    List<String> faults = new ArrayList<>();
    Look.Palette c = Look.COLORS;
    assertEquals(12, Avatars.ALL.size());
    for (Avatars.Avatar avatar : Avatars.ALL) {
      need(
          faults,
          avatar.id() + " accent on tint",
          avatar.accentColor(),
          avatar.accentTint(),
          LARGE_TEXT_OR_EDGE);
      need(
          faults,
          avatar.id() + " accent on surface",
          avatar.accentColor(),
          c.surface(),
          LARGE_TEXT_OR_EDGE);
      need(faults, "ink on " + avatar.id() + " tint", c.ink(), avatar.accentTint(), TEXT);
    }
    assertEquals(Avatars.DEFAULT_ACCENT, Avatars.accentColor(null));
    assertEquals(Avatars.DEFAULT_TINT, Avatars.accentTint(null));
    assertEquals(Avatars.DEFAULT_ACCENT, Avatars.accentColor("unknown-avatar"));
    assertEquals(Avatars.DEFAULT_TINT, Avatars.accentTint("unknown-avatar"));
    need(
        faults,
        "default avatar accent on tint",
        Avatars.DEFAULT_ACCENT,
        Avatars.DEFAULT_TINT,
        LARGE_TEXT_OR_EDGE);
    need(
        faults,
        "default avatar accent on surface",
        Avatars.DEFAULT_ACCENT,
        c.surface(),
        LARGE_TEXT_OR_EDGE);
    need(faults, "ink on default avatar tint", c.ink(), Avatars.DEFAULT_TINT, TEXT);
    assertTrue(String.join("\n", faults), faults.isEmpty());
  }

  @Test
  public void stampsMapAllSixteenTopicsSubjectsAndBundledGames() throws Exception {
    assertEquals(16, Stamps.ALL.size());
    Set<String> reached = new HashSet<>();
    List<List<GameDefinition.Classification>> cases =
        List.of(
            cls("mathematics", "counting"),
            cls("mathematics", "numbers"),
            cls("mathematics", "splitting"),
            cls("mathematics", "addition-subtraction"),
            cls("mathematics", "sums"),
            cls("mathematics", "multiplication"),
            cls("mathematics", "fractions"),
            cls("mathematics", "time"),
            cls("mathematics", "unknown-topic"),
            cls("french", "sounds-letters"),
            cls("language", "reading"),
            cls("french", "syllables"),
            cls("french", "synonyms"),
            cls("french", "conjugation"),
            cls("french", "singular-plural"),
            cls("french", "masculine-feminine"),
            cls("french", "figurative-meaning"),
            cls("french", "unknown-topic"),
            cls("language", "unknown-topic"),
            cls("science", "solar-system"),
            cls("science", "unknown-topic"),
            cls("discovery", "unknown-topic"),
            cls("other", "unknown-topic"));
    for (List<GameDefinition.Classification> classifications : cases) {
      reached.add(Stamps.stampName(classifications));
    }
    assertEquals("discovery", Stamps.stampName((GameDefinition) null));
    assertEquals("discovery", Stamps.stampName(List.of()));
    assertEquals("language", Stamps.stampName(cls("french", "unknown-topic")));
    assertEquals("language", Stamps.stampName(cls("language", "unknown-topic")));
    assertEquals("discovery", Stamps.stampName(cls("science", "unknown-topic")));
    assertEquals("discovery", Stamps.stampName(cls("discovery", "unknown-topic")));
    assertEquals(new HashSet<>(Stamps.ALL), reached);

    for (GameDefinition game : GameDefinition.loadCatalogue(RuntimeEnvironment.getApplication())) {
      String name = Stamps.stampName(game);
      assertTrue("Unknown stamp " + name + " for " + game.id, Stamps.ALL.contains(name));
      assertEquals("art/argile/stamp-" + name + ".webp", Stamps.path(game));
    }
  }

  @Test
  public void upperPrimaryStartsAtFourthYear() {
    for (int i = 0; i < AppProfile.GRADES.size(); i++) {
      String grade = AppProfile.GRADES.get(i);
      if (i < 3) assertFalse("Expected lower primary for " + grade, Look.isUpperPrimary(grade));
      else assertTrue("Expected upper primary for " + grade, Look.isUpperPrimary(grade));
    }
    assertFalse(Look.isUpperPrimary(null));
    assertFalse(Look.isUpperPrimary("unknown"));
  }

  @Test
  public void allTwentyOneNewClayAssetsExistAndDecodeAsBitmaps() {
    Pictures pictures = new Pictures(RuntimeEnvironment.getApplication().getAssets());
    List<String> paths = new ArrayList<>();
    paths.add(Look.backdropStudio());
    paths.add(Look.backdropCarnet());
    paths.add(Look.emblemFinishFlower());
    paths.add(Look.emblemWreath());
    paths.add(Look.emblemRibbon());
    for (String stamp : Stamps.ALL) {
      paths.add("art/argile/stamp-" + stamp + ".webp");
    }
    assertEquals(21, paths.size());
    for (String path : paths) {
      Bitmap bitmap = pictures.get(path);
      assertNotNull("Expected clay asset bitmap at " + path, bitmap);
      assertTrue("Empty width for " + path, bitmap.getWidth() > 0);
      assertTrue("Empty height for " + path, bitmap.getHeight() > 0);
    }
  }

  private static List<GameDefinition.Classification> cls(String subject, String topic) {
    return List.of(
        new GameDefinition.Classification(subject, List.of(topic), subject, List.of(topic)));
  }

  private static void need(
      List<String> faults, String what, int foreground, int background, double ratio) {
    double actual = Look.contrast(foreground, background);
    if (actual < ratio) {
      faults.add(String.format("%s at %.2f:1, needs %.1f:1", what, actual, ratio));
    }
  }
}
