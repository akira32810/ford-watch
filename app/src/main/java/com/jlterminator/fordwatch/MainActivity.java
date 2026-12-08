package com.jlterminator.fordwatch;

import android.app.Activity;
import android.content.Intent;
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
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Main page — 3 category buttons, scrollable via crown.
 */
public class MainActivity extends Activity {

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
        statusText.setPadding(40, 20, 40, 10);
        statusText.setMaxLines(6);

        Button btnInfo = new Button(this);
        btnInfo.setText("🔋 Battery\n& Mileage");
        btnInfo.setTextSize(11);
        btnInfo.setGravity(Gravity.CENTER);
        btnInfo.setPadding(20, 12, 20, 12);
        btnInfo.setOnClickListener(v -> {
            statusText.setText("Loading...");
            fetchStatus();
        });

        Button btnControls = new Button(this);
        btnControls.setText("🔑 Engine\n& Lock/Unlock");
        btnControls.setTextSize(11);
        btnControls.setGravity(Gravity.CENTER);
        btnControls.setPadding(20, 12, 20, 12);
        btnControls.setOnClickListener(v -> startActivity(new Intent(this, ControlsActivity.class)));

        Button btnClimate = new Button(this);
        btnClimate.setText("❄️ AC &\nTemperature");
        btnClimate.setTextSize(11);
        btnClimate.setGravity(Gravity.CENTER);
        btnClimate.setPadding(20, 12, 20, 12);
        btnClimate.setOnClickListener(v -> startActivity(new Intent(this, ClimateActivity.class)));

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER_HORIZONTAL);
        layout.setPadding(50, 30, 50, 30);
        layout.addView(statusText);

        View s0 = new View(this); s0.setMinimumHeight(10); layout.addView(s0);
        layout.addView(btnInfo);
        View s1 = new View(this); s1.setMinimumHeight(10); layout.addView(s1);
        layout.addView(btnControls);
        View s2 = new View(this); s2.setMinimumHeight(10); layout.addView(s2);
        layout.addView(btnClimate);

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

    private void fetchStatus() {
        executor.execute(() -> {
            try {
                URL url = new URL("https://strivetechies.com/ford/status");
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setConnectTimeout(10000);
                conn.setReadTimeout(15000);
                BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = reader.readLine()) != null) sb.append(line);
                reader.close();
                JSONObject data = new JSONObject(sb.toString());

                if (data.has("error")) {
                    handler.post(() -> statusText.setText("Error: " + data.optString("error")));
                    return;
                }

                double soc = data.optDouble("battery_soc", -1);
                double range = data.optDouble("battery_range", -1);
                double odometer = data.optDouble("odometer", -1);
                String chargeStatus = data.optString("charge_status", "Unknown");
                String ignition = data.optString("ignition_status", "Unknown");
                String lockStatus = data.optString("door_lock_status", "Unknown");
                double chargeTime = data.optDouble("charge_time_remaining", -1);

                StringBuilder info = new StringBuilder();
                info.append("🔋 ").append((int) soc).append("%");
                if (soc >= 0 && chargeStatus.equals("IN_PROGRESS")) info.append(" ⚡");
                info.append("\n");
                info.append("📏 Range: ").append((int) range).append(" mi\n");
                info.append("📊 Odo: ").append((int) odometer).append(" mi\n");
                if (chargeStatus.equals("IN_PROGRESS") && chargeTime > 0) {
                    int hours = (int) (chargeTime / 60);
                    int mins = (int) (chargeTime % 60);
                    info.append("⚡ Charging: ").append(hours).append("h").append(mins).append("m left\n");
                }
                info.append("🔑 Locks: ").append(lockStatus);
                info.append("\n🚗 Engine: ").append(ignition);

                handler.post(() -> {
                    statusText.setText(info.toString());
                    scrollView.requestFocus();
                });
            } catch (Exception e) {
                handler.post(() -> statusText.setText("Error: " + e.getMessage()));
            }
        });
    }

    @Override
    protected void onResume() {
        super.onResume();
        statusText.setText("Tap a category...");
        scrollView.requestFocus();
    }
}
