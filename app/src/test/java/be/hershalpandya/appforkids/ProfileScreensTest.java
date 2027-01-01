package be.hershalpandya.appforkids;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import android.app.Dialog;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import org.junit.Before;
import org.junit.Rule;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowDialog;

/**
 * Checks {@link ProfileScreens} on its own, without {@code MainActivity}: the chooser lists the
 * children and opens the catalogue for the one tapped, the parents' area shows each child's result
 * and saved place, and its back button returns to the chooser (#283).
 */
@RunWith(RobolectricTestRunner.class)
@Config(sdk = 35)
public final class ProfileScreensTest {
  @Rule public final TestHooks hooks = new TestHooks();

  private ScreenRig rig;
  private ProfileScreens screens;

  @Before
  public void openRig() throws Exception {
    ShadowDialog.reset();
    Dialogs.parentQuestions = new Random(52);
    rig = new ScreenRig();
    screens = new ProfileScreens(rig.activity, rig.host, rig.views, rig.dialogs);
  }

  @Test
  public void chooserListsTheChildrenAndTappingANameOpensTheCatalogue() {
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Léa"));
    assertEquals(LocalData.AddResult.ADDED, rig.host.localData.addChild("Noé"));
    LocalData.Child lea = child("Léa");

    screens.renderChooser(rig.content);

    assertTrue(rig.visibleTexts().toString(), rig.hasText("Léa"));
    assertTrue(rig.hasText("Noé"));
    rig.tap("Léa");
    assertSame(lea, rig.host.selectedChild);
    assertEquals(List.of(Screen.CATALOGUE), rig.host.shown);
  }

  @Test
  public void switchesHaveTheMainButtonsColour() {
    assertEquals(Look.COLORS.primary(), rig.activity.getColor(R.color.control));
  }

  @Test
  public void chooserWithNoChildAsksForAParent() {
    screens.renderChooser(rig.content);

    assertTrue(rig.hasText(rig.activity.getString(R.string.ask_parent_to_add_child)));
    assertTrue(rig.hasText(rig.activity.getString(R.string.add_child)));
  }

  @Test
  public void parentsAreaShowsEachChildsBestScoreAndSavedPlace() {
    rig.host.localData.addChild("Léa");
    LocalData.Child lea = child("Léa");
    GameDefinition finished = rig.game(AppScreens.P1_GAME);
    GameDefinition started = finished;
    assertTrue(
        rig.host.localData.finishRound(
            lea, finished.id, finished.revision, finished.questions.size(), 4, 8));
    assertTrue(
        rig.host.localData.saveProgress(
            lea,
            started.id,
            ExerciseProgress.questions(
                started.revision,
                0,
                GameRound.Feedback.NONE,
                Collections.nCopies(started.questions.size(), 0))));

    screens.renderParents(rig.content);

    List<String> texts = rig.visibleTexts();
    assertTrue(texts.toString(), rig.hasText("Léa"));
    assertTrue(texts.toString(), rig.hasText("Enfants et résultats"));
    assertTrue(texts.toString(), rig.hasText("Réglages"));
    assertTrue(texts.toString(), rig.hasText("À propos"));
    assertTrue(texts.toString(), rig.hasText("1 jeu terminé · 1 en cours · 1 essai"));
    assertTrue(texts.toString(), rig.hasText(finished.title));
    assertTrue(texts.toString(), rig.hasText("Meilleur score\u00A0: 4/8 · 1 essai"));
    assertTrue(texts.toString(), rig.hasText("En cours\u00A0: 0/6 · 0/3 éléments"));
    assertFalse(rig.hasText(rig.activity.getString(R.string.no_games_started)));
  }

  @Test
  public void parentsAreaSwitchesBetweenChildrenAndDefaultsToFirst() {
    rig.host.localData.addChild("Léa");
    rig.host.localData.addChild("Noé");
    LocalData.Child lea = child("Léa");
    LocalData.Child noe = child("Noé");
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    assertTrue(
        rig.host.localData.finishRound(
            lea, stars.id, stars.revision, stars.questions.size(), 4, 6));
    assertTrue(
        rig.host.localData.finishRound(
            noe, stars.id, stars.revision, stars.questions.size(), 6, 6));

    screens.renderParents(rig.content);
    assertEquals(lea.id, screens.selectedParentChildId());
    assertTrue(rig.visibleTexts().toString(), rig.hasText("Meilleur score\u00A0: 4/6 · 1 essai"));
    assertFalse(rig.hasText("Meilleur score\u00A0: 6/6 · 1 essai"));

    rig.tap("Noé");
    assertEquals(noe.id, screens.selectedParentChildId());
    rig.content.removeAllViews();
    screens.renderParents(rig.content);
    assertTrue(rig.visibleTexts().toString(), rig.hasText("Meilleur score\u00A0: 6/6 · 1 essai"));
    assertFalse(rig.hasText("Meilleur score\u00A0: 4/6 · 1 essai"));
  }

