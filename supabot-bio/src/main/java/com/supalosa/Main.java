package com.supalosa;

import com.github.ocraft.s2client.bot.S2Coordinator;
import com.github.ocraft.s2client.bot.setting.PlayerSettings;
import com.github.ocraft.s2client.protocol.game.*;
import com.supalosa.bot.SupaBot;
import com.supalosa.bot.debug.JFrameDebugTarget;

import java.nio.file.Paths;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;

public class Main {

    private static final List<String> LADDER_MAPS = List.of(
            "IncorporealAIE_v4.SC2Map",
            "LeyLinesAIE_v3.SC2Map",
            "MagannathaAIE_v2.SC2Map",
            "PersephoneAIE_v4.SC2Map",
            "PylonAIE_v4.SC2Map",
            "TorchesAIE_v4.SC2Map",
            "UltraloveAIE_v2.SC2Map");

    public static void main(String[] args) {
        String map = LADDER_MAPS.get(ThreadLocalRandom.current().nextInt(LADDER_MAPS.size()));
        System.out.println("Playing on " + map);
        SupaBot supaBot = new SupaBot(true, new JFrameDebugTarget());
        PlayerSettings opponent = S2Coordinator.createComputer(Race.ZERG, Difficulty.VERY_HARD, AiBuild.MACRO);
        LauncherUtils.startSC2(
                args,
                supaBot,
                LocalMap.of(Paths.get(map)),
                false,
                new PlayerSettings[]{opponent});
    }
}
