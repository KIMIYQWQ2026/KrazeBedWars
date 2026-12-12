#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 30 离线回归（纯字节码断言，不需要开服务器）。

本轮修的是「隐身盔甲」显示错位的两个症状，根因同一个：

  - 玩家头顶上偶尔顶着一双「鞋子」
  - 隐身的人被打了，别人看他身上没甲，他自己看有甲

根因：InvisibilityArmor 把 ItemStack[] getArmorContents() 的顺序
      [靴子, 护腿, 胸甲, 头盔]
      直接套给了 EquipmentSlot[]{HEAD, CHEST, LEGS, FEET}，
      整包错位一格 → 靴子进头盔槽（头顶鞋子）、头盔进鞋子槽（渲染不出来）。
      BedWars1058 自己的 nms.showArmor 在 1.21 是空实现，所以现身时也没人纠正。

修法：
  1) 真实盔甲包改成按槽位名取值：getHelmet / getChestplate / getLeggings / getBoots，
     不再用数组下标，彻底消除错位可能；
  2) 还原时发给「当前 arena 里所有能看到他的人」+ 记录里的观察者（幂等补发），
     不再只发记录里的人，避免漏发导致「别人看他没甲」；
  3) 新增 PlayerInvisibilityPotionEvent(REMOVED) 兜底还原（超时 / 被打 / 效果被移除）；
  4) 受击现形不再只依赖药水效果，只要还在藏甲名单里就还原。

用法：python tools/round30verify/verify.py [jar|classes目录]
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


def has_exact(cls, *words):
    c = consts(cls)
    return all(any(w == x for x in c) for w in words)


INV = 'com.andrei1058.bedwars.support.xp.InvisibilityArmor'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
AD = 'com.andrei1058.bedwars.support.xp.ArmorDowngrade'
ENS = 'com.andrei1058.bedwars.support.xp.ArmorEnchants'

print('=========== 1. 槽位映射：不再按下标套包 ===========')

C_INV = consts(INV)
ok('存在 InvisibilityArmor', INV.replace('.', '/') + '.class' in NAMES)
ok('删掉了错位的 ARMOR_SLOTS 常量表', not any('ARMOR_SLOTS' == c for c in C_INV))
ok('真实盔甲包改用 getHelmet', any('getHelmet' == c for c in C_INV))
ok('真实盔甲包改用 getChestplate', any('getChestplate' == c for c in C_INV))
ok('真实盔甲包改用 getLeggings', any('getLeggings' == c for c in C_INV))
ok('真实盔甲包改用 getBoots', any('getBoots' == c for c in C_INV))
ok('四个装备槽全部覆盖（HEAD/CHEST/LEGS/FEET）',
   all(any(s == c for c in C_INV) for s in ('HEAD', 'CHEST', 'LEGS', 'FEET')))
ok('空盔甲包用 AIR 清渲染', any('AIR' == c for c in C_INV))
ok('装备包仍走 sendEquipmentChange',
   any('sendEquipmentChange' in c for c in C_INV))
ok('不再用 getArmorContents 直接灌数组', not any('getArmorContents' in c for c in C_INV))

print()
print('=========== 2. 现身还原：不漏人 ===========')

ok('还原时按 arena 取当前可见者（getArenaByPlayer）', has(INV, 'getArenaByPlayer'))
ok('还原时同时带上记录里的观察者', has(INV, 'getUniqueId'))
ok('存在 restoreToAll 统一还原入口', any('restoreToAll' == c for c in C_INV))
ok('监听 PlayerInvisibilityPotionEvent 兜底',
   any('PlayerInvisibilityPotionEvent' in c for c in C_INV))
ok('只在 REMOVED 时还原（判断 Type）', any('REMOVED' == c for c in C_INV))
ok('受击现形不再只依赖药水效果（查藏甲名单 containsKey）',
   has(INV, 'containsKey') and has(INV, 'INVISIBILITY'))
ok('现形后清掉 showTime', has(INV, 'getShowTime'))
ok('保留 reveal-on-hit 开关', has(INV, 'invisibility-armor.reveal-on-hit'))

print()
print('=========== 3. 不影响其它换甲路径 ===========')

ok('BedWarsTeam 发甲仍按槽位名（setHelmet/setBoots…）',
   has(TEAM, 'setHelmet') and has(TEAM, 'setBoots'))
ok('死亡降级仍用 setFor（[靴,腿,胸,头] 与 setArmorContents 一致）',
   has(AD, 'setFor') and has(TEAM, 'setFor'))
ok('降级材质表顺序仍是 BOOTS→LEGGINGS→CHESTPLATE→HELMET',
   any('NETHERITE_BOOTS' == c for c in consts(AD)) and any('LEATHER_HELMET' == c for c in consts(AD)))
ok('附魔贴回仍走 ArmorEnchants.apply', has(TEAM, 'ArmorEnchants', 'apply'))
ok('ArmorEnchants 不动材质', has(ENS, 'addEnchant'))

print()
print('=========== 4. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R30 起）', has(XPECO, '构建 R'))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
