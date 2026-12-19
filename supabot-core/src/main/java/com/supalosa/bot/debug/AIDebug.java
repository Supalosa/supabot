package com.supalosa.bot.debug;

import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;

/** Latest decision values for the local bot. Access only from the game thread. */
public enum AIDebug {
    INSTANCE;

    private final ObjectMapper json = new ObjectMapper();
    private final Map<String, Object> values = new LinkedHashMap<>();
    private BufferedWriter output;
    private long lastFlush;
    private long interval;

    public void start(Path file, long interval) {
        close();
        if (interval < 1) {
            throw new IllegalArgumentException("Debug interval must be positive");
        }
        this.interval = interval;
        lastFlush = -1;
        try {
            output = Files.newBufferedWriter(file);
        } catch (IOException e) {
            System.err.println("Cannot open decision log: " + e);
        }
    }

    public boolean enabled() {
        return output != null;
    }

    /** Supply JSON-friendly scalars, lists or maps. Values persist until replaced or removed. */
    public void set(String key, Object value) {
        if (enabled()) {
            values.put(key, value);
        }
    }

    public void remove(String key) {
        values.remove(key);
    }

    public void flushIfDue(long gameLoop) {
        if (enabled() && (lastFlush < 0 || gameLoop / interval > lastFlush / interval)) {
            flush(gameLoop);
        }
    }

    public void flush(long gameLoop) {
        if (!enabled() || gameLoop <= lastFlush) {
            return;
        }
        try {
            output.write(json.writeValueAsString(Map.of("gameLoop", gameLoop, "decisions", values)));
            output.newLine();
            output.flush();
            lastFlush = gameLoop;
        } catch (IOException e) {
            System.err.println("Disabling decision log: " + e);
            close();
        }
    }

    public void close() {
        if (enabled()) {
            try {
                output.close();
            } catch (IOException e) {
                System.err.println("Cannot close decision log: " + e);
            }
            output = null;
        }
        values.clear();
    }
}
