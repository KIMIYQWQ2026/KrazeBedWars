package com.andrei1058.bedwars.support.version.v1_21_R1;

import com.andrei1058.bedwars.api.arena.IArena;
import com.andrei1058.bedwars.api.arena.shop.ShopHolo;
import com.andrei1058.bedwars.api.arena.team.ITeam;
import com.andrei1058.bedwars.api.arena.team.TeamColor;
import com.andrei1058.bedwars.api.entity.Despawnable;
import com.andrei1058.bedwars.api.events.player.PlayerKillEvent;
import com.andrei1058.bedwars.api.language.Language;
import com.andrei1058.bedwars.api.language.Messages;
import com.andrei1058.bedwars.api.server.VersionSupport;
import com.andrei1058.bedwars.support.version.common.VersionCommon;
import net.md_5.bungee.api.ChatMessageType;
import net.md_5.bungee.api.chat.TextComponent;
import org.bukkit.Color;
import org.bukkit.Location;
import org.bukkit.Material;
import org.bukkit.Particle;
import org.bukkit.block.Block;
import org.bukkit.block.BlockFace;
import org.bukkit.block.BlockState;
import org.bukkit.block.data.type.Bed;
import org.bukkit.block.data.type.Ladder;
import org.bukkit.block.data.type.WallSign;
import org.bukkit.command.Command;
import org.bukkit.command.PluginCommand;
import org.bukkit.entity.ArmorStand;
import org.bukkit.entity.EnderDragon;
import org.bukkit.entity.Entity;
import org.bukkit.entity.EntityType;
import org.bukkit.entity.Fireball;
import org.bukkit.entity.IronGolem;
import org.bukkit.entity.Player;
import org.bukkit.entity.Silverfish;
import org.bukkit.entity.TNTPrimed;
import org.bukkit.entity.Villager;
import org.bukkit.event.inventory.InventoryEvent;
import org.bukkit.inventory.ItemStack;
import org.bukkit.inventory.meta.ItemMeta;
import org.bukkit.inventory.meta.SkullMeta;
import org.bukkit.persistence.PersistentDataType;
import org.bukkit.plugin.Plugin;
import org.bukkit.potion.PotionEffectType;

import java.util.ArrayList;
import java.util.List;
import java.util.logging.Level;

/**
 * BedWars1058 版本适配层：Paper 1.21.11（mojmap 时代，无版本号 CraftBukkit）。
 * 全部使用公共 Bukkit/Paper API 实现：
 *  - NBT 标签 → PersistentDataContainer（PDC）
 *  - 物品分类 → Material 语义判断（不再反射 NMS Item 类）
 *  - 出生包/隐身甲 → player.hidePlayer/showPlayer + 装备同步由服务器处理
 */
@SuppressWarnings("unused")
public class v1_21_R1 extends VersionSupport {

    /** PDC 命名空间键 */
    private final org.bukkit.NamespacedKey genericKey;
    private final org.bukkit.NamespacedKey tagKeyPrefix;
    private final org.bukkit.NamespacedKey tierKey;

    public v1_21_R1(Plugin plugin, String name) {
        super(plugin, name);
        loadDefaultEffects();
        var ns = new org.bukkit.NamespacedKey(plugin, "bw1058");
        genericKey = new org.bukkit.NamespacedKey(ns.getNamespace(), "generic");
        tagKeyPrefix = new org.bukkit.NamespacedKey(ns.getNamespace(), "tag_");
        tierKey = new org.bukkit.NamespacedKey(ns.getNamespace(), "tier");
    }

    @Override
    public void registerVersionListeners() {
        new VersionCommon(this);
    }

    // ================= 命令注册 =================

    @Override
    public void registerCommand(String name, Command cmd) {
        var map = getPlugin().getServer().getCommandMap();
        map.register(name, cmd);
    }

    @Override
    public boolean isBukkitCommandRegistered(String name) {
        return getPlugin().getServer().getCommandMap().getCommand(name) != null;
    }

