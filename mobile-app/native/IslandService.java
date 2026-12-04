package dev.kiyan.orion;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.Service;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.ServiceInfo;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.BatteryManager;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Locale;

/** ORION's floating Dynamic Island: a small pill pinned to the top that stays on top of every app.
 *  Shows the time + battery (and an ORION dot); tap it to jump into ORION. */
public class IslandService extends Service {
    private WindowManager wm;
    private View island;
    private TextView label;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() {
        @Override public void run() { update(); h.postDelayed(this, 30000); }
    };

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override
    public void onCreate() {
        super.onCreate();
        startAsForeground();
        wm = (WindowManager) getSystemService(WINDOW_SERVICE);
        float d = getResources().getDisplayMetrics().density;

        LinearLayout pill = new LinearLayout(this);
        pill.setOrientation(LinearLayout.HORIZONTAL);
        pill.setGravity(Gravity.CENTER_VERTICAL);
        int padH = (int) (14 * d), padV = (int) (7 * d);
        pill.setPadding(padH, padV, padH, padV);
        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.RECTANGLE);
        bg.setCornerRadius(100 * d);
        bg.setColor(0xF0000000);
        bg.setStroke((int) (1 * d), 0x33FFFFFF);
        pill.setBackground(bg);
        pill.setElevation(16f);

        View dot = new View(this);
        GradientDrawable dg = new GradientDrawable();
        dg.setShape(GradientDrawable.OVAL);
        dg.setColor(0xFF3FD8FF);
        dot.setBackground(dg);
        int ds = (int) (8 * d);
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(ds, ds);
        dlp.rightMargin = (int) (9 * d);
        pill.addView(dot, dlp);

        label = new TextView(this);
        label.setTextColor(Color.WHITE);
        label.setTextSize(13f);
        label.setText("ORION");
        pill.addView(label);

        int type = Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT, type,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                PixelFormat.TRANSLUCENT);
        p.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
        p.y = (int) (6 * d);

        pill.setOnClickListener(v -> openOrion());
        island = pill;
        try { wm.addView(island, p); } catch (Exception e) { stopSelf(); return; }
        update();
        h.postDelayed(tick, 30000);
    }

    private void update() {
        if (label == null) return;
        String t = new java.text.SimpleDateFormat("HH:mm", Locale.getDefault()).format(new java.util.Date());
        String batt = "";
        try {
            android.content.Intent bi = registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            if (bi != null) {
                int lvl = bi.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
                int scale = bi.getIntExtra(BatteryManager.EXTRA_SCALE, 100);
                int status = bi.getIntExtra(BatteryManager.EXTRA_STATUS, -1);
                boolean charging = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL;
                if (lvl >= 0) batt = "   " + (charging ? "⚡" : "") + (lvl * 100 / scale) + "%";
            }
        } catch (Exception ignored) { }
        label.setText("ORION   " + t + batt);
    }

    private void openOrion() {
        Intent i = getPackageManager().getLaunchIntentForPackage(getPackageName());
        if (i == null) return;
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT | Intent.FLAG_ACTIVITY_SINGLE_TOP);
        startActivity(i);
    }

    @Override public int onStartCommand(Intent intent, int flags, int startId) { return START_STICKY; }

    private void startAsForeground() {
        String ch = "orion_island";
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(ch, "ORION island", NotificationManager.IMPORTANCE_MIN));
        }
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, ch) : new Notification.Builder(this);
        Notification n = b.setContentTitle("ORION island")
                .setContentText("The floating island is on. Tap it to open ORION.")
                .setSmallIcon(android.R.drawable.ic_menu_compass).setOngoing(true).build();
        if (Build.VERSION.SDK_INT >= 34) startForeground(9, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE);
        else startForeground(9, n);
    }

    @Override
    public void onDestroy() {
        super.onDestroy();
        h.removeCallbacks(tick);
        if (island != null && wm != null) {
            try { wm.removeView(island); } catch (Exception ignored) { }
        }
    }
}
