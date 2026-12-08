package com.mh4u.port;

import android.app.Application;
import android.content.Context;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;

/** Select once per process, before providers or activities capture profile constants. */
public class ProfileApplication extends Application {
    static File selection(Context c) { return new File(c.getFilesDir(), "selected_game.txt"); }

    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        if (!BuildConfig.FLAVOR.equals("combined")) return;
        try (FileInputStream in = new FileInputStream(selection(base))) {
            byte[] b = new byte[16];
            int n = in.read(b);
            if (n > 0) GameProfile.use(new String(b, 0, n, StandardCharsets.UTF_8).trim());
        } catch (java.io.IOException | IllegalArgumentException ignored) {
            GameProfile.use("mh4u");
        }
    }
}
