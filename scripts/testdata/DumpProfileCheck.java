package com.mh4u.port;

import java.io.*;
import java.nio.file.*;
import java.util.*;

public final class DumpProfileCheck {
    static final long BASE = 0x0004000000000000L, UPDATE = 0x0004000E00000000L;
    static int checks;
    static void check(boolean ok, String reason) {
        checks++;
        if (!ok) throw new AssertionError(reason);
    }
    static void le(byte[] data, int offset, long value, int size) {
        for (int i = 0; i < size; i++) data[offset + i] = (byte) (value >>> (i * 8));
    }
    static File fixture(File parent, String name, long id, long codeId) throws Exception {
        parent.mkdirs();
        byte[] data = new byte[0xE00];
        System.arraycopy("NCCH".getBytes("US-ASCII"), 0, data, 0x100, 4);
        le(data, 0x118, id, 8);
        le(data, 0x180, 0x800, 4);
        data[0x18F] = 4;
        le(data, 0x1A0, 5, 4);
        le(data, 0x1A4, 2, 4);
        le(data, 0x400, codeId, 8);
        System.arraycopy(".code".getBytes("US-ASCII"), 0, data, 0xA00, 5);
        le(data, 0xA0C, 32, 4);
        Arrays.fill(data, 0xC00, 0xC20, (byte) 0x7F);
        File file = new File(parent, name);
        Files.write(file.toPath(), data);
        return file;
    }
    interface Action { void run() throws Exception; }
    static void refuses(Action action, String reason) throws Exception {
        boolean failed = false;
        try { action.run(); } catch (Dump.Problem expected) { failed = true; }
        check(failed, reason);
    }
    public static void main(String[] args) throws Exception {
        File root = new File(args[0]);
        root.mkdirs();
        long own = Long.parseLong(GameProfile.SAVE_TITLE, 16);
        long foreign = GameProfile.PROFILE.equals("mh4g") ? Dump.USA : Dump.MH4G;
        Dump dump = new Dump(false);
        File selected = new File(root, "selected");
        File game = fixture(selected, "game.3ds", BASE | own, BASE | own);
        File update = fixture(selected, "update.cxi", UPDATE | own, UPDATE | own);
        byte[] gameBefore = Files.readAllBytes(game.toPath()), updateBefore = Files.readAllBytes(update.toPath());
        check("game".equals(dump.describe(game)), "own game accepted");
        check("update".equals(dump.describe(update)), "own update accepted");
        check(Arrays.equals(new File[]{game, update}, dump.inputs(selected)), "unique own selection");
        byte[] broken = new byte[0x2040];
        le(broken, 0, 0x2020, 4);
        Files.write(new File(selected, "broken.cia").toPath(), broken);
        check(Arrays.equals(new File[]{game, update}, dump.inputs(selected)), "malformed unrelated input cannot break selection");
        File other = fixture(selected, "foreign.3ds", BASE | foreign, BASE | foreign);
        check(dump.describe(other) == null, "foreign game ignored by describe");
        refuses(() -> dump.inputs(selected), "mixed game directory refused");
        check(other.delete(), "remove foreign fixture");
        File duplicate = fixture(selected, "duplicate.cxi", BASE | own, BASE | own);
        refuses(() -> dump.inputs(selected), "duplicate game directory refused");
        check(duplicate.delete(), "remove duplicate fixture");
        File prepared = new File(root, "prepared");
        check(!dump.preparedMatches(prepared, game, update), "no stale prepared files accepted");
        dump.prepare(game, update, prepared);
        check(dump.preparedMatches(prepared, game, update), "own prepared inputs match");
        check(Arrays.equals(gameBefore, Files.readAllBytes(game.toPath())), "source game untouched");
        check(Arrays.equals(updateBefore, Files.readAllBytes(update.toPath())), "source update untouched");
        String source = Files.readString(new File(prepared, "source.txt").toPath());
        check(source.equals("base=" + game.getAbsolutePath() + "\nupdate=" + update.getAbsolutePath() + "\n"), "runtime source schema preserved");
        long previousTime = update.lastModified();
        check(update.setLastModified(previousTime + 10000), "change source mtime");
        check(!dump.preparedMatches(prepared, game, update), "same path updated input invalidates extraction");
        check(update.setLastModified(previousTime), "restore source mtime");
        check(dump.preparedMatches(prepared, game, update), "original unchanged inputs match again");
        try (RandomAccessFile file = new RandomAccessFile(update, "rw")) { file.setLength(file.length() + 1); }
        check(!dump.preparedMatches(prepared, game, update), "same path resized input invalidates extraction");
        Files.write(update.toPath(), updateBefore);
        update.setLastModified(previousTime);
        byte[] header = Files.readAllBytes(new File(prepared, "exheader.bin").toPath());
        le(header, 0x200, BASE | foreign, 8);
        Files.write(new File(prepared, "exheader.bin").toPath(), header);
        check(!dump.preparedMatches(prepared, game, update), "foreign prepared header refused");
        File wrongUpdate = fixture(new File(root, "wrong"), "update.cxi", UPDATE | foreign, UPDATE | foreign);
        File refused = new File(root, "refused");
        refuses(() -> dump.prepare(game, wrongUpdate, refused), "cross region update refused");
        check(!refused.exists(), "wrong region rejected before writes");
        File badHeader = fixture(new File(root, "wrong-header"), "update.cxi", UPDATE | own, BASE | foreign);
        refuses(() -> dump.prepare(game, badHeader, refused), "foreign update exheader refused");
        check(!refused.exists(), "foreign update exheader rejected before writes");
        if (GameProfile.PROFILE.equals("mh4u")) {
            File euro = fixture(new File(root, "eur"), "update.cxi", UPDATE | Dump.EUR, UPDATE | Dump.EUR);
            check("update".equals(dump.describe(euro)), "EUR remains supported by MH4U");
            refuses(() -> dump.prepare(game, euro, refused), "USA game and EUR update cannot mix");
        }
        check(!GameProfile.accepts(0x0004000200000000L | own), "wrong program category rejected");
        System.out.println(GameProfile.NAME + " Dump profile checks passed: " + checks);
    }
}
