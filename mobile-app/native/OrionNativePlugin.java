package dev.kiyan.orion;

import android.app.DownloadManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.os.Environment;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.content.ComponentName;
import android.hardware.camera2.CameraManager;
import android.media.MediaMetadata;
import android.media.session.MediaController;
import android.media.session.MediaSessionManager;
import android.media.session.PlaybackState;
import android.net.Uri;
import android.os.Build;
import android.os.VibrationEffect;
import android.util.Base64;
import android.os.Vibrator;
import android.provider.AlarmClock;
import android.provider.Settings;

import androidx.core.content.ContextCompat;
import androidx.core.content.FileProvider;

import java.io.File;
import java.io.FileOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

import java.util.List;
import java.util.Locale;

/** ORION's phone powers: alarms, timers, opening apps, torch, vibration and the floating bubble. */
@CapacitorPlugin(name = "OrionNative")
public class OrionNativePlugin extends Plugin {

    private void launch(Intent i) {
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        getContext().startActivity(i);
    }

    @PluginMethod
    public void setAlarm(PluginCall call) {
        try {
            Intent i = new Intent(AlarmClock.ACTION_SET_ALARM);
            i.putExtra(AlarmClock.EXTRA_HOUR, call.getInt("hour", 7));
            i.putExtra(AlarmClock.EXTRA_MINUTES, call.getInt("minute", 0));
            i.putExtra(AlarmClock.EXTRA_MESSAGE, call.getString("message", "ORION"));
            i.putExtra(AlarmClock.EXTRA_SKIP_UI, true);
            launch(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("Couldn't set the alarm: " + e.getMessage());
        }
    }

    @PluginMethod
    public void setTimer(PluginCall call) {
        try {
            Intent i = new Intent(AlarmClock.ACTION_SET_TIMER);
            i.putExtra(AlarmClock.EXTRA_LENGTH, call.getInt("seconds", 60));
            i.putExtra(AlarmClock.EXTRA_MESSAGE, call.getString("message", "ORION"));
            i.putExtra(AlarmClock.EXTRA_SKIP_UI, true);
            launch(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("Couldn't set the timer: " + e.getMessage());
        }
    }

    @PluginMethod
    public void showAlarms(PluginCall call) {
        try {
            launch(new Intent(AlarmClock.ACTION_SHOW_ALARMS));
            call.resolve();
        } catch (Exception e) {
            call.reject(e.getMessage());
        }
    }

    @PluginMethod
    public void openApp(PluginCall call) {
        String want = call.getString("name", "").toLowerCase(Locale.ROOT).trim();
        PackageManager pm = getContext().getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN);
        main.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
        ResolveInfo best = null;
        int bestScore = 0;
        for (ResolveInfo r : apps) {
            String label = String.valueOf(r.loadLabel(pm)).toLowerCase(Locale.ROOT);
            int score = label.equals(want) ? 3 : label.startsWith(want) ? 2 : label.contains(want) ? 1 : 0;
            if (score > bestScore) { bestScore = score; best = r; }
        }
        if (best == null) { call.reject("No app called '" + want + "' on this phone."); return; }
        Intent i = pm.getLaunchIntentForPackage(best.activityInfo.packageName);
        if (i == null) { call.reject("That app can't be opened."); return; }
        launch(i);
        JSObject ret = new JSObject();
        ret.put("opened", String.valueOf(best.loadLabel(pm)));
        call.resolve(ret);
    }

    private String iconB64(PackageManager pm, String pkg) {
        try {
            Drawable d = pm.getApplicationIcon(pkg);
            int w = 96, h = 96;
            Bitmap bmp = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(bmp);
            d.setBounds(0, 0, w, h);
            d.draw(c);
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            bmp.compress(Bitmap.CompressFormat.PNG, 100, bos);
            return "data:image/png;base64," + Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP);
        } catch (Exception e) {
            return "";
        }
    }

