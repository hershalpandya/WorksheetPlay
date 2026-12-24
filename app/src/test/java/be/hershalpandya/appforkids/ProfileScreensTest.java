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
    assertTrue(
        texts.toString(),
        texts.stream().anyMatch(t -> t.startsWith(finished.title + " — Meilleur score")));
    assertTrue(
        texts.toString(),
        texts.stream().anyMatch(t -> t.startsWith(started.title + " — En cours")));
    assertFalse(rig.hasText(rig.activity.getString(R.string.no_games_started)));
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
