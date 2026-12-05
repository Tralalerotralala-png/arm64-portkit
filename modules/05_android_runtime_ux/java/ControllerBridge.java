package org.portkit.template;

import android.view.KeyEvent;
import java.util.HashMap;
import java.util.Map;

/** Maps Android standard gamepad keys while preserving a remappable profile. */
public final class ControllerBridge {
  private final Map<Integer, String> bindings = new HashMap<>();
  public ControllerBridge() {
    bindings.put(KeyEvent.KEYCODE_BUTTON_A, "south");
    bindings.put(KeyEvent.KEYCODE_BUTTON_B, "east");
    bindings.put(KeyEvent.KEYCODE_BUTTON_X, "west");
    bindings.put(KeyEvent.KEYCODE_BUTTON_Y, "north");
  }
  public String actionFor(int keyCode) { return bindings.get(keyCode); }
  public void remap(int keyCode, String action) { if (action == null) bindings.remove(keyCode); else bindings.put(keyCode, action); }
}
