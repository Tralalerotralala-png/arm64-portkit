package org.portkit.template;

import android.view.KeyEvent;
import android.view.InputDevice;
import android.view.MotionEvent;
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
  public boolean accepts(KeyEvent event) {
    int source = event.getSource();
    return (source & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD
        || (source & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK;
  }
  public float axis(MotionEvent event, int axis) {
    float value = event.getAxisValue(axis);
    return Math.abs(value) < 0.15f ? 0.0f : Math.max(-1.0f, Math.min(1.0f, value));
  }
}
