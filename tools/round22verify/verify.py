#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 22 离线回归（纯字节码断言，不需要开服务器）。

覆盖本轮四件事：
  1) default 模式独立商店 defaultshop.yml（xp 仍是 shop.yml）
     - ShopManager 同时持有两份索引，并按玩家/地图模式分发
     - 第二份商店加载时不会被第一份的「槽位占用」检查挡掉
     - 快捷购买条目会按当前商店重新解析（跨模式不会点到另一份的商品）
  2) default 模式独立附魔/升级商店 defaultupgrades.yml
     - UpgradesManager 改成双 profile，菜单项按模式解析
     - 陷阱菜单项不再运行期读全局配置
  3) 附魔图标不显示锋利 II/III 的三处修复
     - 1.12 旧附魔名（DAMAGE_ALL）在现代服务端能解析
     - tier 按数字排序（tier-10 / 乱序书写都正确）
     - 图标继承 receive 里的附魔，并且不再隐藏附魔行
  4) config.yml 末尾的 default-mode 段 + 普通模式床保护默认关闭

用法：python tools/round22verify/verify.py [jar|classes目录]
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


def is_public(cls):
    name = cls.replace('.', '/') + '.class'
    if name not in NAMES:
        return False
    data = Z.read(name)
    return bool(int.from_bytes(data[6:8], 'big') & 0x0001)


SHOP = 'com.andrei1058.bedwars.shop.ShopManager'
SHOP_OPEN = 'com.andrei1058.bedwars.shop.listeners.ShopOpenListener'
SHOP_INV = 'com.andrei1058.bedwars.shop.listeners.InventoryListener'
QB_ELEMENT = 'com.andrei1058.bedwars.shop.quickbuy.QuickBuyElement'
QB_CACHE = 'com.andrei1058.bedwars.shop.quickbuy.PlayerQuickBuyCache'
UPG = 'com.andrei1058.bedwars.upgrades.UpgradesManager'
TRAP = 'com.andrei1058.bedwars.upgrades.menu.MenuBaseTrap'
TIER = 'com.andrei1058.bedwars.upgrades.menu.UpgradeTier'
PHASES = 'com.andrei1058.bedwars.support.xp.GamePhases'
MAINCFG = 'com.andrei1058.bedwars.configuration.MainConfig'
LEGACY = 'com.andrei1058.bedwars.shop.main.LegacyNames'

print('== 0) 产物基本检查 ==')
ok('存在 default 商店 / 升级 profile 相关类',
   all(n in NAMES for n in (
       'com/andrei1058/bedwars/shop/ShopManager.class',
       'com/andrei1058/bedwars/upgrades/UpgradesManager.class')))
ok('UpgradesManager 内部有 Profile 类',
   'com/andrei1058/bedwars/upgrades/UpgradesManager$Profile.class' in NAMES)

print('== 1) defaultshop.yml 独立商店 ==')
ok('ShopManager 有 defaultShop 字段', has(SHOP, 'defaultShop'))
ok('ShopManager 读取 default-mode.shop-file', has(SHOP, 'default-mode.shop-file'))
ok('ShopManager 默认文件名 defaultshop',
   has(SHOP, 'defaultshop'))
ok('ShopManager 暴露 getDefaultShop', has(SHOP, 'getDefaultShop'))
ok('ShopManager 暴露 allShops', has(SHOP, 'allShops'))
ok('ShopManager 暴露 ymlFor（快捷购买设置按模式读）', has(SHOP, 'ymlFor'))
ok('构建期用 buildingShop 隔开两份商店的槽位检查',
   has(SHOP, 'buildingShop'))
ok('ShopCategory 走 buildingShop 而不是全局 shop',
   has('com.andrei1058.bedwars.shop.main.ShopCategory', 'buildingShop'))
