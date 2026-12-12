package com.andrei1058.spigot.sidebar.v1_21_R1;

import com.andrei1058.spigot.sidebar.PlaceholderProvider;
import com.andrei1058.spigot.sidebar.PlayerTab;
import com.andrei1058.spigot.sidebar.ScoreLine;
import com.andrei1058.spigot.sidebar.SidebarLine;
import com.andrei1058.spigot.sidebar.SidebarObjective;
import com.andrei1058.spigot.sidebar.VersionedTabGroup;
import com.andrei1058.spigot.sidebar.WrappedSidebar;
import org.bukkit.Bukkit;
import org.bukkit.ChatColor;
import org.bukkit.entity.Player;
import org.bukkit.scoreboard.DisplaySlot;
import org.bukkit.scoreboard.Objective;
import org.bukkit.scoreboard.RenderType;
import org.bukkit.scoreboard.Scoreboard;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.Collection;
import java.util.LinkedList;

/**
 * Paper 1.21.x 侧边栏公共 API 实现（无 NMS）。
 * 基类 WrappedSidebar 负责行管理/占位符/动画；本类只提供版本层回调：
 * - createObjective：注册 Bukkit Objective（侧边栏或血量）
 * - createScore / ScoreLineImpl：隐藏色码 entry + Team prefix 承载文本（刷新不重建防闪烁）
 * - sendScore：血量数值写入 health objective
 * - createPlayerTab / sendHeaderFooter：tab 前后缀与页眉页脚
 */
public class SidebarImpl extends WrappedSidebar {

    private final Scoreboard scoreboard;
    private Objective healthObjective;

    public SidebarImpl(@NotNull SidebarLine title, @NotNull Collection<SidebarLine> lines, Collection<PlaceholderProvider> placeholderProvider) {
        super(title, lines, placeholderProvider);
        this.scoreboard = Bukkit.getScoreboardManager().getNewScoreboard();
    }

    // ================= 版本层回调（provider 调用） =================

    @Override
    public ScoreLine createScore(@NotNull SidebarLine line, int score, @NotNull String color) {
        return new ScoreLineImpl(this, line, score, color);
    }

    @Override
    public SidebarObjective createObjective(@NotNull String name, boolean health, @NotNull SidebarLine title, int type) {
        Objective obj = scoreboard.registerNewObjective(name, health ? "health" : "dummy", colorize(title.getLine()));
        if (health) {
            obj.setRenderType(RenderType.HEARTS);
            obj.setDisplaySlot(DisplaySlot.BELOW_NAME);
            this.healthObjective = obj;
        } else {
            obj.setDisplaySlot(DisplaySlot.SIDEBAR);
        }
        return new ObjectiveImpl(obj, title);
    }

    /** 基类 setPlayerHealth 经 provider.sendScore 调到这里。 */
    public void sendScore(@NotNull WrappedSidebar sidebar, @NotNull String playerName, int score) {
        if (healthObjective != null) {
            healthObjective.getScore(playerName).setScore(score);
        }
    }

    // ================= WrappedSidebar 覆盖 =================

    @Override
    public void add(@NotNull Player player) {
        player.setScoreboard(scoreboard);
    }

    @Override
    public void remove(@NotNull Player player) {
        if (player.getScoreboard().equals(scoreboard)) {
            player.setScoreboard(Bukkit.getScoreboardManager().getMainScoreboard());
        }
    }

    @Override
    public void playerTabRefreshAnimation() {
        for (VersionedTabGroup tab : getTabViewInternal()) {
            tab.refreshContent();
        }
    }

    @Override
    public void playerHealthRefreshAnimation() {
        // RenderType.HEARTS 由服务器自动同步，无需手动刷新
    }

    @Override
    public @NotNull LinkedList<Player> getReceivers() {
        LinkedList<Player> players = new LinkedList<>();
        for (String entry : scoreboard.getEntries()) {
            Player p = Bukkit.getPlayerExact(entry);
            if (p != null && p.isOnline()) players.add(p);
        }
        return players;
    }

    @Override
    public Scoreboard getScoreboard() {
        return scoreboard;
    }

    @SuppressWarnings("unchecked")
    private LinkedList<VersionedTabGroup> getTabViewInternal() {
        try {
            var f = WrappedSidebar.class.getDeclaredField("tabView");
            f.setAccessible(true);
            return (LinkedList<VersionedTabGroup>) f.get(this);
        } catch (Exception e) {
            return new LinkedList<>();
        }
    }