  @Test
  public void parentsAreaGroupsCompletedGamesBySubject() {
    rig.host.localData.addChild("Léa");
    LocalData.Child lea = child("Léa");
    GameDefinition math = rig.game(AppScreens.P1_GAME);
    GameDefinition french = rig.game(AppScreens.P3_GAME);
    assertTrue(
        rig.host.localData.finishRound(lea, math.id, math.revision, math.questions.size(), 6, 6));
    assertTrue(
        rig.host.localData.finishRound(lea, french.id, french.revision, french.pairs.size(), 4, 6));

    screens.renderParents(rig.content);

    List<String> texts = rig.visibleTexts();
    assertTrue(texts.toString(), rig.hasText("Mathématiques"));
    assertTrue(texts.toString(), rig.hasText("Français"));
    assertTrue(texts.toString(), rig.hasText("2 jeux terminés · 2 essais"));
    assertTrue(texts.indexOf("Mathématiques") < texts.indexOf(math.title));
    assertTrue(texts.indexOf("Français") < texts.indexOf(french.title));
  }

  @Test
  public void parentsAreaShowsLatestAttemptAndExpandsAttemptHistory() {
    rig.host.localData.addChild("Léa");
    LocalData.Child lea = child("Léa");
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    assertTrue(
        rig.host.localData.finishRound(
            lea, stars.id, stars.revision, stars.questions.size(), 6, 6));
    assertTrue(
        rig.host.localData.finishRound(
            lea, stars.id, stars.revision, stars.questions.size(), 3, 6));

    screens.renderParents(rig.content);

    List<String> collapsed = rig.visibleTexts();
    assertTrue(collapsed.toString(), rig.hasText("Meilleur score\u00A0: 6/6 · 2 essais"));
    assertTrue(
        collapsed.toString(),
        collapsed.stream().anyMatch(t -> t.startsWith("Dernier essai\u00A0: 3/6")));
    assertTrue(collapsed.toString(), rig.hasText("Voir les essais (2)"));
    assertFalse(collapsed.stream().anyMatch(t -> t.startsWith("Essai 2\u00A0:")));

    rig.tap("Voir les essais (2)");
    rig.content.removeAllViews();
    screens.renderParents(rig.content);

    List<String> expanded = rig.visibleTexts();
    int newest = -1;
    int oldest = -1;
    for (int i = 0; i < expanded.size(); i++) {
      String text = expanded.get(i);
      if (text.startsWith("Essai 2\u00A0: 3/6")) newest = i;
      if (text.startsWith("Essai 1\u00A0: 6/6")) oldest = i;
    }
    assertTrue(expanded.toString(), newest >= 0 && oldest >= 0 && newest < oldest);
    assertTrue(expanded.toString(), rig.hasText("Masquer les essais"));

    rig.tap("Masquer les essais");
    rig.content.removeAllViews();
    screens.renderParents(rig.content);
    assertFalse(rig.visibleTexts().stream().anyMatch(t -> t.startsWith("Essai 2\u00A0:")));
  }

  @Test
  public void parentsAreaHidesHistoryToggleForLegacyResultWithoutHistory() throws Exception {
    rig.host.localData.addChild("Léa");
    LocalData.Child lea = child("Léa");
    GameDefinition stars = rig.game(AppScreens.P1_GAME);
    String legacyResults =
        new org.json.JSONObject()
            .put(
                lea.id,
                new org.json.JSONObject()
                    .put(
                        stars.id,
                        new org.json.JSONObject()
                            .put("revision", stars.revision)
                            .put("count", stars.questions.size())
                            .put("score", 6)
                            .put("maximum", 6)))
            .toString();
    rig.activity
        .getSharedPreferences(LocalData.PREFERENCES_NAME, android.content.Context.MODE_PRIVATE)
        .edit()
        .putString("results", legacyResults)
        .commit();

    screens.renderParents(rig.content);

    List<String> texts = rig.visibleTexts();
    assertTrue(texts.toString(), rig.hasText("Meilleur score\u00A0: 6/6 · 1 essai"));
    assertFalse(texts.toString(), texts.stream().anyMatch(t -> t.startsWith("Voir les essais")));
  }

