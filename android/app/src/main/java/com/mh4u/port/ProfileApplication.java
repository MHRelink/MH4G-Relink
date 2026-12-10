package com.mh4u.port;

import android.app.Application;
import android.app.Activity;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;

/** Select once per process, before providers or activities capture profile constants. */
public class ProfileApplication extends Application {
    static File selection(Context c) { return new File(c.getFilesDir(), "selected_game.txt"); }

    /** True only when the launcher has a saved, supported game choice. */
    static boolean hasSelection(Context c) {
        String selected = AppHome.read(selection(c));
        if (selected.isEmpty()) return false;
        for (String profile : GameProfile.PROFILES) if (profile.equals(selected)) return true;
        return false;
    }

    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        if (BuildConfig.FLAVOR.equals("combined")) try (FileInputStream in = new FileInputStream(selection(base))) {
            byte[] b = new byte[16];
            int n = in.read(b);
            if (n > 0) GameProfile.use(new String(b, 0, n, StandardCharsets.UTF_8).trim());
        } catch (java.io.IOException | IllegalArgumentException ignored) {
            GameProfile.use("mh4u");
        }
        LauncherLocale.refresh(base);
    }

    @Override public void onCreate() {
        super.onCreate();
        registerActivityLifecycleCallbacks(new ActivityLifecycleCallbacks() {
            @Override public void onActivityPreCreated(Activity a, Bundle state) { LauncherLocale.refresh(a); }
            @Override public void onActivityCreated(Activity a, Bundle state) { LauncherLocale.refresh(a); }
            @Override public void onActivityResumed(Activity a) { LauncherLocale.refresh(a); }
            @Override public void onActivityPaused(Activity a) { LauncherLocale.refresh(a); }
            @Override public void onActivityStarted(Activity a) {}
            @Override public void onActivityStopped(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle state) {}
            @Override public void onActivityDestroyed(Activity a) {}
        });
    }
}
