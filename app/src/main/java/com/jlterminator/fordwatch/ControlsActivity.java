package com.jlterminator.fordwatch;

import android.app.Activity;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Controls page — engine start/stop, lock/unlock. Crown scrollable.
 */
public class ControlsActivity extends Activity {

    private TextView statusText;
    private ScrollView scrollView;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        statusText = new TextView(this);
        statusText.setTextSize(11);
        statusText.setGravity(Gravity.CENTER);
        statusText.setPadding(40, 10, 40, 10);
        statusText.setMaxLines(6);

        Button btnStart = new Button(this);
        btnStart.setText("▶ START ENGINE");
        btnStart.setTextSize(12);
        btnStart.setGravity(Gravity.CENTER);
        btnStart.setPadding(20, 12, 20, 12);
        btnStart.setOnClickListener(v -> sendCommand("start", "Starting engine..."));

        Button btnStop = new Button(this);
        btnStop.setText("⏹ STOP ENGINE");
        btnStop.setTextSize(12);
        btnStop.setGravity(Gravity.CENTER);
        btnStop.setPadding(20, 12, 20, 12);
        btnStop.setOnClickListener(v -> sendCommand("stop", "Stopping engine..."));

        Button btnLock = new Button(this);
        btnLock.setText("🔒 LOCK");
        btnLock.setTextSize(12);
        btnLock.setGravity(Gravity.CENTER);
        btnLock.setPadding(20, 12, 20, 12);
        btnLock.setOnClickListener(v -> sendCommand("lock", "Locking doors..."));

        Button btnUnlock = new Button(this);
        btnUnlock.setText("🔓 UNLOCK");
        btnUnlock.setTextSize(12);
        btnUnlock.setGravity(Gravity.CENTER);
        btnUnlock.setPadding(20, 12, 20, 12);
        btnUnlock.setOnClickListener(v -> sendCommand("unlock", "Unlocking doors..."));

        Button btnBack = new Button(this);
        btnBack.setText("← Back");
        btnBack.setTextSize(10);
        btnBack.setGravity(Gravity.CENTER);
        btnBack.setPadding(20, 8, 20, 8);
        btnBack.setOnClickListener(v -> finish());

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER_HORIZONTAL);
        layout.setPadding(50, 30, 50, 30);
        layout.addView(statusText);

        View s0 = new View(this); s0.setMinimumHeight(10); layout.addView(s0);
        layout.addView(btnStart);
        View s1 = new View(this); s1.setMinimumHeight(8); layout.addView(s1);
        layout.addView(btnStop);
        View s2 = new View(this); s2.setMinimumHeight(8); layout.addView(s2);
        layout.addView(btnLock);
        View s3 = new View(this); s3.setMinimumHeight(8); layout.addView(s3);
        layout.addView(btnUnlock);
        View s4 = new View(this); s4.setMinimumHeight(15); layout.addView(s4);
        layout.addView(btnBack);

        scrollView = new ScrollView(this) {
            @Override
            public boolean onGenericMotionEvent(MotionEvent event) {
                if (event.getAction() == MotionEvent.ACTION_SCROLL) {
                    float delta = -event.getAxisValue(MotionEvent.AXIS_SCROLL);
                    float scrollFactor = ViewConfiguration.get(getContext()).getScaledVerticalScrollFactor();
                    int scrollAmount = (int) (delta * scrollFactor);
                    if (scrollAmount != 0) {
                        smoothScrollBy(0, scrollAmount);
                        return true;
                    }
                    return true;
                }
                return super.onGenericMotionEvent(event);
            }
        };
        scrollView.setFillViewport(true);
        scrollView.setSmoothScrollingEnabled(true);
        scrollView.setFocusable(true);
        scrollView.setFocusableInTouchMode(true);
        scrollView.addView(layout);
        setContentView(scrollView);
        scrollView.requestFocus();
    }

    private void sendCommand(String command, String message) {
        statusText.setText(message);
        executor.execute(() -> {
            try {
                URL url = new URL("https://strivetechies.com/ford/" + command);
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setRequestMethod("POST");
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(20000);
                conn.setDoOutput(true);
                DataOutputStream out = new DataOutputStream(conn.getOutputStream());
                out.writeBytes("{}");
                out.flush();
                out.close();

                BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = reader.readLine()) != null) sb.append(line);
                reader.close();

                JSONObject data = new JSONObject(sb.toString());
                if (data.has("error")) {
                    handler.post(() -> statusText.setText("❌ " + data.optString("error", "Failed")));
                } else {
                    handler.post(() -> {
                        statusText.setText("✅ " + command.toUpperCase() + " sent");
                        scrollView.requestFocus();
                    });
                }
            } catch (Exception e) {
                handler.post(() -> statusText.setText("❌ " + e.getMessage()));
            }
        });
    }
}
