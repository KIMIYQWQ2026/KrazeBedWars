#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 28 离线回归（纯字节码断言，不需要开服务器）。

本轮功能：快捷存入（左键末影箱）

  - 新增 support/xp/QuickEnderChest：PlayerInteractEvent#LEFT_CLICK_BLOCK + ENDER_CHEST
  - 一次性把手上一整组存进去（28 个方块 → 存 28 个），whole-stack=false 时只存 1 个
  - 剑 / 斧 / 镐 / 锹 / 锄（后缀匹配）+ 弓弩三叉戟等（材质名单）不能存，两项都可配置
  - 先并入末影箱里已有的同类堆，再占空格；满了只存能放下的并提示
  - 只在对局中生效：GameState.playing + isPlayer + 非复活等待
  - 支持副手（主手为空时用副手那组）

用法：python tools/round28verify/verify.py [jar|classes目录]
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


QEC = 'com.andrei1058.bedwars.support.xp.QuickEnderChest'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'
GUARD = 'com.andrei1058.bedwars.support.xp.InventoryGuard'

C = consts(QEC)

print('=========== 1. 快捷存入类 ===========')

ok('存在 QuickEnderChest', QEC.replace('.', '/') + '.class' in NAMES)
ok('提供 init()', any('init' == c for c in C))
ok('提供 loadSettings()', any('loadSettings' == c for c in C))
ok('提供 deposit(...) 合并逻辑', any('deposit' == c for c in C))
ok('提供 isBlocked(Material)', any('isBlocked' == c for c in C))

print()
print('=========== 2. 左键末影箱触发 ===========')

ok('监听 PlayerInteractEvent', any('PlayerInteractEvent' in c for c in C))
ok('只处理 LEFT_CLICK_BLOCK', any('LEFT_CLICK_BLOCK' in c for c in C))
ok('只处理末影箱方块', any('ENDER_CHEST' in c for c in C))
ok('取点击到的方块（getClickedBlock）', any('getClickedBlock' in c for c in C))
ok('拦掉默认的破坏方块（setCancelled）', any('setCancelled' in c for c in C))

print()
print('=========== 3. 只在对局中生效 ===========')

ok('判定 GameState.playing', any('playing' in c for c in C))
ok('判定 isPlayer（旁观者不可用）', any('isPlayer' in c for c in C))
ok('排除复活等待（getRespawnSessions）', any('getRespawnSessions' in c for c in C))

print()
print('=========== 4. 存入逻辑 ===========')

ok('用玩家末影箱（getEnderChest）', any('getEnderChest' in c for c in C))
ok('先并入同类堆（isSimilar）', any('isSimilar' in c for c in C))
ok('按最大堆叠拆分（getMaxStackSize）', any('getMaxStackSize' in c for c in C))
ok('写入末影箱格子（setItem）', any('setItem' in c for c in C))
ok('手上扣数量（setAmount）', any('setAmount' in c for c in C))
ok('存完刷新背包（updateInventory）', any('updateInventory' in c for c in C))
ok('空判定复用 InventoryGuard.isEmpty', any('InventoryGuard' in c for c in C))

print()
print('=========== 5. 主手 / 副手 ===========')

ok('读主手 getItemInMainHand', any('getItemInMainHand' in c for c in C))
# R33：改成「只存主手」——副手不再参与，避免「我手上 28 个方块，副手的也被存了」
ok('R33 起只存主手（不再读副手）', not any('getItemInOffHand' in c for c in C))
ok('R33 起不再写回副手', not any('setItemInOffHand' in c for c in C))
ok('忽略副手事件（EquipmentSlot.OFF_HAND）', any('OFF_HAND' in c for c in C))

print()
print('=========== 6. 剑/斧/镐不能存（可配置） ===========')

ok('读取 economy.quick-enderchest.enabled', any('economy.quick-enderchest.enabled' in c for c in C))
ok('读取 economy.quick-enderchest.whole-stack', any('economy.quick-enderchest.whole-stack' in c for c in C))
ok('读取 blocked-suffixes', any('economy.quick-enderchest.blocked-suffixes' in c for c in C))
ok('读取 blocked-materials', any('economy.quick-enderchest.blocked-materials' in c for c in C))
for suffix in ('_SWORD', '_AXE', '_PICKAXE', '_SHOVEL', '_HOE'):
    ok('默认后缀 ' + suffix, any(suffix == c for c in C))
for mat in ('BOW', 'CROSSBOW', 'TRIDENT', 'SHEARS'):
    ok('默认黑名单 ' + mat, any(mat == c for c in C))
ok('按后缀匹配（endsWith）', any('endsWith' in c for c in C))

print()
print('=========== 7. 注册与配置默认值 ===========')

ok('XpEconomy 初始化 QuickEnderChest', has(XPECO, 'QuickEnderChest', 'init'))
for key in ('economy.quick-enderchest.enabled', 'economy.quick-enderchest.whole-stack',
            'economy.quick-enderchest.blocked-suffixes', 'economy.quick-enderchest.blocked-materials'):
    ok('MainConfig 注册 ' + key, has(MAIN, key))

print()
print('=========== 8. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R28 及之后都算通过）', has(XPECO, '构建 R'))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
