package be.hershalpandya.appforkids;

import android.app.Activity;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;
import androidx.annotation.RequiresApi;

/** Android 13's back callbacks, kept apart so older Android never loads their classes. */
@RequiresApi(33)
final class SystemBack {
  private SystemBack() {}

  /** Takes Back for the activity until {@link #unregister}; returns the callback to pass there. */
  static Object register(Activity activity, Runnable onBack) {
    OnBackInvokedCallback callback = onBack::run;
    activity
        .getOnBackInvokedDispatcher()
        .registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, callback);
    return callback;
  }

  static void unregister(Activity activity, Object callback) {
    activity
        .getOnBackInvokedDispatcher()
        .unregisterOnBackInvokedCallback((OnBackInvokedCallback) callback);
  }
}
