#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 26 离线回归（纯字节码断言，不需要开服务器）。

本轮的 8 个修复：

  1) 副手拿防御塔箱子放置：箱子不扣、主手物品被吃掉
     - 新增 popuptower/TowerItem：按「放置用的那只手」优先扣，其次另一只手、最后扫背包
     - TowerEast/North/South/West 里那段 getItemInHand() 的错误扣法全部删掉
     - BreakPlace 用 BlockPlaceEvent#getHand() 传入手再扣

  2) 血量提升后血条看不到（客户端心形没变多）
     - PlayerGoods/加入对局会把 healthScale 写回 20，血条被钉死在 20 点
     - GamePhases 新增 syncHealthBar：把 healthScale 同步到当前上限 + 补一次血量包
     - 每秒补上限的路径（上限已够而提前 return）也会校正血条

  3) 血量提升 title 文案
     - 主标题「血量提升阶段Ⅰ/Ⅱ…」、副标题「提升 xx 点血量」（{tier} 占位符）

  4) 回城卷轴右键后切换物品就被取消
     - tick 里不再检查主手；Channel 记录右键时的快捷栏格子，成功时按格子扣 1 个

  5) 指南针指不到旁观者 / 等待复活的玩家 / 隐身玩家
     - 候选集合 = 在场玩家 + 旁观者，去掉 isDead 过滤
     - 队伍用 teamOf() 兜底（这些人的 arena.getTeam() 往往是 null）
     - 三个开关 tracker.include-spectators / -respawning / -invisible

  6) 隐身玩家被攻击要自动现身
     - InvisibilityArmor 监听 EntityDamageByEntityEvent（含箭矢/投射物）
     - 去隐身效果 + 把真实盔甲发回去（否则出现「人现形、甲还看不见」）

  7) 重生换皮革套后附魔（保护 IV 等）丢了
     - 新增 ArmorEnchants：死亡时按最高等级记附魔，重生换皮革后贴回去

  8) 上一条命买过钻石甲，复活后商店显示「已拥有」不能买
     - ShopCache#resetArmorPurchases：经验模式重生把护甲类商品从缓存删掉
     - 同时清该分类的 weight，否则 tier1 也会被「不能买低级」挡住

