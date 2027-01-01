package be.hershalpandya.appforkids;

import static be.hershalpandya.appforkids.AppScreens.P1_GAME;
import static be.hershalpandya.appforkids.AppScreens.P3_GAME;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;
import static org.robolectric.Shadows.shadowOf;

import android.content.Context;
import android.graphics.drawable.Drawable;
import android.os.Looper;
import java.time.Duration;
import java.util.List;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import org.robolectric.annotation.GraphicsMode;

/**
 * A 🔊 beside each play-loop text and control that has an approved clip, outside the control, so a
 * non-reader can hear one button at a time (#75).
 */
@RunWith(RobolectricTestRunner.class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = 35)
public final class ReadAloudSpeakersTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private final AppScreens app = new AppScreens(Device.TABLET_100);

  @Before
  public void open() {
    app.launch();
  }

  @Test
  public void chooserHasOneSpeakerPerApprovedText() {
    assertEquals(
        List.of(
            "Qui va jouer\u202F?",
            "Demande à un parent d’ajouter un enfant.",
            "Ajouter un enfant",
            "Espace parents"),
        app.speakers());
    app.speakerBeside("Ajouter un enfant").speakerBeside("Qui va jouer\u202F?");
  }

  @Test
  public void tappingASpeakerNeverPressesItsButton() {
    app.tapSpeaker("Ajouter un enfant").noDialogOpen().tapSpeaker("Espace parents").noDialogOpen();
  }

  @Test
  public void childNamesAndUnrecordedTextsHaveNoSpeaker() {
    app.addChild("Zoe");
    assertEquals(
        List.of("Qui va jouer\u202F?", "Ajouter un enfant", "Espace parents"), app.speakers());
    app.tap("Zoe");
    assertEquals(
        List.of("Changer d’enfant", "Les jeux", "Mon carnet", "Filtres", P1_GAME, P3_GAME),
        app.speakers());
    app.speakerBeside("Mon carnet").speakerBeside(P1_GAME);
    app.tap("Mon carnet");
    assertEquals(
        List.of("Carnet de découvertes", "Tes jeux terminés apparaitront ici."), app.speakers());
    app.speakerBeside("Carnet de découvertes").speakerBeside("Tes jeux terminés apparaitront ici.");
  }

  @Test
  public void instructionsAndRound() {
    app.addChild("Zoe").tap("Zoe").tap(P1_GAME);
    assertEquals(
        List.of(
            P1_GAME,
            "Compte les étoiles. Touche le bon nombre.",
            "Exemple\u00A0: ★ ★ ★ = 3",
            "Jouer",
            "Retour au catalogue"),
        app.speakers());
    app.speakerBeside("Exemple\u00A0: ★ ★ ★ = 3").speakerBeside("Jouer").tap("Jouer");
    assertEquals(List.of("Retour au catalogue"), app.speakers());
    assertTrue(app.speaker("Retour au catalogue").isEnabled());
    app.tap("4");
    // The way out is in the left pane on the tablet, the answers in the right one.
    assertEquals(List.of("Retour au catalogue", "Suivant"), app.speakers());
  }

  @Test
  public void atelierFractionWorkedExampleHasApprovedAudio() {
    Context context = RuntimeEnvironment.getApplication();
    ReadAloudPlayer player = new ReadAloudPlayer(context, new InAppAudio(context.getAssets()));
    assertTrue(
        player.canPlay(
            List.of(
                new ReadAloudPlayer.Clip(
                    "game-l-atelier-des-fractions-worked-example",
                    "Une pomme est coupée en 4 parts égales. Les 4 quarts (4/4) refont la pomme"
                        + " entière."))));
  }

  @Test
  public void softSoundsToggleHasApprovedAudioClip() {
    Context context = RuntimeEnvironment.getApplication();
    ReadAloudPlayer player = new ReadAloudPlayer(context, new InAppAudio(context.getAssets()));
    assertTrue(
        player.canPlay(
            List.of(
                new ReadAloudPlayer.Clip(
                    ClipKeys.SOFT_SOUNDS, context.getString(R.string.soft_sounds)))));
  }

  @Test
  public void p3SpeakersUnlockFifteenSecondsAfterTheirTextAppears() {
    app.addChild("Zoe").tap("Zoe");
    assertTrue(app.speaker(P3_GAME).isEnabled());
    assertNull(app.speaker(P3_GAME).getForeground());

    app.tap(P3_GAME);
    assertFalse(app.speaker("Jouer").isEnabled());
    assertEquals(0, ringLevel("Jouer"));
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_500));
    assertEquals(5_000, ringLevel("Jouer"), 500);
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_499));
    assertFalse(app.speaker("Jouer").isEnabled());
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(1));
    assertTrue(app.speaker("Jouer").isEnabled());
    assertNull(app.speaker("Jouer").getForeground());

    app.tap("Jouer");
    assertFalse(app.speaker("Retour au catalogue").isEnabled());
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_500));
    app.tap("content");
    assertEquals(5_000, ringLevel("Retour au catalogue"), 500);
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_500));
    assertTrue(app.speaker("Retour au catalogue").isEnabled());

    app.tap("heureux");
    assertFalse(app.speaker("Touche un mot à gauche.").isEnabled());
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(15));
    assertTrue(app.speaker("Touche un mot à gauche.").isEnabled());
  }

  /** Redrawing more often holds up a software-rendered device; twice a second still fills. */
  @Test
  public void theWaitRingMovesTwiceASecond() {
    app.addChild("Zoe").tap("Zoe").tap(P3_GAME);
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(499));
    assertEquals(0, ringLevel("Jouer"));
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(1));
    assertEquals(333, ringLevel("Jouer"), 50);
  }

  @Test
  public void p3SpeakersFreezeTheirWaitWhilePaused() {
    app.addChild("Zoe").tap("Zoe").tap(P3_GAME);
    assertFalse(app.speaker("Jouer").isEnabled());

    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_500));
    assertEquals(5_000, ringLevel("Jouer"), 500);

    app.controller().pause();
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofSeconds(60));
    assertFalse(app.speaker("Jouer").isEnabled());
    assertEquals(5_000, ringLevel("Jouer"), 500);

    app.controller().resume();
    assertFalse(app.speaker("Jouer").isEnabled());
    assertEquals(5_000, ringLevel("Jouer"), 500);

    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(7_400));
    assertFalse(app.speaker("Jouer").isEnabled());
    shadowOf(Looper.getMainLooper()).idleFor(Duration.ofMillis(100));
    assertTrue(app.speaker("Jouer").isEnabled());
    assertNull(app.speaker("Jouer").getForeground());
  }

  @Test
  public void aParentCanTurnTheWaitOff() {
    String setting = "Attendre 15 secondes avant d’écouter (à partir de la P3)";
    app.addChild("Zoe").tap("Espace parents").passParentCheck().tap(setting).tap("Retour");
    app.tap("Zoe").tap(P3_GAME);
    assertTrue(app.speaker("Jouer").isEnabled());
    assertNull(app.speaker("Jouer").getForeground());

    app.tap("Retour au catalogue").tap("Changer d’enfant");
    app.tap("Espace parents").passParentCheck().tap(setting).tap("Retour");
    app.tap("Zoe").tap(P3_GAME);
    assertFalse(app.speaker("Jouer").isEnabled());
  }

  @Test
  public void p1SpeakersNeverWait() {
    app.addChild("Zoe").tap("Zoe").tap(P1_GAME);
    assertTrue(app.speaker("Jouer").isEnabled());
    assertNull(app.speaker("Jouer").getForeground());
  }

  private int ringLevel(String label) {
    Drawable ring = app.speaker(label).getForeground();
    assertTrue(ring instanceof ReadAloudSpeakers.WaitRing);
    return ring.getLevel();
  }

  @Test
  public void matchingSpeakersFollowTheBoard() {
    app.addChild("Zoe").tap("Zoe").tap(P3_GAME).tap("Jouer");
    assertEquals(List.of("Retour au catalogue", "Touche un mot à gauche."), app.speakers());
    app.tap("content");
    assertEquals(List.of("Retour au catalogue"), app.speakers());
    app.tap("heureux").tap("commencer").tap("débuter").tap("joli").tap("beau");
    assertEquals(List.of("Terminer", "Retour au catalogue"), app.speakers());
    app.tap("Terminer");
    assertEquals(
        List.of("Partie terminée\u202F!", "Rejouer", "Retour au catalogue"), app.speakers());
  }

  @Test
  public void filterScreensShowASpeakerOnlyForRecordedTexts() {
    app.addChild("Zoe").tap("Zoe").tapStartingWith("Filtres");
    assertEquals(
        List.of(
            "Filtres",
            "Année\u00A0: Toutes",
            "Matière\u00A0: Toutes",
            "Sujet\u00A0: Tous",
            "Retour au catalogue"),
        app.speakers());
    app.tapStartingWith("Année");
    assertEquals(
        List.of("Année", "Toutes les années", "P1", "P3", "Retour aux filtres"), app.speakers());
    app.tap("P1").tapStartingWith("Filtres").speakerBeside("Année\u00A0: P1");
    app.tapStartingWith("Année")
        .tap("P3")
        .tapStartingWith("Filtres")
        .speakerBeside("Année\u00A0: P3");
    // Choices narrow each other, so the year is cleared to offer both subjects again.
    app.tapStartingWith("Année").tap("Toutes les années").tapStartingWith("Filtres");
    app.tapStartingWith("Matière");
    assertEquals(
        List.of(
            "Matière", "Toutes les matières", "Mathématiques", "Français", "Retour aux filtres"),
        app.speakers());
    app.tap("Mathématiques")
        .tapStartingWith("Filtres")
        .speakerBeside("Matière\u00A0: Mathématiques");
    app.tapStartingWith("Matière")
        .tap("Français")
        .tapStartingWith("Filtres")
        .speakerBeside("Matière\u00A0: Français");
    // Likewise the subject is cleared to offer both topics.
    app.tapStartingWith("Matière").tap("Toutes les matières").tapStartingWith("Filtres");
    app.tapStartingWith("Sujet");
    assertEquals(
        List.of("Sujet", "Tous les sujets", "Compter", "Mots de même sens", "Retour aux filtres"),
        app.speakers());
    app.tap("Compter").tapStartingWith("Filtres").speakerBeside("Sujet\u00A0: Compter");
    app.tapStartingWith("Sujet")
        .tap("Mots de même sens")
        .tapStartingWith("Filtres")
        .speakerBeside("Sujet\u00A0: Mots de même sens");
  }
}