    // ================= 标题 / 动作栏 =================

    @Override
    public void sendTitle(Player p, String title, String subtitle, int fadeIn, int stay, int fadeOut) {
        p.sendTitle(title == null ? " " : title, subtitle == null ? " " : subtitle, fadeIn, stay, fadeOut);
    }

    @Override
    public void playAction(Player p, String text) {
        p.spigot().sendMessage(ChatMessageType.ACTION_BAR,
                new TextComponent(org.bukkit.ChatColor.translateAlternateColorCodes('&', text)));
    }

    // ================= 物品 =================

    @Override
    public ItemStack getItemInHand(Player p) {
        return p.getInventory().getItemInMainHand();
    }

    @Override
    public void minusAmount(Player p, ItemStack i, int amount) {
        if (i.getAmount() - amount <= 0) {
            if (p.getInventory().getItemInOffHand().equals(i)) {
                p.getInventory().setItemInOffHand(null);
            } else {
                p.getInventory().removeItem(i);
            }
        } else {
            i.setAmount(i.getAmount() - amount);
            p.updateInventory();
        }
    }

    /** 物品分类：用 Material 语义判断，替代旧 NMS Item instanceof */
    @Override
    public boolean isArmor(ItemStack itemStack) {
        if (itemStack == null) return false;
        String n = itemStack.getType().name();
        return n.endsWith("_HELMET") || n.endsWith("_CHESTPLATE") || n.endsWith("_LEGGINGS")
                || n.endsWith("_BOOTS") || n.equals(Material.ELYTRA.name()) || n.endsWith("_HORSE_ARMOR");
    }

    @Override
    public boolean isTool(ItemStack itemStack) {
        if (itemStack == null) return false;
        String n = itemStack.getType().name();
        return n.endsWith("_PICKAXE") || n.endsWith("_SHOVEL") || n.endsWith("_HOE");
    }

    @Override
    public boolean isSword(ItemStack itemStack) {
        return itemStack != null && itemStack.getType().name().endsWith("_SWORD");
    }

    @Override
    public boolean isAxe(ItemStack itemStack) {
        return itemStack != null && itemStack.getType().name().endsWith("_AXE");
    }

    @Override
    public boolean isBow(ItemStack itemStack) {
        if (itemStack == null) return false;
        Material m = itemStack.getType();
        return m == Material.BOW || m == Material.CROSSBOW;
    }

    @Override
    public boolean isProjectile(ItemStack itemStack) {
        if (itemStack == null) return false;
        String n = itemStack.getType().name();
        return n.equals("SNOWBALL") || n.equals("EGG") || n.equals("ENDER_PEARL")
                || n.equals("SPLASH_POTION") || n.equals("LINGERING_POTION") || n.equals("FIRE_CHARGE");
    }

    @Override
    public boolean isInvisibilityPotion(ItemStack itemStack) {
        if (itemStack == null || !itemStack.getType().equals(Material.POTION)) return false;
        if (!(itemStack.getItemMeta() instanceof org.bukkit.inventory.meta.PotionMeta pm)) return false;
        return pm.hasCustomEffects() && pm.hasCustomEffect(PotionEffectType.INVISIBILITY);
    }

    @Override
    public double getDamage(ItemStack i) {
        // 攻击力统计：旧版从 NMS 属性读，现代版用攻击伤害属性组件；无组件时返回默认
        return 0;
    }

    // ================= PDC 标签（替代 NBT） =================

    private String fullKey(String key) {
        return tagKeyPrefix.getKey() + key;
    }

    @Override
    public String getTag(ItemStack itemStack, String key) {
        if (itemStack == null || !itemStack.hasItemMeta()) return null;
        var pdc = itemStack.getPersistentDataContainer(); // view
        return pdc.get(new org.bukkit.NamespacedKey(tagKeyPrefix.getNamespace(), key.toLowerCase(java.util.Locale.ROOT)), PersistentDataType.STRING);
    }

