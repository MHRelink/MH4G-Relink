package com.mh4u.port;

/** MH4G's Android identity and accepted game resources. */
final class GameProfile {
    static final String[] PROFILES = {"mh4g"};
    static final String PROFILE = "mh4g";
    static final String NAME = "MH4G";
    static final String LIBRARY = "libmh4g_code_native.so";
    static final String TITLE = "000400000011D700";
    static final String SAVE_TITLE = "0011d700";
    static final String SAVE_SUB = "MH4G save";
    static final String SAVE_MARKER = ".mh4g-in-use";
    static final String[] TITLES = {"0011d700"};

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
        return (high == 0x00040000L || high == 0x0004000EL)
                && (programId & 0xffffffffL) == 0x0011d700L;
    }
}
