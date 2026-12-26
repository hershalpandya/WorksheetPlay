package be.hershalpandya.appforkids;

import android.app.Activity;
import android.content.Context;
import android.net.ConnectivityManager;
import android.util.Log;
import com.google.android.play.core.assetpacks.AssetPackException;
import com.google.android.play.core.assetpacks.AssetPackLocation;
import com.google.android.play.core.assetpacks.AssetPackManager;
import com.google.android.play.core.assetpacks.AssetPackManagerFactory;
import com.google.android.play.core.assetpacks.AssetPackState;
import com.google.android.play.core.assetpacks.AssetPackStateUpdateListener;
import com.google.android.play.core.assetpacks.model.AssetPackErrorCode;
import com.google.android.play.core.assetpacks.model.AssetPackStatus;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** Google Play's asset packs. Google Play downloads them; the app only asks. */
final class GooglePlayPacks implements PackStore {
  private static final String TAG = "GooglePlayPacks";

  private final AssetPackManager manager;
  private final ConnectivityManager connections;
  private final AssetPackStateUpdateListener updates = this::update;
  private Listener listener;

  GooglePlayPacks(Context context) {
    manager = AssetPackManagerFactory.getInstance(context.getApplicationContext());
    connections = context.getSystemService(ConnectivityManager.class);
  }

  @Override
  public Map<String, String> folders() {
    Map<String, String> folders = new HashMap<>();
    for (Map.Entry<String, AssetPackLocation> pack : manager.getPackLocations().entrySet()) {
      String folder = pack.getValue().assetsPath();
      if (folder != null) folders.put(pack.getKey(), folder);
    }
    return folders;
  }

  @Override
  public void fetch(String pack) {
    // Google Play may just wait for a connection; the child hears at once that there is none.
    if (connections.getActiveNetwork() == null) tell(pack, Phase.OFFLINE, 0, 0);
    manager
        .fetch(List.of(pack))
        .addOnSuccessListener(
            states -> {
              AssetPackState state = states.packStates().get(pack);
              if (state != null) update(state);
            })
        .addOnFailureListener(
            error -> {
              Log.w(TAG, "Could not ask for " + pack, error);
              int code =
                  error instanceof AssetPackException refused
                      ? refused.getErrorCode()
                      : AssetPackErrorCode.INTERNAL_ERROR;
              tell(pack, failure(code), 0, 0);
            });
  }

  @Override
  public void ask(Activity activity) {
    // A refusal changes nothing: the screen still offers the download.
    manager
        .showConfirmationDialog(activity)
        .addOnFailureListener(error -> Log.w(TAG, "Could not ask about mobile data", error));
  }

  @Override
  public void remove(String pack) {
    manager.cancel(List.of(pack));
    manager
        .removePack(pack)
        .addOnFailureListener(error -> Log.w(TAG, "Could not remove " + pack, error));
  }

  @Override
  public void listen(Listener listener) {
    manager.unregisterListener(updates);
    this.listener = listener;
    if (listener != null) manager.registerListener(updates);
  }

  private void update(AssetPackState state) {
    tell(state.name(), phase(state), state.bytesDownloaded(), state.totalBytesToDownload());
  }

  private void tell(String pack, Phase phase, long done, long total) {
    if (listener != null) listener.changed(pack, phase, done, total);
  }

  private static Phase phase(AssetPackState state) {
    return switch (state.status()) {
      case AssetPackStatus.DOWNLOADING, AssetPackStatus.TRANSFERRING -> Phase.DOWNLOADING;
      case AssetPackStatus.COMPLETED -> Phase.READY;
      case AssetPackStatus.WAITING_FOR_WIFI, AssetPackStatus.REQUIRES_USER_CONFIRMATION ->
          Phase.NEEDS_CONFIRMATION;
      case AssetPackStatus.FAILED -> failure(state.errorCode());
      case AssetPackStatus.CANCELED, AssetPackStatus.NOT_INSTALLED -> Phase.ABSENT;
      default -> Phase.WAITING;
    };
  }

  private static Phase failure(int code) {
    return switch (code) {
      case AssetPackErrorCode.NETWORK_ERROR -> Phase.OFFLINE;
      case AssetPackErrorCode.INSUFFICIENT_STORAGE -> Phase.NO_SPACE;
      default -> Phase.FAILED;
    };
  }
}
