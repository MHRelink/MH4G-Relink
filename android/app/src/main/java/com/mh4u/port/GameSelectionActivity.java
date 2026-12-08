package com.mh4u.port;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Intent;
import android.os.Bundle;
import android.os.Process;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.IOException;
import java.util.List;

/** One APK, with each game starting in a fresh process and its own data directory. */
public class GameSelectionActivity extends Activity {
    static final String EXTRA_PROFILE = BuildConfig.APPLICATION_ID + ".PROFILE";

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (GameProfile.PROFILES.length == 1) { openGame(); return; }
        LinearLayout page = new LinearLayout(this);
        page.setOrientation(LinearLayout.VERTICAL);
        page.setGravity(Gravity.CENTER);
        page.setPadding(Look.dp(this, 24), Look.dp(this, 16), Look.dp(this, 24), Look.dp(this, 16));
        page.setBackgroundColor(Look.WINE);
        TextView title = Look.text(this, getString(R.string.app_name), 28, Look.GOLD, true);
        title.setGravity(Gravity.CENTER);
        page.addView(title);
        TextView note = Look.text(this, "选择游戏 / Choose game\n游戏文件、MOD、存档和设置分别保存。\nEach game keeps its own files, mods, saves and settings.", 16, Look.CREAM, false);
        note.setGravity(Gravity.CENTER);
        note.setPadding(0, Look.dp(this, 12), 0, Look.dp(this, 16));
        page.addView(note);
        boolean busy = GameActivity.entered || BuilderService.busy();
        for (String profile : GameProfile.PROFILES) {
            Button button = Look.button(this, profile.equals("mh4u") ? "MH4U · 美版 / USA · EUR" : "MH4G · 日版 / JPN", true);
            button.setEnabled(!busy || profile.equals(GameProfile.PROFILE));
            button.setOnClickListener(v -> choose(profile, note));
            LinearLayout.LayoutParams size = new LinearLayout.LayoutParams(Look.dp(this, 340), Look.dp(this, 56));
            size.setMargins(0, Look.dp(this, 6), 0, Look.dp(this, 6));
            page.addView(button, size);
        }
        if (busy) note.setText("请先保存并退出游戏，或等待代码库编译结束，再切换版本。\nSave and exit the game, or finish the build, before switching.");
        setContentView(page);
        chooseRequested(getIntent(), note);
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        recreate();
    }

    private void chooseRequested(Intent intent, TextView status) {
        String requested = intent.getStringExtra(EXTRA_PROFILE);
        for (String profile : GameProfile.PROFILES)
            if (profile.equals(requested)) { choose(profile, status); return; }
    }

    private void choose(String profile, TextView status) {
        if (profile.equals(GameProfile.PROFILE)) { openGame(); return; }
        if (GameActivity.entered || BuilderService.busy()) {
            status.setText("请先保存并退出游戏，或等待编译和清理完成。\nSave and exit the game, or finish the build and cleanup, before switching.");
            return;
        }
        try { AppHome.write(ProfileApplication.selection(this), profile); }
        catch (IOException e) { status.setText("无法保存选择 / Cannot save selection: " + e.getMessage()); return; }
        // The log-sharing process also captures profile constants; it must reload after a switch.
        ActivityManager manager = (ActivityManager) getSystemService(ACTIVITY_SERVICE);
        List<ActivityManager.RunningAppProcessInfo> running = manager.getRunningAppProcesses();
        if (running != null) for (ActivityManager.RunningAppProcessInfo p : running)
            if (p.uid == Process.myUid() && p.processName.equals(getPackageName() + ":share")) Process.killProcess(p.pid);
        Intent restart = new Intent(this, PhoenixActivity.class);
        restart.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        restart.putExtra(PhoenixActivity.EXTRA_PID, Process.myPid());
        startActivity(restart);
        finish();
        Process.killProcess(Process.myPid());
    }

    private void openGame() {
        Class<?> target = GameActivity.entered ? GameActivity.class :
                BuilderService.busy() ? BuilderActivity.class : GameFolderActivity.class;
        startActivity(new Intent(this, target));
        finish();
    }
}