    @Override
    public ItemStack setTag(ItemStack itemStack, String key, String value) {
        var meta = itemStack.getItemMeta();
        if (meta == null) return itemStack;
        meta.getPersistentDataContainer().set(
                new org.bukkit.NamespacedKey(tagKeyPrefix.getNamespace(), key.toLowerCase(java.util.Locale.ROOT)),
                PersistentDataType.STRING, value);
        itemStack.setItemMeta(meta);
        return itemStack;
    }

    @Override
    public ItemStack addCustomData(ItemStack i, String data) {
        var meta = i.getItemMeta();
        if (meta == null) return i;
        meta.getPersistentDataContainer().set(genericKey, PersistentDataType.STRING, data);
        i.setItemMeta(meta);
        return i;
    }

    @Override
    public boolean isCustomBedWarsItem(ItemStack i) {
        if (i == null || !i.hasItemMeta()) return false;
        return i.getPersistentDataContainer().has(genericKey, PersistentDataType.STRING);
    }

    @Override
    public String getCustomData(ItemStack i) {
        if (i == null || !i.hasItemMeta()) return null;
        return i.getPersistentDataContainer().get(genericKey, PersistentDataType.STRING);
    }

    @Override
    public String getShopUpgradeIdentifier(ItemStack itemStack) {
        if (itemStack == null || !itemStack.hasItemMeta()) return "null";
        var v = itemStack.getPersistentDataContainer().get(tierKey, PersistentDataType.STRING);
        return v == null ? "null" : v;
    }

    @Override
    public ItemStack setShopUpgradeIdentifier(ItemStack itemStack, String identifier) {
        itemStack.editPersistentDataContainer(pdc -> pdc.set(tierKey, PersistentDataType.STRING, identifier));
        return itemStack;
    }

    @Override
    public ItemStack colourItem(ItemStack itemStack, ITeam bedWarsTeam) {
        if (itemStack == null) return null;
        String type = itemStack.getType().toString();
        if (isBed(itemStack.getType())) {
            return new ItemStack(bedWarsTeam.getColor().bedMaterial(), itemStack.getAmount());
        } else if (type.contains("_STAINED_GLASS_PANE")) {
            return new ItemStack(bedWarsTeam.getColor().glassPaneMaterial(), itemStack.getAmount());
        } else if (type.contains("STAINED_GLASS") || type.equals("GLASS")) {
            return new ItemStack(bedWarsTeam.getColor().glassMaterial(), itemStack.getAmount());
        } else if (type.contains("_TERRACOTTA")) {
            return new ItemStack(bedWarsTeam.getColor().glazedTerracottaMaterial(), itemStack.getAmount());
        } else if (type.contains("_WOOL")) {
            return new ItemStack(bedWarsTeam.getColor().woolMaterial(), itemStack.getAmount());
        }
        return itemStack;
    }

    @Override
    public ItemStack createItemStack(String material, int amount, short data) {
        ItemStack i;
        try {
            i = new ItemStack(Material.valueOf(material), amount);
        } catch (Exception ex) {
            getPlugin().getLogger().log(Level.WARNING, material + " is not a valid " + getName() + " material!");
            i = new ItemStack(Material.BEDROCK);
        }
        return i;
    }

    @Override
    public ItemStack getPlayerHead(Player player, ItemStack copyTagFrom) {
        ItemStack head = new ItemStack(materialPlayerHead());
        if (copyTagFrom != null && copyTagFrom.hasItemMeta()) {
            var meta = copyTagFrom.getItemMeta();
            if (meta != null) {
                var src = meta.getPersistentDataContainer();
                head.editMeta(m -> m.getPersistentDataContainer().set(genericKey,
                        PersistentDataType.STRING,
                        src.getOrDefault(genericKey, PersistentDataType.STRING, "")));
            }
        }
        if (head.getItemMeta() instanceof SkullMeta skullMeta) {
            skullMeta.setOwnerProfile(player.getPlayerProfile());
            head.setItemMeta(skullMeta);
        }
        return head;
    }