    /** Launchable apps for the ORION home screen: {label, package, icon?}. Pass icons:true for the (heavier) icons. */
    @PluginMethod
    public void listApps(PluginCall call) {
        boolean icons = Boolean.TRUE.equals(call.getBoolean("icons", false));
        PackageManager pm = getContext().getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN);
        main.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> apps = pm.queryIntentActivities(main, 0);
        try { java.util.Collections.sort(apps, new ResolveInfo.DisplayNameComparator(pm)); } catch (Exception e) { }
        String self = getContext().getPackageName();
        JSArray arr = new JSArray();
        for (ResolveInfo r : apps) {
            String pkg = r.activityInfo.packageName;
            if (pkg.equals(self)) continue;
            JSObject o = new JSObject();
            o.put("label", String.valueOf(r.loadLabel(pm)));
            o.put("package", pkg);
            if (icons) o.put("icon", iconB64(pm, pkg));
            arr.put(o);
        }
        JSObject ret = new JSObject();
        ret.put("apps", arr);
        call.resolve(ret);
    }

    /** Open one of the user's apps by exact package name (used by the ORION launcher grid). */
    @PluginMethod
    public void launchApp(PluginCall call) {
        String pkg = call.getString("package", "");
        PackageManager pm = getContext().getPackageManager();
        Intent i = pm.getLaunchIntentForPackage(pkg);
        if (i == null) { call.reject("That app can't be opened."); return; }
        launch(i);
        call.resolve();
    }

    private MediaController pickController() {
        MediaSessionManager msm = (MediaSessionManager) getContext().getSystemService(Context.MEDIA_SESSION_SERVICE);
        java.util.List<MediaController> cs = msm.getActiveSessions(new ComponentName(getContext(), OrionNotifyService.class));
        MediaController any = null;
        for (MediaController c : cs) {
            PlaybackState ps = c.getPlaybackState();
            if (ps != null && ps.getState() == PlaybackState.STATE_PLAYING) return c;
            if (any == null) any = c;
        }
        return any;
    }

    /** What's playing on the phone right now (Spotify, YouTube Music, etc.). Needs notification access. */
    @PluginMethod
    public void nowPlaying(PluginCall call) {
        JSObject ret = new JSObject();
        try {
            MediaController c = pickController();
            if (c != null) {
                MediaMetadata m = c.getMetadata();
                PlaybackState ps = c.getPlaybackState();
                String title = m != null ? m.getString(MediaMetadata.METADATA_KEY_TITLE) : null;
                String artist = m != null ? m.getString(MediaMetadata.METADATA_KEY_ARTIST) : null;
                if (artist == null && m != null) artist = m.getString(MediaMetadata.METADATA_KEY_ALBUM_ARTIST);
                ret.put("title", title != null ? title : "");
                ret.put("artist", artist != null ? artist : "");
                ret.put("app", c.getPackageName());
                ret.put("playing", ps != null && ps.getState() == PlaybackState.STATE_PLAYING);
                ret.put("ok", title != null && !title.isEmpty());
            } else ret.put("ok", false);
        } catch (Exception e) { ret.put("ok", false); }
        call.resolve(ret);
    }

    /** Control whatever's playing: action = play | pause | playpause | next | prev. */
    @PluginMethod
    public void mediaKey(PluginCall call) {
        String a = call.getString("action", "playpause");
        try {
            MediaController c = pickController();
            if (c == null) { call.reject("No media"); return; }
            MediaController.TransportControls tc = c.getTransportControls();
            if ("next".equals(a)) tc.skipToNext();
            else if ("prev".equals(a)) tc.skipToPrevious();
            else if ("play".equals(a)) tc.play();
            else if ("pause".equals(a)) tc.pause();
            else { PlaybackState ps = c.getPlaybackState(); if (ps != null && ps.getState() == PlaybackState.STATE_PLAYING) tc.pause(); else tc.play(); }
            call.resolve();
        } catch (Exception e) { call.reject(e.getMessage()); }
    }

    @PluginMethod
    public void notifAccess(PluginCall call) {
        JSObject ret = new JSObject();
        try {
            String f = Settings.Secure.getString(getContext().getContentResolver(), "enabled_notification_listeners");
            ret.put("granted", f != null && f.contains(getContext().getPackageName()));
        } catch (Exception e) { ret.put("granted", false); }
        call.resolve(ret);
    }

    @PluginMethod
    public void openNotifAccess(PluginCall call) {
        try { launch(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)); call.resolve(); }
        catch (Exception e) { call.reject(e.getMessage()); }
    }

    /** Show the floating Dynamic Island overlay (stays on top of other apps). Needs the overlay permission. */
    @PluginMethod
    public void islandShow(PluginCall call) {
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(getContext())) { call.reject("NEEDS_PERMISSION"); return; }
        try {
            Intent i = new Intent(getContext(), IslandService.class);
            if (Build.VERSION.SDK_INT >= 26) getContext().startForegroundService(i); else getContext().startService(i);
            call.resolve();
        } catch (Exception e) { call.reject(e.getMessage()); }
    }

    @PluginMethod
    public void islandHide(PluginCall call) {
        try { getContext().stopService(new Intent(getContext(), IslandService.class)); } catch (Exception e) { }
        call.resolve();
    }

    /** Open a system panel/toggle for the Control Centre (Android won't let an app flip these directly). */
    @PluginMethod
    public void openPanel(PluginCall call) {
        String w = call.getString("which", "settings");
        boolean q = Build.VERSION.SDK_INT >= 29;
        Intent i;
        try {
            switch (w) {
                case "wifi": i = new Intent(q ? Settings.Panel.ACTION_WIFI : Settings.ACTION_WIFI_SETTINGS); break;
                case "bluetooth": i = new Intent(Settings.ACTION_BLUETOOTH_SETTINGS); break;
                case "data": i = new Intent(q ? Settings.Panel.ACTION_INTERNET_CONNECTIVITY : Settings.ACTION_WIRELESS_SETTINGS); break;
                case "airplane": i = new Intent(Settings.ACTION_AIRPLANE_MODE_SETTINGS); break;
                case "nfc": i = new Intent(Settings.ACTION_NFC_SETTINGS); break;
                case "volume": i = new Intent(q ? Settings.Panel.ACTION_VOLUME : Settings.ACTION_SOUND_SETTINGS); break;
                case "display": i = new Intent(Settings.ACTION_DISPLAY_SETTINGS); break;
                case "location": i = new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS); break;
                case "battery": i = new Intent(Intent.ACTION_POWER_USAGE_SUMMARY); break;
                case "apps": i = new Intent(Settings.ACTION_APPLICATION_SETTINGS); break;
                default: i = new Intent(Settings.ACTION_SETTINGS);
            }
            launch(i);
            call.resolve();
        } catch (Exception e) {
            try { launch(new Intent(Settings.ACTION_SETTINGS)); call.resolve(); }
            catch (Exception e2) { call.reject("Can't open settings."); }
        }
    }

    @PluginMethod
    public void torch(PluginCall call) {
        try {
            CameraManager cm = (CameraManager) getContext().getSystemService(Context.CAMERA_SERVICE);
            cm.setTorchMode(cm.getCameraIdList()[0], call.getBoolean("on", true));
            call.resolve();
        } catch (Exception e) {
            call.reject("Torch unavailable: " + e.getMessage());
        }
    }

    @PluginMethod
    public void vibrate(PluginCall call) {
        try {
            Vibrator v = (Vibrator) getContext().getSystemService(Context.VIBRATOR_SERVICE);
            long ms = call.getInt("ms", 400);
            if (Build.VERSION.SDK_INT >= 26) v.vibrate(VibrationEffect.createOneShot(ms, VibrationEffect.DEFAULT_AMPLITUDE));
            else v.vibrate(ms);
            call.resolve();
        } catch (Exception e) {
            call.reject(e.getMessage());
        }
    }

    // ---------------- floating bubble overlay ----------------
    @PluginMethod
    public void canOverlay(PluginCall call) {
        JSObject ret = new JSObject();
        ret.put("granted", Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(getContext()));
        call.resolve(ret);
    }

    @PluginMethod
    public void requestOverlay(PluginCall call) {
        try {
            launch(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:" + getContext().getPackageName())));
            call.resolve();
        } catch (Exception e) {
            call.reject(e.getMessage());
        }
    }

    @PluginMethod
    public void showBubble(PluginCall call) {
        if (Build.VERSION.SDK_INT >= 23 && !Settings.canDrawOverlays(getContext())) {
            call.reject("NEEDS_PERMISSION");
            return;
        }
        ContextCompat.startForegroundService(getContext(), new Intent(getContext(), BubbleService.class));
        call.resolve();
    }

    @PluginMethod
    public void hideBubble(PluginCall call) {
        getContext().stopService(new Intent(getContext(), BubbleService.class));
        call.resolve();
    }

    /** What the app was opened for (e.g. the bubble was tapped -> "call"). Read once, then cleared. */
    @PluginMethod
    public void consumeLaunchAction(PluginCall call) {
        JSObject ret = new JSObject();
        Intent i = getActivity() != null ? getActivity().getIntent() : null;
        String a = i != null ? i.getStringExtra("orion_action") : null;
        if (i != null) i.removeExtra("orion_action");
        String why = i != null ? i.getStringExtra("orion_reason") : null;
        if (i != null) i.removeExtra("orion_reason");
        ret.put("action", a == null ? "" : a);
        ret.put("reason", why == null ? "" : why);
        call.resolve(ret);
    }

    // ---------------------------------------------------------------- built-in Android voice (fallback)
    private android.speech.tts.TextToSpeech tts;
    private boolean ttsReady = false;

    private void ensureTts(Runnable then) {
        if (tts != null && ttsReady) { then.run(); return; }
        if (tts != null) { new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(() -> ensureTts(then), 300); return; }
        tts = new android.speech.tts.TextToSpeech(getContext(), status -> {
            ttsReady = status == android.speech.tts.TextToSpeech.SUCCESS;
            if (ttsReady) {
                tts.setLanguage(java.util.Locale.UK);
                pickVoice();
                tts.setSpeechRate(1.0f);
                tts.setPitch(0.92f);
            }
            then.run();
        });
    }

    /** Picks the most natural British male voice on the phone (Google's are best; avoids robotic ones). */
    private void pickVoice() {
        try {
            String[] pref = {"en-gb-x-rjs-network", "en-gb-x-gbd-network", "en-gb-x-rjs-local", "en-gb-x-gbd-local",
                             "en-gb-x-gbb-network", "en-gb-x-gbb-local"};
            java.util.Set<android.speech.tts.Voice> all = tts.getVoices();
            if (all == null) return;
            for (String want : pref)
                for (android.speech.tts.Voice v : all)
                    if (v.getName().equalsIgnoreCase(want) && !v.getFeatures().contains("notInstalled")) { tts.setVoice(v); return; }
            android.speech.tts.Voice best = null;
            for (android.speech.tts.Voice v : all) {
                if (!"GBR".equals(v.getLocale().getISO3Country()) || v.getFeatures().contains("notInstalled")) continue;
                String n = v.getName().toLowerCase();
                int score = v.getQuality() + (n.contains("male") && !n.contains("female") ? 200 : 0) - (v.isNetworkConnectionRequired() ? 0 : 50);
                if (best == null || score > best.getQuality()) best = v;
            }
            if (best != null) tts.setVoice(best);
        } catch (Exception ignored) { }
    }

    /** Speaks with the phone's own voice (used when the PC's natural voice isn't available). Resolves when done. */
    @PluginMethod
    public void speak(PluginCall call) {
        final String text = call.getString("text", "");
        final boolean inCall = Boolean.TRUE.equals(call.getBoolean("call", false));
        call.setKeepAlive(true);
        ensureTts(() -> {
            if (!ttsReady) { call.reject("no tts"); return; }
            String id = "orion" + System.nanoTime();
            tts.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener() {
                @Override public void onStart(String u) { }
                @Override public void onDone(String u) { call.resolve(); }
                @Override public void onError(String u) { call.resolve(); }
            });
            android.os.Bundle p = new android.os.Bundle();
            p.putInt(android.speech.tts.TextToSpeech.Engine.KEY_PARAM_STREAM,
                    inCall ? android.media.AudioManager.STREAM_VOICE_CALL : android.media.AudioManager.STREAM_MUSIC);
            tts.speak(text, android.speech.tts.TextToSpeech.QUEUE_FLUSH, p, id);
        });
    }

    @PluginMethod
    public void stopSpeaking(PluginCall call) {
        if (tts != null) tts.stop();
        call.resolve();
    }

    // ---------------------------------------------------------------- music, battery, location, rides, school
    /** Control whatever's playing (Amazon Music, Spotify, YouTube…): next, previous, play, pause, playpause. */
    @PluginMethod
    public void media(PluginCall call) {
        String a = call.getString("action", "playpause");
        int code = "next".equals(a) ? android.view.KeyEvent.KEYCODE_MEDIA_NEXT
                : "previous".equals(a) ? android.view.KeyEvent.KEYCODE_MEDIA_PREVIOUS
                : "play".equals(a) ? android.view.KeyEvent.KEYCODE_MEDIA_PLAY
                : "pause".equals(a) ? android.view.KeyEvent.KEYCODE_MEDIA_PAUSE
                : android.view.KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE;
        android.media.AudioManager am = (android.media.AudioManager) getContext().getSystemService(Context.AUDIO_SERVICE);
        if ("louder".equals(a) || "quieter".equals(a)) {
            am.adjustStreamVolume(android.media.AudioManager.STREAM_MUSIC,
                    "louder".equals(a) ? android.media.AudioManager.ADJUST_RAISE : android.media.AudioManager.ADJUST_LOWER, 0);
        } else {
            am.dispatchMediaKeyEvent(new android.view.KeyEvent(android.view.KeyEvent.ACTION_DOWN, code));
            am.dispatchMediaKeyEvent(new android.view.KeyEvent(android.view.KeyEvent.ACTION_UP, code));
        }
        JSObject r = new JSObject();
        r.put("music", am.isMusicActive());
        call.resolve(r);
    }

    @PluginMethod
    public void battery(PluginCall call) {
        android.os.BatteryManager bm = (android.os.BatteryManager) getContext().getSystemService(Context.BATTERY_SERVICE);
        JSObject r = new JSObject();
        r.put("level", bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY));
        r.put("charging", bm.isCharging());
        call.resolve(r);
    }

    @PluginMethod
    public void requestLocation(PluginCall call) {
        try {
            if (getActivity() != null) androidx.core.app.ActivityCompat.requestPermissions(getActivity(), new String[]{
                    android.Manifest.permission.ACCESS_FINE_LOCATION, android.Manifest.permission.ACCESS_COARSE_LOCATION}, 7001);
        } catch (Exception ignored) { }
        call.resolve();
    }

    @PluginMethod
    public void getLocation(PluginCall call) {
        android.location.Location l = LinkService.lastLocation(getContext());
        JSObject r = new JSObject();
        if (l != null) {
            r.put("lat", l.getLatitude()); r.put("lon", l.getLongitude()); r.put("acc", l.getAccuracy());
            r.put("age", (System.currentTimeMillis() - l.getTime()) / 1000);
        }
        r.put("ok", l != null);
        call.resolve(r);
    }

    /** Start timing a ride: the background link watches for you arriving (works with the screen off). */
    @PluginMethod
    public void startRide(PluginCall call) {
        getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit()
                .putBoolean("riding", true).putLong("ride_start", System.currentTimeMillis())
                .putFloat("dest_lat", call.getDouble("lat", 0.0).floatValue()).putFloat("dest_lon", call.getDouble("lon", 0.0).floatValue())
                .putFloat("dest_radius", call.getDouble("radius", 120.0).floatValue()).putString("ride_to", call.getString("to", "school")).apply();
        try { LinkService.start(getContext()); } catch (Exception ignored) { }
        call.resolve();
    }

    @PluginMethod
    public void stopRide(PluginCall call) {
        getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit().putBoolean("riding", false).remove("ride_d0").apply();
        NowBar.clear(getContext());
        call.resolve();
    }

    @PluginMethod
    public void rides(PluginCall call) {
        android.content.SharedPreferences sp = getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE);
        JSObject r = new JSObject();
        r.put("rides", sp.getString("rides", ""));
        r.put("riding", sp.getBoolean("riding", false));
        call.resolve(r);
    }

    @PluginMethod
    public void setSchool(PluginCall call) {
        getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit()
                .putString("school_start", call.getString("start", "08:40")).putString("school_end", call.getString("end", "15:10"))
                .putBoolean("holiday", Boolean.TRUE.equals(call.getBoolean("holiday", false))).apply();
        call.resolve();
    }

    @PluginMethod
    public void openBatterySettings(PluginCall call) {
        try {
            Intent i = new Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:" + getContext().getPackageName()));
            launch(i);
        } catch (Exception e) {
            try { launch(new Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)); } catch (Exception ignored) { }
        }
        call.resolve();
    }

    /** "Hey ORION" (beta): start/stop/pause the offline wake-word listener (started by name so the app still
     *  builds even if the wake-word engine isn't included). */
    @PluginMethod
    public void hotword(PluginCall call) {
        String a = call.getString("action", "on");
        Intent i = new Intent().setClassName(getContext(), "dev.kiyan.orion.HotwordService");
        try {
            if ("off".equals(a)) { getContext().stopService(i); call.resolve(); return; }
            if ("pause".equals(a)) i.setAction("dev.kiyan.orion.HOTWORD_PAUSE");
            if ("resume".equals(a)) i.setAction("dev.kiyan.orion.HOTWORD_RESUME");
            if (Build.VERSION.SDK_INT >= 26) getContext().startForegroundService(i); else getContext().startService(i);
            JSObject r = new JSObject(); r.put("ok", true); call.resolve(r);
        } catch (Exception e) {
            JSObject r = new JSObject(); r.put("ok", false); r.put("error", String.valueOf(e.getMessage())); call.resolve(r);
        }
    }

    // ---------------------------------------------------------------- wake-up call (runs with the PC off)
    @PluginMethod
    public void scheduleWake(PluginCall call) {
        SharedPreferences.Editor e = getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit();
        e.putBoolean("wake_on", Boolean.TRUE.equals(call.getBoolean("on", true)))
                .putString("wake", call.getString("wake", "08:00")).putString("wake_days", call.getString("days", "12345"))
                .putLong("holiday_until", call.getBoolean("holiday", false) ? System.currentTimeMillis() + 86400000L : 0).apply();
        WakeAlarm.schedule(getContext());
        JSObject r = new JSObject();
        r.put("next", getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).getLong("wake_next", 0));
        call.resolve(r);
    }

    // ---------------------------------------------------------------- Now Bar (Live Updates)
    @PluginMethod
    public void nowBar(PluginCall call) {
        NowBar.post(getContext(), call.getString("title", "ORION"), call.getString("text", ""), call.getString("chip", null),
                call.getInt("progress", -1), call.getInt("max", -1), call.getString("action", ""));
        call.resolve();
    }

    @PluginMethod
    public void nowBarClear(PluginCall call) {
        NowBar.clear(getContext());
        call.resolve();
    }

    // ---------------------------------------------------------------- messages read aloud on rides
    @PluginMethod
    public void notifAccess(PluginCall call) {
        try { launch(new Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS")); } catch (Exception ignored) { }
        call.resolve();
    }

    @PluginMethod
    public void notifStatus(PluginCall call) {
        JSObject r = new JSObject();
        String en = Settings.Secure.getString(getContext().getContentResolver(), "enabled_notification_listeners");
        r.put("enabled", en != null && en.contains(getContext().getPackageName()));
        r.put("connected", OrionNotifyService.connected);
        call.resolve(r);
    }

    @PluginMethod
    public void notifRecent(PluginCall call) {
        int since = call.getInt("since", 0);
        JSArray arr = new JSArray();
        int last = since;
        synchronized (OrionNotifyService.RECENT) {
            for (OrionNotifyService.Item it : OrionNotifyService.RECENT) {
                if (it.id <= since) continue;
                JSObject o = new JSObject();
                o.put("id", it.id); o.put("app", it.app); o.put("who", it.who); o.put("text", it.text);
                o.put("t", it.t); o.put("canReply", it.reply != null);
                arr.put(o); last = Math.max(last, it.id);
            }
        }
        JSObject r = new JSObject();
        r.put("items", arr); r.put("last", last);
        call.resolve(r);
    }

    @PluginMethod
    public void notifReply(PluginCall call) {
        JSObject r = new JSObject();
        r.put("ok", OrionNotifyService.reply(getContext(), call.getInt("id", -1), call.getString("text", "")));
        call.resolve(r);
    }

    /** Opens Android's "Digital assistant app" picker so ORION can be chosen (earbud press-and-hold). */
    @PluginMethod
    public void openAssistantSettings(PluginCall call) {
        try { launch(new Intent(Settings.ACTION_VOICE_INPUT_SETTINGS)); }
        catch (Exception e) { try { launch(new Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS)); } catch (Exception ignored) { } }
        call.resolve();
    }

    @PluginMethod
    public void requestMic(PluginCall call) {
        try {
            if (getActivity() != null) androidx.core.app.ActivityCompat.requestPermissions(getActivity(),
                    new String[]{android.Manifest.permission.RECORD_AUDIO}, 7002);
        } catch (Exception ignored) { }
        call.resolve();
    }

    /** Call audio on the loudspeaker (Android puts it on the quiet earpiece while the mic is on). */
    @PluginMethod
    public void setSpeaker(PluginCall call) {
        boolean on = Boolean.TRUE.equals(call.getBoolean("on", true));
        boolean reset = Boolean.TRUE.equals(call.getBoolean("reset", false));
        try {
            android.media.AudioManager am = (android.media.AudioManager) getContext().getSystemService(Context.AUDIO_SERVICE);
            if (on) {
                am.setMode(android.media.AudioManager.MODE_IN_COMMUNICATION);
                int max = am.getStreamMaxVolume(android.media.AudioManager.STREAM_VOICE_CALL);
                if (am.getStreamVolume(android.media.AudioManager.STREAM_VOICE_CALL) < max * 0.7)
                    am.setStreamVolume(android.media.AudioManager.STREAM_VOICE_CALL, (int) Math.ceil(max * 0.8), 0);
            }
            if (Build.VERSION.SDK_INT >= 31) {
                if (on) {
                    for (android.media.AudioDeviceInfo d : am.getAvailableCommunicationDevices()) {
                        if (d.getType() == android.media.AudioDeviceInfo.TYPE_BUILTIN_SPEAKER) { am.setCommunicationDevice(d); break; }
                    }
                } else {
                    am.clearCommunicationDevice();
                }
            } else {
                am.setSpeakerphoneOn(on);
            }
            if (reset) am.setMode(android.media.AudioManager.MODE_NORMAL);
        } catch (Exception ignored) { }
        call.resolve();
    }

    /** Keep the phone linked to the PC in the background (calls + find my phone with the app closed). */
    @PluginMethod
    public void startLink(PluginCall call) {
        SharedPreferences.Editor e = getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit();
        e.putString("addr", call.getString("addr", "")).putString("addrs", call.getString("addrs", call.getString("addr", "")))
                .putString("pin", call.getString("pin", "")).putBoolean("on", true).apply();
        try {
            LinkService.start(getContext());
            JSObject ret = new JSObject();
            boolean fs = true;
            if (Build.VERSION.SDK_INT >= 34) {
                android.app.NotificationManager nm = (android.app.NotificationManager) getContext().getSystemService(Context.NOTIFICATION_SERVICE);
                fs = nm.canUseFullScreenIntent();
            }
            ret.put("fullScreen", fs);
            call.resolve(ret);
        } catch (Exception ex) { call.reject(ex.getMessage()); }
    }

    /** Android 14+: let ORION's calls appear full-screen (like a real incoming call). */
    @PluginMethod
    public void openFullScreenSettings(PluginCall call) {
        try {
            Intent i = Build.VERSION.SDK_INT >= 34
                    ? new Intent(Settings.ACTION_MANAGE_APP_USE_FULL_SCREEN_INTENT, Uri.parse("package:" + getContext().getPackageName()))
                    : new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, getContext().getPackageName());
            launch(i);
        } catch (Exception ex) { }
        call.resolve();
    }

    @PluginMethod
    public void stopLink(PluginCall call) {
        getContext().getSharedPreferences(LinkService.PREFS, Context.MODE_PRIVATE).edit().putBoolean("on", false).apply();
        getContext().stopService(new Intent(getContext(), LinkService.class));
        call.resolve();
    }

    @PluginMethod
    public void stopRing(PluginCall call) {
        Intent i = new Intent(getContext(), LinkService.class).setAction(LinkService.STOP_RING);
        try { if (Build.VERSION.SDK_INT >= 26) getContext().startForegroundService(i); else getContext().startService(i); }
        catch (Exception ignored) { }
        call.resolve();
    }

    @PluginMethod
    public void copyText(PluginCall call) {
        ClipboardManager cm = (ClipboardManager) getContext().getSystemService(Context.CLIPBOARD_SERVICE);
        cm.setPrimaryClip(ClipData.newPlainText("ORION", call.getString("text", "")));
        call.resolve();
    }

    @PluginMethod
    public void readClipboard(PluginCall call) {
        ClipboardManager cm = (ClipboardManager) getContext().getSystemService(Context.CLIPBOARD_SERVICE);
        JSObject ret = new JSObject();
        String t = "";
        try {
            ClipData d = cm.getPrimaryClip();
            if (d != null && d.getItemCount() > 0 && d.getItemAt(0).getText() != null) t = d.getItemAt(0).getText().toString();
        } catch (Exception ignored) { }
        ret.put("text", t);
        call.resolve(ret);
    }

    /** Save a file the PC sent to the phone's Downloads folder. */
    @PluginMethod
    public void download(PluginCall call) {
        try {
            String name = call.getString("name", "file");
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(call.getString("url", "")));
            r.addRequestHeader("X-PIN", call.getString("pin", ""));
            r.setTitle(name);
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, "ORION/" + name);
            ((DownloadManager) getContext().getSystemService(Context.DOWNLOAD_SERVICE)).enqueue(r);
            call.resolve();
        } catch (Exception ex) { call.reject(ex.getMessage()); }
    }

    /** 7.0.2 — in-app update: download the new ORION.apk and hand it to Android's installer ("Update"). Settings are kept. */
    @PluginMethod
    public void installUpdate(PluginCall call) {
        final String url = call.getString("url", "");
        if (!url.startsWith("https://github.com/Kiyan12121/orion/releases/") && !url.startsWith("https://objects.githubusercontent.com/")) {
            call.reject("Updates only come from ORION's own GitHub releases.");
            return;
        }
        final Context c = getContext();
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !c.getPackageManager().canRequestPackageInstalls()) {
            Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + c.getPackageName()));
            launch(i);
            JSObject r = new JSObject();
            r.put("status", "permission");
            call.resolve(r);
            return;
        }
        new Thread(() -> {
            try {
                File dir = new File(c.getCacheDir(), "updates");
                dir.mkdirs();
                File apk = new File(dir, "ORION-update.apk");
                String u = url;
                HttpURLConnection con = null;
                for (int hop = 0; hop < 6; hop++) {             // follow GitHub's redirects to the file
                    con = (HttpURLConnection) new URL(u).openConnection();
                    con.setInstanceFollowRedirects(false);
                    con.setConnectTimeout(20000);
                    con.setReadTimeout(30000);
                    int code = con.getResponseCode();
                    if (code / 100 == 3) { u = con.getHeaderField("Location"); con.disconnect(); continue; }
                    if (code != 200) throw new Exception("download failed (" + code + ")");
                    break;
                }
                long total = con.getContentLengthLong(), done = 0;
                int lastPct = -1;
                try (InputStream in = con.getInputStream(); FileOutputStream out = new FileOutputStream(apk)) {
                    byte[] buf = new byte[65536];
                    int n;
                    while ((n = in.read(buf)) > 0) {
                        out.write(buf, 0, n);
                        done += n;
                        int pct = total > 0 ? (int) (done * 100 / total) : -1;
                        if (pct != lastPct && pct % 5 == 0) {
                            lastPct = pct;
                            JSObject ev = new JSObject();
                            ev.put("pct", pct);
                            notifyListeners("updateProgress", ev);
                        }
                    }
                }
                if (apk.length() < 1_000_000) throw new Exception("the download looks incomplete");
                Uri uri = FileProvider.getUriForFile(c, c.getPackageName() + ".fileprovider", apk);
                Intent i = new Intent(Intent.ACTION_VIEW);
                i.setDataAndType(uri, "application/vnd.android.package-archive");
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                c.startActivity(i);
                JSObject r = new JSObject();
                r.put("status", "installing");
                call.resolve(r);
            } catch (Exception e) {
                call.reject("Couldn't update: " + e.getMessage());
            }
        }).start();
    }

    /** The installed app's version name (e.g. 7.0.2). */
    @PluginMethod
    public void appVersion(PluginCall call) {
        JSObject r = new JSObject();
        try {
            r.put("version", getContext().getPackageManager().getPackageInfo(getContext().getPackageName(), 0).versionName);
        } catch (Exception e) {
            r.put("version", "");
        }
        call.resolve(r);
    }
}
