package org.portkit.template;

import android.media.AudioDeviceCallback;
import android.media.AudioDeviceInfo;
import android.media.AudioManager;
import android.os.Handler;
import android.os.Looper;

/** Debounces route changes so music playback is re-selected once per burst. */
public final class BluetoothAudioWatchdog {
  private final Handler handler = new Handler(Looper.getMainLooper());
  private final Runnable reselect;
  private final AudioDeviceCallback callback = new AudioDeviceCallback() {
    @Override public void onAudioDevicesAdded(AudioDeviceInfo[] devices) { schedule(); }
    @Override public void onAudioDevicesRemoved(AudioDeviceInfo[] devices) { schedule(); }
  };
  public BluetoothAudioWatchdog(Runnable reselect) { this.reselect = reselect; }
  private void schedule() { handler.removeCallbacks(reselect); handler.postDelayed(reselect, 350L); }
  public void start(AudioManager audio) { audio.registerAudioDeviceCallback(callback, handler); }
  public void stop(AudioManager audio) { audio.unregisterAudioDeviceCallback(callback); handler.removeCallbacks(reselect); }
}
