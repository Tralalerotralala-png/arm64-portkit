package org.portkit.template;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

/** Parameterized SAF picker; the host supplies the provider profile. */
public final class BootstrapPayloadActivity extends Activity {
  public static final String EXTRA_PROFILE = "portkit.profile";
  private static final int PICK_ARCHIVE = 41;

  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    if (getIntent().getStringExtra(EXTRA_PROFILE) == null) {
      throw new IllegalArgumentException("provider profile is required");
    }
    startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
        .addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream"), PICK_ARCHIVE);
  }

  @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
    super.onActivityResult(requestCode, resultCode, data);
    if (requestCode == PICK_ARCHIVE && resultCode == RESULT_OK && data != null) {
      Uri uri = data.getData();
      if (uri != null) getContentResolver().takePersistableUriPermission(uri,
          data.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION);
    }
  }
}
