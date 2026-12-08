package com.mh4u.port;

/** MH4U's Android identity and accepted game resources. */
final class GameProfile {
    static final String[] PROFILES = {"mh4u"};
    static final String PROFILE = "mh4u";
    static final String NAME = "MH4U";
    static final String LIBRARY = "libmh4u_code_native.so";
    static final String TITLE = "0004000000126300";
    static final String SAVE_TITLE = "00126300";
    static final String SAVE_SUB = "MH4U save";
    static final String SAVE_MARKER = ".mh4u-in-use";
    static final String[] TITLES = {"00126300", "00126100"};

    private GameProfile() {}

    static void use(String profile) {
        if (!PROFILE.equals(profile)) throw new IllegalArgumentException("Unsupported profile: " + profile);
    }

    static String nameOf(String profile) {
        use(profile);
        return NAME;
    }

    static boolean accepts(long programId) {
        long high = programId >>> 32;
        long low = programId & 0xffffffffL;
        return (high == 0x00040000L || high == 0x0004000EL)
                && (low == 0x00126300L || low == 0x00126100L);
    }
}