  @Test
  public void parentsAreaTurnsTheSpeakerWaitOffAndOnAgain() {
    assertTrue(rig.host.localData.speakerWaitEnabled());
    screens.renderParents(rig.content);

    rig.tap(rig.activity.getString(R.string.speaker_wait));
    assertFalse(rig.host.localData.speakerWaitEnabled());
    assertTrue(rig.host.localData.automaticAudioEnabled());

    rig.tap(rig.activity.getString(R.string.speaker_wait));
    assertTrue(rig.host.localData.speakerWaitEnabled());
  }

  @Test
  public void parentsAreaTurnsSoftSoundsOffAndOnIndependently() {
    assertTrue(rig.host.localData.softSoundsEnabled());
    screens.renderParents(rig.content);

    rig.tap(rig.activity.getString(R.string.soft_sounds));
    assertFalse(rig.host.localData.softSoundsEnabled());
    assertTrue(rig.host.localData.automaticAudioEnabled());
    assertTrue(rig.host.localData.speakerWaitEnabled());

    rig.tap(rig.activity.getString(R.string.soft_sounds));
    assertTrue(rig.host.localData.softSoundsEnabled());
  }

  @Test
  @Config(shadows = ShadowSpeakersAlwaysReady.class)
  public void softSoundsSpeakerSitsOutsideTheSwitchControl() {
    screens.renderParents(rig.content);
    rig.host.speakers.refresh();

    String label = rig.activity.getString(R.string.soft_sounds);
    android.view.View speaker =
        findTile(rig.content, rig.activity.getString(R.string.listen_to, label));
    assertTrue("Expected speaker button for soft sounds", speaker != null);
    assertFalse(
        "Speaker must be outside the Switch itself", speaker instanceof android.widget.Switch);
    android.view.ViewGroup row = (android.view.ViewGroup) speaker.getParent();
    assertTrue(
        "Row holding speaker should contain the Switch as a sibling",
        row.getChildAt(0) instanceof android.widget.Switch);
  }

  @Test
  public void parentsAreaBackButtonShowsTheChooser() {
    screens.renderParents(rig.content);

    rig.tap(rig.activity.getString(R.string.back));

    assertEquals(List.of(Screen.CHOOSER), rig.host.shown);
  }

  @Test
  public void parentsButtonOnTheChooserAsksTheParentCheckFirst() {
    screens.renderChooser(rig.content);

    rig.tap(rig.activity.getString(R.string.parents_area));

    Dialog check = ShadowDialog.getLatestDialog();
    assertTrue("The parent check opens", check != null && check.isShowing());
    assertTrue(rig.host.shown.isEmpty());
  }

  @Test
  public void avatarPickerListsAllTwelveAvatarsAndTappingSavesAndOpensCatalogue() {
    rig.host.localData.addChild("Léa");
    rig.host.selectedChild = child("Léa");

    screens.renderAvatarPicker(rig.content);

    assertEquals(12, Avatars.ALL.size());
    for (Avatars.Avatar avatar : Avatars.ALL) {
      assertTrue(rig.hasText(rig.activity.getString(avatar.labelRes())));
    }

    tapTile(rig.activity.getString(R.string.avatar_fox));

    assertEquals(List.of("fox"), rig.host.chosenAvatars);
    assertEquals("fox", rig.host.selectedChild.avatar);
    assertEquals(List.of(Screen.CATALOGUE), rig.host.shown);
  }

  @Test
  public void avatarPickerShowsErrorDialogAndStaysWhenSaveFails() {
    rig.host.localData.addChild("Léa");
    rig.host.selectedChild = child("Léa");
    rig.host.avatarSaveSucceeds = false;

    screens.renderAvatarPicker(rig.content);
    tapTile(rig.activity.getString(R.string.avatar_rocket));

    Dialog error = ShadowDialog.getLatestDialog();
    assertTrue("The save error dialog opens", error != null && error.isShowing());
    assertTrue(rig.host.shown.isEmpty());
  }

  private void tapTile(String description) {
    ScreenRig.idle();
    android.view.View tile = findTile(rig.content, description);
    assertTrue("No tile " + description, tile != null);
    tile.performClick();
    ScreenRig.idle();
  }

  private static android.view.View findTile(android.view.View view, String description) {
    if (view.isShown()
        && view.isClickable()
        && description.contentEquals(
            view.getContentDescription() == null ? "" : view.getContentDescription())) {
      return view;
    }
    if (view instanceof android.view.ViewGroup group) {
      for (int i = 0; i < group.getChildCount(); i++) {
        android.view.View found = findTile(group.getChildAt(i), description);
        if (found != null) return found;
      }
    }
    return null;
  }

  private LocalData.Child child(String name) {
    for (LocalData.Child child : rig.host.localData.children()) {
      if (child.name.equals(name)) return child;
    }
    throw new AssertionError("No child " + name);
  }
}