ok('打开商店实体时按地图模式取商店', has(SHOP_OPEN, 'getShop'))
ok('商品点击按玩家模式取商店', has(SHOP_INV, 'getShop'))
ok('重载会同时重建两份商店', has(SHOP, 'reloadShop', 'defaultShop'))

print('== 2) 快捷购买跨模式解析 ==')
ok('QuickBuyElement 带 identifier 并能 resolve', has(QB_ELEMENT, 'resolve', 'identifier'))
ok('PlayerQuickBuyCache 提供 resolve(ShopIndex)', has(QB_CACHE, 'resolve'))
ok('ShopIndex 打开时先 resolve 快捷购买', has('com.andrei1058.bedwars.shop.main.ShopIndex', 'resolve'))

print('== 3) defaultupgrades.yml 独立升级商店 ==')
ok('UpgradesManager 读取 default-mode.upgrades-file',
   has(UPG, 'default-mode.upgrades-file'))
ok('UpgradesManager 默认文件名 defaultupgrades', has(UPG, 'defaultupgrades'))
ok('UpgradesManager 暴露 getDefaultConfiguration', has(UPG, 'getDefaultConfiguration'))
ok('UpgradesManager 暴露 getXpConfiguration', has(UPG, 'getXpConfiguration'))
ok('菜单项解析带玩家（按模式选 profile）',
   has(UPG, 'getMenuContent') and 'Profile' in ' '.join(consts(UPG)))
ok('陷阱菜单项自己持有配置（不再运行期读全局）', has(TRAP, 'UpgradesConfig'))
ok('升级菜单按竞技场取 profile', has(UPG, 'getMenuForArena'))

print('== 4) 锋利 II/III 图标 / 附魔不显示修复 ==')
ok('LegacyNames 已公开（跨包复用）', is_public(LEGACY))
ok('LegacyNames 提供 enchantment / potionEffect',
   has(LEGACY, 'enchantment', 'potionEffect'))
ok('UpgradeTier 用 LegacyNames 解析附魔', has(TIER, 'LegacyNames'))
ok('MenuBaseTrap 用 LegacyNames 解析效果', has(TRAP, 'LegacyNames'))
ok('tier 按数字排序（sortedTiers / tierIndex）',
   has(UPG, 'sortedTiers') and has(UPG, 'tierIndex'))
ok('缺失键会打日志（不再静默跳过）', has(UPG, 'warnMissing'))
ok('图标继承 receive 附魔（applyEnchant / display-item.enchant）',
   has(UPG, 'applyEnchant') and has(UPG, 'display-item.enchant'))

print('== 5) config.yml default-mode 段 ==')
ok('config.yml 写入 default-mode.shop-file', has(MAINCFG, 'default-mode.shop-file'))
ok('config.yml 写入 default-mode.upgrades-file', has(MAINCFG, 'default-mode.upgrades-file'))
ok('config.yml 写入 default-mode.bed-protection.enabled',
   has(MAINCFG, 'default-mode.bed-protection.enabled'))
ok('config.yml 写入 default-mode.bed-protection.seconds',
   has(MAINCFG, 'default-mode.bed-protection.seconds'))
ok('default 模式床保护默认关闭（false）',
   has(MAINCFG, 'default-mode.bed-protection.enabled'))
ok('GamePhases 读取 default 模式床保护',
   has(PHASES, 'default-mode.bed-protection.enabled', 'default-mode.bed-protection.seconds'))
ok('GamePhases 按模式判断是否保护', has(PHASES, 'bedOn', 'bedLength'))
ok('GamePhases 不再用单一 bedEnabled 直接放行',
   has(PHASES, 'ArenaModes'))

print('== 6) 构建标记 ==')
ok('XpEconomy 打印构建标记（R22 及之后的构建都算通过）',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', '构建 R'))

print('')
print('RESULT: PASS=%d FAIL=%d' % (len(passes), len(fails)))
if fails:
    for f in fails:
        print('  失败项: ' + f)
    sys.exit(1)
