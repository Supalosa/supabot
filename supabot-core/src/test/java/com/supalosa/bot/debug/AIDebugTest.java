package com.supalosa.bot.debug;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;

class AIDebugTest {

    @Test
    void samplesLatestValuesAndClearsThemBetweenGames(@TempDir Path dir) throws IOException {
        AIDebug debug = AIDebug.INSTANCE;
        Path log = dir.resolve("test.jsonl");
        ObjectMapper json = new ObjectMapper();
        try {
            debug.start(log, 5);
            debug.set("plan", "hold");
            debug.flushIfDue(0);
            debug.set("plan", "attack");
            debug.flushIfDue(4);
            debug.flushIfDue(6);
            debug.flushIfDue(10);
            debug.remove("plan");
            debug.flush(12);
            debug.flush(12);

            var lines = Files.readAllLines(log);
            assertThat(lines).hasSize(4);
            assertThat(json.readTree(lines.get(0)).at("/decisions/plan").asText()).isEqualTo("hold");
            assertThat(json.readTree(lines.get(1)).get("gameLoop").asInt()).isEqualTo(6);
            assertThat(json.readTree(lines.get(2)).at("/decisions/plan").asText()).isEqualTo("attack");
            assertThat(json.readTree(lines.get(3)).get("decisions").size()).isZero();

            debug.set("plan", "retreat");
            debug.start(log, 10);
            debug.flushIfDue(0);
            assertThat(json.readTree(Files.readString(log)).get("decisions").size()).isZero();
        } finally {
            debug.close();
        }
    }
}
