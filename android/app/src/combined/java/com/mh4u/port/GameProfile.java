package com.mh4u.port;

/** The selected game's policy; Application selects it before other classes initialize. */
final class GameProfile {
    static final String[] PROFILES = {"mh4u", "mh4g"};
    static String PROFILE, NAME, LIBRARY, TITLE, SAVE_TITLE, SAVE_SUB, SAVE_MARKER;
    static String[] TITLES;

    static { use("mh4u"); }

    private GameProfile() {}

    static void use(String profile) {
        String name = nameOf(profile);
        boolean jpn = profile.equals("mh4g");
        PROFILE = profile;
        NAME = name;
        LIBRARY = "lib" + profile + "_code_native.so";
        TITLE = jpn ? "000400000011D700" : "0004000000126300";
        SAVE_TITLE = jpn ? "0011d700" : "00126300";
        SAVE_SUB = name + " save";
        SAVE_MARKER = "." + profile + "-in-use";
        TITLES = jpn ? new String[]{"0011d700"} : new String[]{"00126300", "00126100"};
    }

    static String nameOf(String profile) {
        if ("mh4u".equals(profile)) return "MH4U";
        if ("mh4g".equals(profile)) return "MH4G";
        throw new IllegalArgumentException("Unsupported profile: " + profile);
    }

    static boolean accepts(long programId) {
        long high = programId >>> 32;
        if (high != 0x00040000L && high != 0x0004000EL) return false;
        long low = programId & 0xffffffffL;
        return PROFILE.equals("mh4g") ? low == 0x0011d700L
                : low == 0x00126300L || low == 0x00126100L;
    }
}
