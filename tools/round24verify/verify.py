#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 24 离线回归（纯字节码断言，不需要开服务器）。

覆盖用户反馈的四个问题：

  1) 普通模式配置改了不生效 / 重启还是默认
     - 商店构建改成「逐分类容错」，一个分类写错不再让整份商店回退
     - defaultshop.yml 空壳（没有 xxx-category 段）自动按默认内容补全
     - ConfigManager 新增 materializeDefaults()：把 defaults 真正写进文件
     - /bw reload 同时重载 upgrades2.yml + defaultupgrades.yml
  2) 掉虚空前把矿物塞进 2x2 合成栏可以夹带复活
     - 新增 InventoryGuard（主背包 + 盔甲 + 副手 + 光标 + 合成栏）
     - 开局 / 死亡 / 重生死循环 / 转旁观 / 离开对局 / 大厅道具 全部走它
  3) 经验模式死亡后盔甲变回默认皮革套
     - 新增 ArmorKeeper：死亡快照、重生恢复（仅经验模式）
  4) 构建标记 R24

用法：python tools/round24verify/verify.py [jar|classes目录]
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


def has(cls, *needles):
    c = consts(cls)
    return all(any(n in s for s in c) for n in needles)


GUARD = 'com.andrei1058.bedwars.support.xp.InventoryGuard'
ARMOR = 'com.andrei1058.bedwars.support.xp.ArmorKeeper'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
ARENA = 'com.andrei1058.bedwars.arena.Arena'
GOODS = 'com.andrei1058.bedwars.arena.PlayerGoods'
DDM = 'com.andrei1058.bedwars.listeners.DamageDeathMove'
SHOP = 'com.andrei1058.bedwars.shop.ShopManager'
CM = 'com.andrei1058.bedwars.api.configuration.ConfigManager'
UPG = 'com.andrei1058.bedwars.upgrades.UpgradesManager'
RELOAD = 'com.andrei1058.bedwars.commands.bedwars.subcmds.sensitive.Reload'
GEN = 'com.andrei1058.bedwars.configuration.GeneratorsConfig'

print('== 1) 背包 / 合成栏清理 ==')
ok('存在 InventoryGuard', 'com/andrei1058/bedwars/support/xp/InventoryGuard.class' in NAMES)
ok('InventoryGuard 提供 clearAll / clearCrafting',
   has(GUARD, 'clearAll', 'clearCrafting'))
ok('只清 CraftingInventory（不会误清箱子）', has(GUARD, 'CraftingInventory'))
ok('同时清光标上的物品', has(GUARD, 'getItemOnCursor', 'setItemOnCursor'))
ok('开局/重生发放装备走 InventoryGuard',
   has(TEAM, 'InventoryGuard', 'clearAll', 'clearCrafting'))
ok('死亡倒计时开始就清干净（含合成栏）', has(ARENA, 'InventoryGuard', 'clearAll'))
ok('离开对局 / 大厅道具 / 旁观 / 胜利清算统一切背包',
   has(ARENA, 'InventoryGuard', 'clearAll'))
ok('死亡瞬间清合成栏', has(DDM, 'InventoryGuard', 'clearCrafting'))
ok('背包备份/恢复也清合成栏', has(GOODS, 'InventoryGuard'))

print('== 2) 经验模式护甲（R25 起改为重生给皮革套）==')
# R24 曾经加过 ArmorKeeper（死亡快照 + 重生穿回旧甲），R25 按用户要求反过来了：
# 经验模式死后统一变队伍色皮革套，所以 ArmorKeeper 整个删除。
ok('ArmorKeeper 已移除（不再恢复死亡前的护甲）',
   'com/andrei1058/bedwars/support/xp/ArmorKeeper.class' not in NAMES)
ok('改为重置皮革套（BedWarsTeam#resetToLeatherArmor）', has(TEAM, 'resetToLeatherArmor'))
ok('只在经验模式重置（按地图模式判断）', has(TEAM, 'ArenaModes', 'isXp'))
ok('死亡时不再记录护甲快照', not has(DDM, 'ArmorKeeper'))

print('== 3) 普通模式配置可靠加载 ==')
ok('ConfigManager 提供 materializeDefaults', has(CM, 'materializeDefaults'))
ok('商店构建带标签（日志能区分 shop/defaultshop）', has(SHOP, 'buildShop'))
ok('分类级容错：坏分类只跳过自己',
   has(SHOP, '已跳过该分类'))
ok('空壳自愈：检查是否还有任何分类', has(SHOP, 'hasAnyCategory'))
ok('空壳自愈：按默认内容补全', has(SHOP, 'forceDefaults'))
ok('加载结果打印分类数/商品数', has(SHOP, '个分类', '个商品'))
ok('生成器配置首建时就物化默认值', has(GEN, 'materializeDefaults'))

print('== 4) 重载覆盖三套 default 配置 ==')
ok('UpgradesManager 提供 reloadAll', has(UPG, 'reloadAll'))
ok('reloadAll 重新读取两份配置并打日志', has(UPG, '重载', 'defaultupgrades'))
ok('/bw reload 调用 UpgradesManager.reloadAll', has(RELOAD, 'reloadAll'))
ok('/bw reload 同时重载生成器', has(RELOAD, 'GeneratorsManager', 'reloadGeneratorsSettings'))

print('== 5) 构建标记 ==')
ok('XpEconomy 打印构建标记（R24 及之后都算通过）',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', '构建 R'))

print('')
print('RESULT: PASS=%d FAIL=%d' % (len(passes), len(fails)))
if fails:
    for f in fails:
        print('  失败项: ' + f)
    sys.exit(1)
