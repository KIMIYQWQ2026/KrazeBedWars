package com.andrei1058.spigot.sidebar.v1_21_R1;

import com.andrei1058.spigot.sidebar.PlaceholderProvider;
import com.andrei1058.spigot.sidebar.PlayerTab;
import com.andrei1058.spigot.sidebar.SidebarLine;
import com.andrei1058.spigot.sidebar.SidebarLineAnimated;
import com.andrei1058.spigot.sidebar.VersionedTabGroup;
import com.andrei1058.spigot.sidebar.WrappedSidebar;
import org.bukkit.ChatColor;
import org.bukkit.entity.Player;
import org.bukkit.scoreboard.Team;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

import java.util.Collection;

/**
 * 队伍名牌前后缀（tab 列表）公共 API 实现。
 * 用 Bukkit Scoreboard Team（主计分板）承载前缀/后缀/碰撞/可见性。
 */
public class PlayerListImpl implements VersionedTabGroup {

    private final SidebarImpl sidebar;
    private final String identifier;
    private final SidebarLine prefix;
    private final SidebarLine suffix;
    private final PlayerTab.PushingRule pushingRule;
    private final PlayerTab.NameTagVisibility nameTagVisibility;
    private final Collection<PlaceholderProvider> placeholders;

    private Team team;
    private Player subject;

    public PlayerListImpl(SidebarImpl sidebar, String identifier, SidebarLine prefix, SidebarLine suffix,
                          PlayerTab.PushingRule pushingRule, PlayerTab.NameTagVisibility nameTagVisibility,
                          @Nullable Collection<PlaceholderProvider> placeholders) {
        this.sidebar = sidebar;
        this.identifier = identifier;
        this.prefix = prefix;
        this.suffix = suffix;
        this.pushingRule = pushingRule;
        this.nameTagVisibility = nameTagVisibility;
        this.placeholders = placeholders;
    }

    private String render(SidebarLine line) {
        String content = line == null ? ""
                : line instanceof SidebarLineAnimated ? ((SidebarLineAnimated) line).getValue()
                : line.getLine();
        String out = content;
        if (placeholders != null) {
            for (PlaceholderProvider provider : placeholders) {
                out = out.replace(provider.getPlaceholder(), provider.getReplacement());
            }
        }
        return ChatColor.translateAlternateColorCodes('&', out);
    }

    private Team team() {
        if (team == null) team = sidebar.newTabTeam(identifier);
        return team;
    }

    @Override
    public void sendCreateToPlayer(Player player) {
        refreshContent();
    }

    @Override
    public void sendUserCreateToReceivers(@NotNull Player player) {
        add(player);
    }

    @Override
    public void sendUpdateToReceivers() {
        refreshContent();
    }

    @Override
    public void sendRemoveToReceivers() {
        if (team != null) team.unregister();
        team = null;
    }

    @Override
    public boolean refreshContent() {
        Team t = team();
        String p = render(prefix);
        String s = render(suffix);
        t.setPrefix(p.length() > 64 ? p.substring(0, 64) : p);
        t.setSuffix(s.length() > 64 ? s.substring(0, 64) : s);
        return true;
    }

    @Override
    public void add(@NotNull Player player) {
        this.subject = player;
        Team t = team();
        String entry = player.getName();
        if (!t.hasEntry(entry)) t.addEntry(entry);
        if (pushingRule == PlayerTab.PushingRule.PUSH_OTHER_TEAMS) {
            t.setAllowFriendlyFire(false);
            t.setCanSeeFriendlyInvisibles(true);
        } else {
            t.setAllowFriendlyFire(pushingRule == PlayerTab.PushingRule.ALWAYS);
        }
        if (nameTagVisibility == PlayerTab.NameTagVisibility.NEVER) {
            t.setNameTagVisibility(Team.OptionStatus.NEVER);
        } else if (nameTagVisibility == PlayerTab.NameTagVisibility.ALWAYS) {
            t.setNameTagVisibility(Team.OptionStatus.ALWAYS);
        }
        refreshContent();
    }

    @Override
    public void remove(@NotNull Player player) {
        if (team != null && team.hasEntry(player.getName())) team.removeEntry(player.getName());
    }

    @Override
    public void setSubject(@Nullable Player player) {
        if (player != null) {
            add(player);
        } else if (subject != null) {
            remove(subject);
        }
        this.subject = player;
    }

    @Override
    public @Nullable Player getSubject() {
        return subject;
    }

    @Override
    public String getIdentifier() {
        return identifier;
    }
}
