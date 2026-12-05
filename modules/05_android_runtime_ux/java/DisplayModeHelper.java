package org.portkit.template;

import android.app.Activity;
import android.view.Window;
import android.view.WindowManager;

public final class DisplayModeHelper {
  private DisplayModeHelper() {}
  public static void keepAwake(Activity activity) {
    Window window = activity.getWindow();
    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
  }
}