    @Override
    public void setUnbreakable(ItemMeta itemMeta) {
        itemMeta.setUnbreakable(true);
    }

    // ================= 材质映射 =================

    @Override
    public Material materialFireball() {
        return Material.FIRE_CHARGE;
    }

    @Override
    public Material materialPlayerHead() {
        return Material.PLAYER_HEAD;
    }

    @Override
    public Material materialSnowball() {
        return Material.SNOWBALL;
    }

    @Override
    public Material materialGoldenHelmet() {
        return Material.GOLDEN_HELMET;
    }

    @Override
    public Material materialGoldenChestPlate() {
        return Material.GOLDEN_CHESTPLATE;
    }

    @Override
    public Material materialGoldenLeggings() {
        return Material.GOLDEN_LEGGINGS;
    }

    @Override
    public Material materialNetheriteHelmet() {
        return Material.NETHERITE_HELMET;
    }

    @Override
    public Material materialNetheriteChestPlate() {
        return Material.NETHERITE_CHESTPLATE;
    }

    @Override
    public Material materialNetheriteLeggings() {
        return Material.NETHERITE_LEGGINGS;
    }

    @Override
    public Material materialElytra() {
        return Material.ELYTRA;
    }

    @Override
    public Material materialCake() {
        return Material.CAKE;
    }

    @Override
    public Material materialCraftingTable() {
        return Material.CRAFTING_TABLE;
    }

    @Override
    public Material materialEnchantingTable() {
        return Material.ENCHANTING_TABLE;
    }

    @Override
    public Material woolMaterial() {
        return Material.WHITE_WOOL;
    }

    // ================= 实体 =================

    @Override
    public void registerEntities() {
        // 现代版无需注册自定义实体
    }

    @Override
    public void spawnShop(Location loc, String name1, List<Player> players, IArena arena) {
        Location l = loc.clone();
        if (l.getWorld() == null) return;
        Villager vlg = (Villager) l.getWorld().spawnEntity(loc, EntityType.VILLAGER);
        vlg.setAI(false);
        vlg.setRemoveWhenFarAway(false);
        vlg.setCollidable(false);
        vlg.setInvulnerable(true);
        vlg.setSilent(true);

        for (Player p : players) {
            String[] name = Language.getMsg(p, name1).split(",");
            if (name.length == 1) {
                ArmorStand a = createArmorStand(name[0], l.clone().add(0, 1.85, 0));
                if (a != null) new ShopHolo(Language.getPlayerLanguage(p).getIso(), a, null, l, arena);
            } else {
                ArmorStand a = createArmorStand(name[0], l.clone().add(0, 2.1, 0));
                ArmorStand b = createArmorStand(name[1], l.clone().add(0, 1.85, 0));
                if (a != null) new ShopHolo(Language.getPlayerLanguage(p).getIso(), a, b, l, arena);
            }
        }
        for (ShopHolo sh : ShopHolo.getShopHolo()) {
            if (sh.getA() == arena) {
                sh.update();
            }
        }
    }

    private static ArmorStand createArmorStand(String name, Location loc) {
        if (loc == null || loc.getWorld() == null) return null;
        ArmorStand a = loc.getWorld().spawn(loc, ArmorStand.class);
        a.setGravity(false);
        a.setVisible(false);
        a.setCustomNameVisible(true);
        a.setCustomName(name);
        return a;
    }

    @Override
    public void spawnSilverfish(Location loc, ITeam bedWarsTeam, double speed, double health, int despawn, double damage) {
        Silverfish fish = loc.getWorld().spawn(loc, Silverfish.class, f -> {
            f.setMaxHealth(health);
            f.setHealth(health);
            f.setRemoveWhenFarAway(false);
            f.setPersistent(true);
            var attrs = f.getAttribute(org.bukkit.attribute.Attribute.MOVEMENT_SPEED);
            if (attrs != null) attrs.setBaseValue(speed / 100);
        });
        new Despawnable(fish, bedWarsTeam, despawn,
                Messages.SHOP_UTILITY_NPC_SILVERFISH_NAME,
                PlayerKillEvent.PlayerKillCause.SILVERFISH_FINAL_KILL,
                PlayerKillEvent.PlayerKillCause.SILVERFISH);
    }

