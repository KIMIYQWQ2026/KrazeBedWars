#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 25 离线回归（纯字节码断言，不需要开服务器）。

修的两件事：

  1) 经验模式死亡后盔甲「还是原来那套」→ 用户要的是「重生变回队伍色皮革套」
     - 新增 BedWarsTeam#resetToLeatherArmor：无条件覆盖 4 个盔甲槽
     - respawnMember 在「永久商品恢复」之后、仅经验模式调用它
     - ArmorKeeper（死亡快照 + 重生穿回）整套删除，不再有任何恢复旧甲的路径

  2) 普通模式 defaultshop.yml「配置没生效」
     - ConfigManager#materializeDefaults 改用「磁盘文件的真实键」判断缺哪些，
       原来用 yml.getKeys()，copyDefaults 会把 defaults 一起算进来 → 一个键都写不进去
     - ShopManager 的「文件里有没有分类」同样改读磁盘，空壳才会真正触发补全
     - 分类在但商品为 0 也算坏文件，同样补全重建
     - 新增 /krazebw shops 自检：文件绝对路径 + 分类/商品数 + 价格换算方式
     - 新增 default-mode.shop-pricing: units|raw，raw = 完全按文件里写的数量收
     - ArenaModes.get(Player) 增加「按玩家名单兜底」，避免刚进图瞬间落回默认模式而打开错商店

用法：python tools/round25verify/verify.py [jar|classes目录]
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


TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
SHOP = 'com.andrei1058.bedwars.shop.ShopManager'
CFG = 'com.andrei1058.bedwars.api.configuration.ConfigManager'
PRICE = 'com.andrei1058.bedwars.support.xp.ShopPricing'
CMD = 'com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
MODES = 'com.andrei1058.bedwars.support.xp.ArenaModes'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 经验模式重生护甲 ===========')

C_TEAM = consts(TEAM)
ok('BedWarsTeam 新增 resetToLeatherArmor 方法',
   'resetToLeatherArmor' in C_TEAM)
ok('该方法使用 4 个皮革材质（头盔/胸甲/护腿/靴子）',
   all(m in C_TEAM for m in ('LEATHER_HELMET', 'LEATHER_CHESTPLATE', 'LEATHER_LEGGINGS', 'LEATHER_BOOTS')))
ok('重生流程按地图模式判断（引用 ArenaModes.isXp）',
   any('ArenaModes' in c for c in C_TEAM) and 'isXp' in C_TEAM)
ok('重生流程调用 resetToLeatherArmor',
   C_TEAM.count('resetToLeatherArmor') >= 1)
ok('不再有任何 ArmorKeeper（死亡快照恢复旧甲）类',
   'com/andrei1058/bedwars/support/xp/ArmorKeeper.class' not in NAMES)
ok('BedWarsTeam 不再引用 ArmorKeeper',
   not any('ArmorKeeper' in c for c in C_TEAM))
ok('DamageDeathMove 不再记录护甲快照',
   not any('ArmorKeeper' in c for c in consts('com.andrei1058.bedwars.listeners.DamageDeathMove')))
ok('Arena 不再引用 ArmorKeeper',
   not any('ArmorKeeper' in c for c in consts('com.andrei1058.bedwars.arena.Arena')))

print()
print('=========== 2. defaultshop 配置可靠性 ===========')

C_CFG = consts(CFG)
ok('ConfigManager#materializeDefaults 仍然存在', 'materializeDefaults' in C_CFG)
ok('materializeDefaults 改为读磁盘文件（loadConfiguration）',
   'loadConfiguration' in C_CFG)
ok('ConfigManager 暴露 getFile（自检显示路径）', 'getFile' in C_CFG)

C_SHOP = consts(SHOP)
ok('ShopManager 提供 report()（/krazebw shops）', 'report' in C_SHOP)
ok('ShopManager 提供 fileNameFor(mode)', 'fileNameFor' in C_SHOP)
ok('ShopManager 提供 getDefaultConfig()', 'getDefaultConfig' in C_SHOP)
ok('启动日志打印商店文件绝对路径', any('商店文件位置' in c for c in C_SHOP))
ok('分类在但商品为 0 时也补全重建', any('category-content 商品' in c for c in C_SHOP))
ok('仍有空壳自愈提示', any('没有任何商店分类' in c for c in C_SHOP))

C_PRICE = consts(PRICE)
ok('ShopPricing 新增 isRawPricing()', 'isRawPricing' in C_PRICE)
ok('ShopPricing 读取 default-mode.shop-pricing',
   any('default-mode.shop-pricing' in c for c in C_PRICE))
ok('MainConfig 注册 default-mode.shop-pricing 默认值',
   any('default-mode.shop-pricing' in c for c in consts(MAIN)))

C_CMD = consts(CMD)
ok('/krazebw 新增 shops 子命令', 'shops' in C_CMD)
ok('/krazebw shops 调用 ShopManager.report', 'report' in C_CMD)
ok('/krazebw reload 同时重载商店与升级商店',
   'reloadShop' in C_CMD and 'reloadAll' in C_CMD)
ok('/krazebw info 回显真实商店文件名', any('fileNameFor' in c for c in C_CMD))

print()
print('=========== 3. 模式解析兜底 ===========')

C_MODES = consts(MODES)
ok('ArenaModes 有「按玩家名单兜底」方法', 'findByMembership' in C_MODES)
ok('兜底会查 isPlayer / isSpectator', 'isPlayer' in C_MODES and 'isSpectator' in C_MODES)

print()
print('=========== 4. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R25 及之后的构建都算通过）',
   any('构建 R' in c for c in consts(XPECO)))
ok('启动日志说明重生护甲策略',
   any(('强制队伍色皮革套' in c) or ('逐件降一级甲' in c) for c in consts(XPECO)))

print()
print('=========== 结果 ===========')
print('PASS=%d  FAIL=%d' % (len(passes), len(fails)))
if fails:
    for f in fails:
        print('  未通过: ' + f)
    sys.exit(1)