    /** 给 PlayerListImpl 的 Bukkit Team 工厂（主计分板全局生效，tab 与名牌通用）。 */
    public Team newTabTeam(String identifier) {
        String name = "bw" + Math.abs(identifier.hashCode());
        if (name.length() > 16) name = name.substring(0, 16);
        Team team = Bukkit.getScoreboardManager().getMainScoreboard().getTeam(name);
        if (team == null) team = Bukkit.getScoreboardManager().getMainScoreboard().registerNewTeam(name);
        return team;
    }

    public Objective getHealthObjectiveBukkit() {
        return healthObjective;
    }

    private static String colorize(String s) {
        return s == null ? "" : ChatColor.translateAlternateColorCodes('&', s);
    }

    /** 行实现：色码 entry + Team prefix/suffix。 */
    public static class ScoreLineImpl implements ScoreLine {

        private final SidebarImpl sidebar;
        private SidebarLine line;
        private final String color;
        private int scoreAmount;
        private Team team;
        private boolean created;

        public ScoreLineImpl(SidebarImpl sidebar, @NotNull SidebarLine text, int score, @NotNull String color) {
            this.sidebar = sidebar;
            this.line = text;
            this.scoreAmount = score;
            this.color = color;
        }

        private Team team() {
            if (team == null) {
                String name = "BW" + Math.abs(color.hashCode());
                if (name.length() > 16) name = name.substring(0, 16);
                team = sidebar.scoreboard.getTeam(name);
                if (team == null) team = sidebar.scoreboard.registerNewTeam(name);
                team.addEntry(color);
            }
            return team;
        }

        private String render() {
            String content = line instanceof SidebarLineAnimated
                    ? ((SidebarLineAnimated) line).getValue()
                    : line.getLine();
            return colorize(content);
        }

        @Override
        public boolean refreshContent() {
            Team t = team();
            if (!created) {
                sidebar.getSidebarObjective();
                created = true;
            }
            String text = render();
            if (text.length() > 32) {
                t.setPrefix(text.substring(0, 32));
                t.setSuffix(text.length() > 64 ? text.substring(32, 64) : text.substring(32));
            } else {
                t.setPrefix(text);
                t.setSuffix("");
            }
            return true;
        }

        @Override
        public void sendCreateToAllReceivers() {
            refreshContent();
        }

        @Override
        public void sendCreate(@NotNull Player player) {
            refreshContent();
        }

        @Override
        public void sendRemove(@NotNull Player player) {
            sidebar.scoreboard.resetScores(color);
        }

        @Override
        public void sendRemoveToAllReceivers() {
            sidebar.scoreboard.resetScores(color);
        }

        @Override
        public void sendUpdate(@NotNull Player player) {
            refreshContent();
        }

        @Override
        public void sendUpdateToAllReceivers() {
            refreshContent();
        }

        @Override
        public @NotNull SidebarLine getLine() {
            return line;
        }

        @Override
        public void setLine(@NotNull SidebarLine line) {
            this.line = line;
            refreshContent();
        }

        @Override
        public int getScoreAmount() {
            return scoreAmount;
        }

        @Override
        public void setScoreAmount(int score) {
            this.scoreAmount = score;
        }

        @Override
        public @NotNull String getColor() {
            return color;
        }
    }

    /** 目标适配：标题刷新走 Bukkit Objective。 */
    public static class ObjectiveImpl implements SidebarObjective {

        private final Objective objective;
        private SidebarLine title;

        public ObjectiveImpl(Objective objective, SidebarLine title) {
            this.objective = objective;
            this.title = title;
        }

        @Override
        public void setTitle(@NotNull SidebarLine title) {
            this.title = title;
            refreshTitle();
        }

        @Override
        public @NotNull SidebarLine getTitle() {
            return title;
        }

        @Override
        public void sendCreate(@NotNull Player player) {
            // objective 随 scoreboard 分发自动可见
        }

        @Override
        public void sendUpdate() {
            refreshTitle();
        }

        @Override
        public void sendRemove(@NotNull Player player) {
            objective.unregister();
        }

        @Override
        public @NotNull String getName() {
            return objective.getName();
        }

        @Override
        public boolean refreshTitle() {
            String content = title instanceof SidebarLineAnimated
                    ? ((SidebarLineAnimated) title).getValue()
                    : title.getLine();
            objective.setDisplayName(colorize(content));
            return true;
        }
    }
}