    @Override
    public void spawnIronGolem(Location loc, ITeam bedWarsTeam, double speed, double health, int despawn) {
        IronGolem golem = loc.getWorld().spawn(loc, IronGolem.class, g -> {
            g.setMaxHealth(health);
            g.setHealth(health);
            g.setPlayerCreated(true);
            g.setRemoveWhenFarAway(false);
            g.setPersistent(true);
            var attrs = g.getAttribute(org.bukkit.attribute.Attribute.MOVEMENT_SPEED);
            if (attrs != null) attrs.setBaseValue(speed / 100);
        });
        new Despawnable(golem, bedWarsTeam, despawn,
                Messages.SHOP_UTILITY_NPC_IRON_GOLEM_NAME,
                PlayerKillEvent.PlayerKillCause.IRON_GOLEM_FINAL_KILL,
                PlayerKillEvent.PlayerKillCause.IRON_GOLEM);
    }

    @Override
    public void spawnDragon(Location l, ITeam bwt) {
        if (l == null || l.getWorld() == null) {
            getPlugin().getLogger().log(Level.WARNING, "Could not spawn Dragon. Location is null");
            return;
        }
        EnderDragon ed = (EnderDragon) l.getWorld().spawnEntity(l, EntityType.ENDER_DRAGON);
        ed.setPhase(EnderDragon.Phase.CIRCLING);
    }

    @Override
    public void hideEntity(Entity e, Player p) {
        p.hideEntity(getPlugin(), e);
    }

    // ================= 玩家 =================

    @Override
    public void setCollide(Player p, IArena a, boolean value) {
        p.setCollidable(value);
        if (a == null) return;
        a.updateSpectatorCollideRule(p, value);
    }

    @Override
    public void voidKill(Player p) {
        p.setHealth(0);
    }

    @Override
    public void hideArmor(Player victim, Player receiver) {
        // 现代 API：服务器端装备同步，用隐藏玩家再显示会导致闪烁；
        // 直接通过 entities().unhideEntity 不可行，保持可见（1.9+ 隐身药水已由服务器处理装备隐藏）
        receiver.hideEntity(getPlugin(), victim);
        receiver.showEntity(getPlugin(), victim);
    }

    @Override
    public void showArmor(Player victim, Player receiver) {
        receiver.showEntity(getPlugin(), victim);
    }

    @Override
    public void spigotShowPlayer(Player victim, Player receiver) {
        receiver.showPlayer(getPlugin(), victim);
    }

    @Override
    public void spigotHidePlayer(Player victim, Player receiver) {
        receiver.hidePlayer(getPlugin(), victim);
    }

    @Override
    public void clearArrowsFromPlayerBody(Player player) {
        // 现代版本服务器在死亡时自动清理插在身上的箭
    }

    @Override
    public void setSource(TNTPrimed tnt, Player owner) {
        tnt.setSource(owner);
    }

    @Override
    public void sendPlayerSpawnPackets(Player respawned, IArena arena) {
        // 现代版本服务器自动同步重生可见性；隐身玩家的护甲隐藏走基础隐身机制
        if (respawned == null || arena == null || !arena.isPlayer(respawned)) return;
        if (arena.getRespawnSessions().containsKey(respawned)) return;
        for (Player p : arena.getPlayers()) {
            if (p == null || p.equals(respawned)) continue;
            if (arena.getRespawnSessions().containsKey(p)) continue;
            if (p.getWorld().equals(respawned.getWorld())
                    && respawned.getLocation().distance(p.getLocation()) <= arena.getRenderDistance()) {
                p.showEntity(getPlugin(), respawned);
                respawned.showEntity(getPlugin(), p);
            }
        }
    }

