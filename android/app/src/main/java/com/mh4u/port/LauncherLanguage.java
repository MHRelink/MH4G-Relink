package com.mh4u.port;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Locale;

/** The Java screens use the same profile setting and automatic locale rules as the native menu. */
final class LauncherLanguage {
    static final int ENGLISH = 0, SPANISH = 1, CHINESE = 2;

    private LauncherLanguage() {}

    static int automatic(Locale locale) {
        String tag = locale.toLanguageTag().toLowerCase(Locale.ROOT);
        String region = locale.getCountry().toLowerCase(Locale.ROOT);
        if (tag.equals("es") || tag.startsWith("es-")) return SPANISH;
        if ((tag.equals("zh") || tag.startsWith("zh-"))
                && !tag.contains("hant") && !tag.contains("-tw") && !tag.contains("-hk")
                && !tag.contains("-mo") && !region.equals("tw") && !region.equals("hk")
                && !region.equals("mo")) return CHINESE;
        return ENGLISH;
    }

    static int resolve(String choice, Locale locale) {
        if ("en".equals(choice)) return ENGLISH;
        if ("es".equals(choice)) return SPANISH;
        if ("zh-CN".equals(choice)) return CHINESE;
        return automatic(locale);
    }

    static int read(File ini, Locale locale) {
        String choice = "auto", section = "";
        try (BufferedReader reader = Files.newBufferedReader(ini.toPath(), StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                String t = line.trim();
                if (t.startsWith("[") && t.endsWith("]")) {
                    section = t.substring(1, t.length() - 1).trim();
                    continue;
                }
                int eq = t.indexOf('=');
                if (eq <= 0 || !section.equalsIgnoreCase("Interface")
                        || !t.substring(0, eq).trim().equalsIgnoreCase("Language")) continue;
                choice = t.substring(eq + 1).trim();
            }
        } catch (IOException | SecurityException ignored) {
            // A missing setting uses the system language, just as the native menu does.
        }
        return resolve(choice, locale);
    }
}
