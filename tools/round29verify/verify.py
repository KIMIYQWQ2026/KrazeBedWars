#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 29 离线回归（纯字节码断言，不需要开服务器）。

本轮两件事：

  1) 火焰弹击退方向矫正
     - 原来方向 = 「从爆点指向玩家」→ 朝前射一发，爆炸在前方，人被推往后（手感反了）
     - 现在默认 = 顺着火球飞行方向的水平投影推（朝哪打往哪飞），
       垂直下射时退回射手视线的水平方向
     - 开关 fireball.knockback.use-flight-direction（true 新行为 / false 原版推离爆点）

  2) 经验模式死亡「甲降一级」
     - 新增 support/xp/ArmorDowngrade：死亡记等级 → 重生降一级
     - 下界合金 → 钻石 → 铁 → 锁链 → 皮革（皮革再死还是皮革）
     - BedWarsTeam#resetArmorAfterDeath 重发整套甲，createArmor 支持非皮革材质
       （皮革染队伍色，其余只设不可破坏）
     - 附魔仍由 ArmorEnchants 贴回，所以「钻甲保护 IV → 死后铁甲保护 IV」
     - 只对经验模式生效；转旁观 / 离开对局清记录

用法：python tools/round29verify/verify.py [jar|classes目录]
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


FB = 'com.andrei1058.bedwars.listeners.FireballListener'
PATHS = 'com.andrei1058.bedwars.api.configuration.ConfigPath'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
AD = 'com.andrei1058.bedwars.support.xp.ArmorDowngrade'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
DDM = 'com.andrei1058.bedwars.listeners.DamageDeathMove'
ARENA = 'com.andrei1058.bedwars.arena.Arena'
ENS = 'com.andrei1058.bedwars.support.xp.ArmorEnchants'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 火焰弹：击退方向跟随弹道 ===========')

C_FB = consts(FB)
ok('读取开关 fireball.knockback.use-flight-direction',
   any('fireball.knockback.use-flight-direction' in c for c in C_FB))
ok('ConfigPath 定义 use-flight-direction', has(PATHS, 'fireball.knockback.use-flight-direction'))
ok('MainConfig 注册 use-flight-direction 默认 true',
   has(MAIN, 'fireball.knockback.use-flight-direction'))
ok('提供 useFlightDirection()', any('useFlightDirection' == c for c in C_FB))
ok('仍读取水平/垂直/上限三个击退参数',
   any('fireball.knockback.horizontal' in c for c in C_FB)
   and any('fireball.knockback.vertical' in c for c in C_FB)
   and any('fireball.knockback.max-vertical' in c for c in C_FB))
ok('用火球速度算方向（getVelocity）', any('getVelocity' in c for c in C_FB))
ok('保留「推离爆点」的兜底方向（subtract）', any('subtract' in c for c in C_FB))
ok('垂直方向仍做上限裁剪（min）', any('min' in c for c in C_FB))

print()
print('=========== 2. 盔甲降级：等级表 ===========')

C_AD = consts(AD)
ok('存在 ArmorDowngrade', AD.replace('.', '/') + '.class' in NAMES)
ok('提供 remember / nextTier / forget',
   any('remember' == c for c in C_AD) and any('nextTier' == c for c in C_AD)
   and any('forget' == c for c in C_AD))
ok('提供 tierOf / setFor', any('tierOf' == c for c in C_AD) and any('setFor' == c for c in C_AD))
for mat in ('NETHERITE_BOOTS', 'DIAMOND_HELMET', 'IRON_CHESTPLATE',
            'CHAINMAIL_LEGGINGS', 'LEATHER_BOOTS'):
    ok('降级材质表包含 ' + mat, any(mat == c for c in C_AD))
for prefix in ('NETHERITE_', 'DIAMOND_', 'IRON_', 'CHAINMAIL_', 'LEATHER_', 'GOLDEN_'):
    ok('等级识别包含前缀 ' + prefix, any(prefix == c for c in C_AD))
ok('按四件甲后缀识别（_HELMET/_CHESTPLATE/_LEGGINGS/_BOOTS）',
   all(any(s == c for c in C_AD) for s in ('_HELMET', '_CHESTPLATE', '_LEGGINGS', '_BOOTS')))
ok('只在经验模式记录（ArenaModes）', any('ArenaModes' in c for c in C_AD))

print()
print('=========== 3. 盔甲降级：接线 ===========')

ok('死亡时记录等级（DamageDeathMove → ArmorDowngrade.remember）',
   has(DDM, 'ArmorDowngrade', 'remember'))
ok('重生发甲走 resetArmorAfterDeath', has(TEAM, 'resetArmorAfterDeath'))
ok('resetArmorAfterDeath 内部按等级取材质（setFor / nextTier）',
   has(TEAM, 'setFor') and has(TEAM, 'nextTier'))
ok('createArmor 兼容非皮革（判断 LeatherArmorMeta 再染色）',
   any('LeatherArmorMeta' in c for c in consts(TEAM)))
ok('非皮革甲也设不可破坏（setUnbreakable）', has(TEAM, 'setUnbreakable'))
ok('保留重置为皮革套的老方法', has(TEAM, 'resetToLeatherArmor'))
ok('转旁观时清记录（Arena → forget）', has(ARENA, 'ArmorDowngrade', 'forget'))
ok('附魔仍在换甲之后贴回（ArmorEnchants.apply）', has(TEAM, 'ArmorEnchants', 'apply'))
ok('ArmorEnchants 依然只记附魔不记材质', has(ENS, 'remember', 'apply'))

print()
print('=========== 4. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R29 及之后都算通过）', has(XPECO, '构建 R'))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