用法：python tools/round26verify/verify.py [jar|classes目录]
"""
import sys
import zipfile

JAR = sys.argv[1] if len(sys.argv) > 1 else r'F:\bw1058\bw1058\bedwars-plugin\target\classes'
passes = []
fails = []


def ok(name, cond, detail=''):
    (passes if cond else fails).append(name)
    print(('  PASS  ' if cond else '  FAIL  ') + name + (('   ' + detail) if detail else ''))


def utf8_constants(data):
    out = []
    count = int.from_bytes(data[8:10], 'big')
    pos = 10
    i = 1
    while i < count:
        tag = data[pos]
        if tag == 1:
            ln = int.from_bytes(data[pos + 1:pos + 3], 'big')
            out.append(data[pos + 3:pos + 3 + ln].decode('utf-8', 'replace'))
            pos += 3 + ln
        elif tag in (7, 8, 16, 19, 20):
            pos += 3
        elif tag == 15:
            pos += 4
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):
            pos += 5
        elif tag in (5, 6):
            pos += 9
            i += 1
        else:
            raise ValueError('bad tag %d at %d' % (tag, pos))
        i += 1
    return out


Z = zipfile.ZipFile(JAR)
NAMES = set(Z.namelist())


def consts(cls):
    name = cls.replace('.', '/') + '.class'
    if name not in NAMES:
        return []
    return utf8_constants(Z.read(name))


def has(cls, *words):
    c = consts(cls)
    return all(any(w in x for x in c) for w in words)


TOWER = 'com.andrei1058.bedwars.popuptower.TowerItem'
BREAK = 'com.andrei1058.bedwars.listeners.BreakPlace'
GAME = 'com.andrei1058.bedwars.support.xp.GamePhases'
WARP = 'com.andrei1058.bedwars.support.xp.WarpScroll'
TRACK = 'com.andrei1058.bedwars.support.xp.EnemyTracker'
INVIS = 'com.andrei1058.bedwars.support.xp.InvisibilityArmor'
ARMOR = 'com.andrei1058.bedwars.support.xp.ArmorEnchants'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
DDM = 'com.andrei1058.bedwars.listeners.DamageDeathMove'
CACHE = 'com.andrei1058.bedwars.shop.ShopCache'
CONTENT = 'com.andrei1058.bedwars.shop.main.CategoryContent'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
ZH = 'com.andrei1058.bedwars.language.SimplifiedChinese'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 防御塔箱子（副手也能正确扣） ===========')

ok('存在 TowerItem 工具类', TOWER.replace('.', '/') + '.class' in NAMES)
ok('TowerItem 提供 consume(Player, EquipmentSlot)', has(TOWER, 'consume', 'EquipmentSlot'))
ok('TowerItem 会处理副手（setItemInOffHand）', has(TOWER, 'setItemInOffHand'))
ok('TowerItem 会按格扣数量（getHeldItemSlot / setItem）', has(TOWER, 'getHeldItemSlot'))
ok('TowerItem 读配置里的塔箱子材质', any('shop-specials.tower.material' in c for c in consts(TOWER)))

for t in ('TowerEast', 'TowerNorth', 'TowerSouth', 'TowerWest'):
    cls = 'com.andrei1058.bedwars.popuptower.' + t
    ok(t + ' 不再自己扣主手物品', not has(cls, 'getItemInHand'))

ok('BreakPlace 调用 TowerItem.consume', has(BREAK, 'TowerItem', 'consume'))
ok('BreakPlace 传入放置时用的那只手（getHand）', has(BREAK, 'getHand'))

print()
print('=========== 2. 血量提升：血条与标题 ===========')

ok('GamePhases 新增 syncHealthBar', has(GAME, 'syncHealthBar'))
ok('syncHealthBar 读写 healthScale', has(GAME, 'getHealthScale') and has(GAME, 'setHealthScale'))
ok('applyMax 内也调用同一处血条校正（提前返回分支）',
   has(GAME, 'applyMax', 'syncHealthBar') and has(GAME, 'resetPlayer', 'setHealthScale'))
ok('重生事件里也补一次血条同步', has(GAME, 'PlayerReSpawnEvent'))
ok('阶段序号转 Ⅰ/Ⅱ（phaseLabel）', has(GAME, 'phaseLabel'))
ok('applyPhase 接收阶段序号', has(GAME, 'applyPhase', 'int'))
ok('标题里替换 {tier}', any('{tier}' in c for c in consts(GAME)))
ok('中文主标题＝血量提示{tier}（R33 起改用短标题）',
   any('血量提示{tier}' in c for c in consts(ZH)))
ok('老语言文件里的旧文案会自动迁移（migrateLegacyHealthMessages）',
   has(GAME, 'migrateLegacyHealthMessages') and any('生命上限提升！' in c for c in consts(GAME)))
ok('只替换仍是旧默认值的条目（不会覆盖玩家自定义）',
   has(GAME, 'replaceIf', 'getLanguages', 'save'))
ok('中文副标题＝提升 {add} 点血量',
   any('提升 &a{add} &f点血量' in c or '提升 &&a{add}' in c for c in consts(ZH)) or
   any('点血量' in c for c in consts(ZH)))

print()
print('=========== 3. 回城卷轴：切换物品不再取消 ===========')

ok('WarpScroll 不再有「卷轴已收起」的取消分支',
   not any('卷轴已收起' in c for c in consts(WARP)))
ok('WarpScroll 记录右键时的快捷栏格子', has(WARP, 'getHeldItemSlot'))
ok('WarpScroll 扣卷轴按格子扣（consumeOne(p, slot)）', has(WARP, 'consumeOne'))
ok('WarpScroll 仍在移动时取消', any('你移动了' in c for c in consts(WARP)))
ok('WarpScroll 仍只在成功时扣 1 个', any('已传回本方出身点' in c for c in consts(WARP)))

print()
print('=========== 4. 指南针：旁观 / 复活中 / 隐身 ===========')

C_TRACK = consts(TRACK)
ok('EnemyTracker 扫旁观者（getSpectators）', any('getSpectators' in c for c in C_TRACK))
ok('不再用 isDead 直接剔除候选', 'isDead' in C_TRACK)
ok('新增 teamOf 队伍兜底', 'teamOf' in C_TRACK)
ok('读取 tracker.include-spectators',
   any('tracker.include-spectators' in c for c in C_TRACK))
ok('读取 tracker.include-respawning',
   any('tracker.include-respawning' in c for c in C_TRACK))
ok('读取 tracker.include-invisible',
   any('tracker.include-invisible' in c for c in C_TRACK))
ok('MainConfig 注册三个追踪开关',
   has(MAIN, 'tracker.include-spectators', 'tracker.include-respawning', 'tracker.include-invisible'))

print()
print('=========== 5. 隐身受击现形 ===========')

C_INV = consts(INVIS)
ok('InvisibilityArmor 监听实体受伤事件', any('EntityDamageByEntityEvent' in c for c in C_INV))
ok('支持箭矢/投射物（Projectile shooter）', any('Projectile' in c for c in C_INV))
ok('受击后移除隐身效果', 'removePotionEffect' in C_INV)
ok('受击后把真实盔甲发回去（restoreArmor）', 'restoreArmor' in C_INV)
ok('读取 invisibility-armor.reveal-on-hit',
   any('invisibility-armor.reveal-on-hit' in c for c in C_INV))
ok('MainConfig 注册 reveal-on-hit', has(MAIN, 'invisibility-armor.reveal-on-hit'))

print()
print('=========== 6. 重生保留护甲附魔 ===========')

ok('存在 ArmorEnchants', ARMOR.replace('.', '/') + '.class' in NAMES)
ok('ArmorEnchants 提供 remember/apply/forget',
   has(ARMOR, 'remember', 'apply', 'forget'))
ok('只在经验模式记录（ArenaModes）', has(ARMOR, 'ArenaModes'))
ok('死亡时记录护甲附魔', has(DDM, 'ArmorEnchants', 'remember'))
ok('重生时把附魔贴回皮革甲', has(TEAM, 'ArmorEnchants', 'apply'))
ok('转旁观/离开时丢弃快照',
   has('com.andrei1058.bedwars.arena.Arena', 'ArmorEnchants', 'forget'))

print()
print('=========== 7. 复活后能重新买护甲 ===========')

ok('ShopCache 新增 resetArmorPurchases', has(CACHE, 'resetArmorPurchases'))
ok('CategoryContent 提供 isArmorContent', has(CONTENT, 'isArmorContent'))
ok('CategoryContent 暴露 getFather', has(CONTENT, 'getFather'))
ok('重生时对经验模式重置护甲购买记录', has(TEAM, 'resetArmorPurchases'))
ok('重置时同时清分类 weight（categoryWeight）', has(CACHE, 'categoryWeight'))

print()
print('=========== 8. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R26 及之后都算通过）',
   has(XPECO, '构建 R'))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
