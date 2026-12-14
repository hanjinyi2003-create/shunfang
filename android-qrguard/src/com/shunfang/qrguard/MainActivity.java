package com.shunfang.qrguard;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.provider.Settings;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

public class MainActivity extends Activity {

    private TextView statusView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(56, 120, 56, 56);
        root.setBackgroundColor(Color.WHITE);

        TextView title = new TextView(this);
        title.setText("瞬防 · 二维码遮挡（辅助）");
        title.setTextSize(20f);
        title.setTextColor(Color.BLACK);
        root.addView(title);

        statusView = new TextView(this);
        statusView.setTextSize(15f);
        statusView.setTextColor(Color.DKGRAY);
        statusView.setPadding(0, 36, 0, 36);
        root.addView(statusView);

        Button enable = new Button(this);
        enable.setText("打开无障碍设置");
        enable.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                try {
                    startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
                } catch (Throwable ignored) {
                }
            }
        });
        root.addView(enable);

        TextView note = new TextView(this);
        note.setTextSize(13f);
        note.setTextColor(Color.GRAY);
        note.setPadding(0, 36, 0, 0);
        note.setText("在列表中找到「瞬防二维码遮挡」并开启。\n"
                + "仅在浏览器页面工作时截图，不联网、不上传，识别结果只用于本地遮挡。\n"
                + "若系统提示「受限设置」，需先在应用信息里允许。");
        root.addView(note);

        setContentView(root);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (statusView != null) statusView.setText(isServiceEnabled()
                ? "状态：已开启，浏览器页面中的二维码会被遮挡。"
                : "状态：未开启。请点击下方按钮并在列表里开启本服务。");
    }

    private boolean isServiceEnabled() {
        try {
            String enabled = Settings.Secure.getString(getContentResolver(),
                    Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES);
            if (enabled == null) return false;
            return enabled.contains(getPackageName() + "/" + QrGuardService.class.getName())
                    || enabled.contains(getPackageName() + "/.QrGuardService");
        } catch (Throwable t) {
            return false;
        }
    }
}