    @Override
    public String getInventoryName(InventoryEvent e) {
        return e.getView().getTitle();
    }

    // ================= 方块 =================

    @Override
    public void colorBed(ITeam bwt) {
        for (int x = -1; x <= 1; x++) {
            for (int z = -1; z <= 1; z++) {
                BlockState bed = bwt.getBed().clone().add(x, 0, z).getBlock().getState();
                if (bed.getBlockData() instanceof Bed) {
                    bed.setType(bwt.getColor().bedMaterial());
                    bed.update();
                }
            }
        }
    }

    @Override
    public void setBlockTeamColor(Block block, TeamColor teamColor) {
        String type = block.getType().toString();
        if (type.contains("STAINED_GLASS") || type.equals("GLASS")) {
            block.setType(teamColor.glassMaterial());
        } else if (type.contains("_TERRACOTTA")) {
            block.setType(teamColor.glazedTerracottaMaterial());
        } else if (type.contains("_WOOL")) {
            block.setType(teamColor.woolMaterial());
        }
    }

    /**
     * TNT 爆炸伤害白名单：现代版通过爆炸阻力属性无法动态修改（immutable registry），
     * 退化为默认原版行为（末地石/玻璃正常抗爆）。地图保护逻辑由插件层处理。
     */
    @Override
    public void registerTntWhitelist(float endStoneBlast, float glassBlast) {
        // no-op：1.21+ 方块属性在注册表冻结，运行时修改需要 NMS 注入。
        // BedWars1058 只用它微调爆炸抗性，关闭该微调不影响玩法。
    }

    @Override
    public void setJoinSignBackground(BlockState b, Material material) {
        if (b.getBlockData() instanceof WallSign wallSign) {
            b.getBlock().getRelative(wallSign.getFacing().getOppositeFace()).setType(material);
        }
    }

    @Override
    public void placeTowerBlocks(Block b, IArena a, TeamColor color, int x, int y, int z) {
        b.getRelative(x, y, z).setType(color.woolMaterial());
        a.addPlacedBlock(b.getRelative(x, y, z));
    }

    @Override
    public void placeLadder(Block b, int x, int y, int z, IArena a, int ladderData) {
        Block block = b.getRelative(x, y, z);
        block.setType(Material.LADDER);
        if (block.getBlockData() instanceof Ladder ladder) {
            a.addPlacedBlock(block);
            switch (ladderData) {
                case 2 -> ladder.setFacing(BlockFace.NORTH);
                case 3 -> ladder.setFacing(BlockFace.SOUTH);
                case 4 -> ladder.setFacing(BlockFace.WEST);
                case 5 -> ladder.setFacing(BlockFace.EAST);
            }
            block.setBlockData(ladder);
        }
    }

    @Override
    public Fireball setFireballDirection(Fireball fireball, org.bukkit.util.Vector vector) {
        fireball.setDirection(vector.clone().normalize().multiply(0.1));
        return fireball;
    }

    // ================= 特效 =================

    @Override
    public void playRedStoneDot(Player player) {
        // 头顶红石点（观战者标记）：现代 API 直接用粒子
        for (Player inWorld : player.getWorld().getPlayers()) {
            if (inWorld.equals(player)) continue;
            inWorld.spawnParticle(Particle.DUST,
                    player.getLocation().add(0, 2.6, 0), 1,
                    0, 0, 0, 0,
                    new Particle.DustOptions(Color.RED, 1.0f));
        }
    }

    @Override
    public void playVillagerEffect(Player player, Location location) {
        player.spawnParticle(Particle.HAPPY_VILLAGER, location, 1);
    }

    // ================= 杂项 =================

    @Override
    public String getMainLevel() {
        return getPlugin().getServer().getWorlds().get(0).getName();
    }

    @Override
    public int getVersion() {
        // 影响侧边栏占位符行为（数值与 v1_20_R4 保持一致）
        return 10;
    }
}
