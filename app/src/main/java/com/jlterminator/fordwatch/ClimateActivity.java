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

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.DataOutputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Climate page — temp display, up/down, set temp, start/stop AC. Crown scrollable.
 */
public class ClimateActivity extends Activity {

    private TextView statusText;
    private TextView tempDisplay;
    private ScrollView scrollView;
    private int currentTemp = 72;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ExecutorService executor = Executors.newSingleThreadExecutor();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        TextView title = new TextView(this);
        title.setTextSize(12);
        title.setGravity(Gravity.CENTER);
        title.setPadding(40, 15, 40, 5);
        title.setText("❄️ AC / Climate");

        tempDisplay = new TextView(this);
        tempDisplay.setTextSize(28);
        tempDisplay.setGravity(Gravity.CENTER);
        tempDisplay.setPadding(40, 10, 40, 10);
        tempDisplay.setText(currentTemp + "°F");

        statusText = new TextView(this);
        statusText.setTextSize(10);
        statusText.setGravity(Gravity.CENTER);
        statusText.setPadding(40, 5, 40, 10);
        statusText.setMaxLines(4);
        statusText.setText("Loading...");

        Button btnDown = new Button(this);
        btnDown.setText("−  DOWN");
        btnDown.setTextSize(13);
        btnDown.setGravity(Gravity.CENTER);
        btnDown.setPadding(20, 12, 20, 12);
        btnDown.setOnClickListener(v -> {
            if (currentTemp > 60) {
                currentTemp--;
                tempDisplay.setText(currentTemp + "°F");
            }
        });

        Button btnUp = new Button(this);
        btnUp.setText("+  UP");
        btnUp.setTextSize(13);
        btnUp.setGravity(Gravity.CENTER);
        btnUp.setPadding(20, 12, 20, 12);
        btnUp.setOnClickListener(v -> {
            if (currentTemp < 85) {
                currentTemp++;
                tempDisplay.setText(currentTemp + "°F");
            }
        });

        Button btnSet = new Button(this);
        btnSet.setText("✓ SET TEMP");
        btnSet.setTextSize(12);
        btnSet.setGravity(Gravity.CENTER);
        btnSet.setPadding(20, 12, 20, 12);
        btnSet.setOnClickListener(v -> setTemperature(currentTemp));

        Button btnStart = new Button(this);
        btnStart.setText("▶ START AC");
        btnStart.setTextSize(12);
        btnStart.setGravity(Gravity.CENTER);
        btnStart.setPadding(20, 12, 20, 12);
        btnStart.setOnClickListener(v -> startEngine());

        Button btnStop = new Button(this);
        btnStop.setText("⏹ STOP AC");
        btnStop.setTextSize(12);
        btnStop.setGravity(Gravity.CENTER);
        btnStop.setPadding(20, 12, 20, 12);
        btnStop.setOnClickListener(v -> stopEngine());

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
        layout.addView(title);
        layout.addView(tempDisplay);

        LinearLayout tempRow = new LinearLayout(this);
        tempRow.setOrientation(LinearLayout.HORIZONTAL);
        tempRow.setGravity(Gravity.CENTER);
        tempRow.setPadding(20, 0, 20, 5);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(5, 0, 5, 0);
        btnDown.setLayoutParams(lp);
        btnUp.setLayoutParams(lp);
        tempRow.addView(btnDown);
        tempRow.addView(btnUp);
        layout.addView(tempRow);

        View s1 = new View(this); s1.setMinimumHeight(10); layout.addView(s1);
        layout.addView(btnSet);
        View s2 = new View(this); s2.setMinimumHeight(8); layout.addView(s2);
        layout.addView(btnStart);
        View s3 = new View(this); s3.setMinimumHeight(8); layout.addView(s3);
        layout.addView(btnStop);
        View s4 = new View(this); s4.setMinimumHeight(10); layout.addView(s4);
        layout.addView(statusText);
        View s5 = new View(this); s5.setMinimumHeight(10); layout.addView(s5);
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

        fetchClimate();
    }

    private void fetchClimate() {
        executor.execute(() -> {
            try {
                URL url = new URL("https://strivetechies.com/ford/climate");
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setConnectTimeout(10000);
                conn.setReadTimeout(15000);
                BufferedReader reader = new BufferedReader(new InputStreamReader(conn.getInputStream()));
                StringBuilder sb = new StringBuilder();
                String line;
                while ((line = reader.readLine()) != null) sb.append(line);
                reader.close();

                JSONObject data = new JSONObject(sb.toString());
                JSONArray profiles = data.optJSONArray("rccUserProfiles");
                if (profiles != null) {
                    for (int i = 0; i < profiles.length(); i++) {
                        JSONObject p = profiles.getJSONObject(i);
                        if (p.getString("preferenceType").equals("SetPointTemp_Rq")) {
                            String val = p.getString("preferenceValue");
                            String[] parts = val.split("_");
                            if (parts.length >= 2) {
                                double celsius = Double.parseDouble(parts[0] + "." + parts[1]);
                                int fahrenheit = (int) Math.round(celsius * 9.0 / 5.0 + 32.0);
                                currentTemp = fahrenheit;
                                handler.post(() -> tempDisplay.setText(currentTemp + "°F"));
                            }
                        }
                    }
                }
                handler.post(() -> {
                    statusText.setText("Current temp loaded");
                    scrollView.requestFocus();
                });
            } catch (Exception e) {
                handler.post(() -> statusText.setText("Using default: " + currentTemp + "°F"));
            }
        });
    }

    private void setTemperature(int tempF) {
        statusText.setText("Setting temp...");
        executor.execute(() -> {
            try {
                URL url = new URL("https://strivetechies.com/ford/climate/temp");
                HttpURLConnection conn = (HttpURLConnection) url.openConnection();
                conn.setRequestMethod("POST");
                conn.setConnectTimeout(15000);
                conn.setReadTimeout(20000);
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json");
                DataOutputStream out = new DataOutputStream(conn.getOutputStream());
                out.writeBytes("{\"temp\":" + tempF + "}");
                out.flush();
                out.close();

                int code = conn.getResponseCode();
                if (code == 200) {
                    handler.post(() -> {
                        statusText.setText("✅ Temp set: " + tempF + "°F");
                        scrollView.requestFocus();
                    });
                } else {
                    handler.post(() -> statusText.setText("❌ Failed: " + code));
                }
            } catch (Exception e) {
                handler.post(() -> statusText.setText("❌ " + e.getMessage()));
            }
        });
    }

    private void startEngine() {
        statusText.setText("Starting AC...");
        sendPost("start", "✅ AC Started — climate will use set temp");
    }

    private void stopEngine() {
        statusText.setText("Stopping AC...");
        sendPost("stop", "✅ AC Stopped");
    }

    private void sendPost(String command, String successMsg) {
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
                    handler.post(() -> statusText.setText("❌ " + data.optString("error")));
                } else {
                    handler.post(() -> {
                        statusText.setText(successMsg);
                        scrollView.requestFocus();
                    });
                }
            } catch (Exception e) {
                handler.post(() -> statusText.setText("❌ " + e.getMessage()));
            }
        });
    }
}
