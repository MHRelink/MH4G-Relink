package com.mh4u.port;

import android.content.Context;
import java.io.File;
import java.lang.reflect.Method;
import java.util.Locale;

/** Shared launcher text selection; optional catalogs never change game resources or profile paths. */
final class LauncherLocale {
    private static volatile int language = LauncherLanguage.automatic(Locale.getDefault());
    private static final Method[] catalogs = {catalog("LauncherCoreZh"), catalog("LauncherExtrasZh")};

    private LauncherLocale() {}

    static void refresh(Context c) {
        language = LauncherLanguage.read(new File(AppHome.home(c), "mh4u-app.ini"), Locale.getDefault());
    }

    static boolean es() {
        return language == LauncherLanguage.SPANISH;
    }

    static boolean zh() { return language == LauncherLanguage.CHINESE; }

    static String text(String english) {
        if (zh()) for (Method catalog : catalogs) {
            if (catalog == null) continue;
            try {
                String translated = (String) catalog.invoke(null, english);
                if (translated != null) return translated;
            } catch (ReflectiveOperationException ignored) {}
        }
        return english;
    }

    static String text(String english, String spanish) {
        return language == LauncherLanguage.SPANISH ? spanish : text(english);
    }

    static String format(String english, String spanish, Object... arguments) {
        return String.format(Locale.getDefault(), text(english, spanish), arguments);
    }

    private static Method catalog(String name) {
        try {
            return Class.forName(LauncherLocale.class.getPackage().getName() + "." + name)
                    .getDeclaredMethod("get", String.class);
        } catch (ReflectiveOperationException ignored) {
            return null;
        }
    }
}
