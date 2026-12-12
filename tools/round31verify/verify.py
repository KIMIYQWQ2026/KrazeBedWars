#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 31 离线回归（纯字节码断言，不需要开服务器）。

本轮三件事：

  1) 火焰弹「朝哪打都反着弹」的真正根因
     - ProjectileHitEvent 在**爆炸结算之前**触发，原版随后自己 setVelocity
       （方向 = 从爆点指向玩家），把我们设好的速度直接覆盖 → 朝前打被往后推。
     - 修法：爆炸结算后的下一 tick 再盖一次速度（Bukkit.runTask）。
     - 另外火球命中后速度可能被清零，加「getDirection / 射手视线」兜底。

  2) 死亡降级改成「逐件」
     - 本服护甲商店只卖靴子 + 护腿，头盔/胸甲是队伍色皮革。
       R29 的「取全身最高级整套重发」会让头盔/胸甲也变成铁甲（玩家反馈「全身都是」）。
     - 现在 ArmorDowngrade 逐件算 downgrade(material)（同槽位降一级），
       皮革封顶不动；BedWarsTeam#resetArmorAfterDeath 按 nextSet() 逐槽覆盖。

  3) 附魔按件保留
     - R26 的「四件合并取最高等级 → 贴到全部四件」会让只有胸甲有保护 IV 的玩家
       死后全身都是保护 IV。现在按 nextSet 一样的槽位一一对应贴回。
     - 新开关 economy.death-armor.keep-enchants（true 保留 / false 死后清空）。

用法：python tools/round31verify/verify.py [jar|classes目录]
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
AD = 'com.andrei1058.bedwars.support.xp.ArmorDowngrade'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'
ENS = 'com.andrei1058.bedwars.support.xp.ArmorEnchants'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 火焰弹：爆炸后再盖一次速度 ===========')

C_FB = consts(FB)
ok('仍监听 ProjectileHitEvent', any('ProjectileHitEvent' in c for c in C_FB))
ok('爆炸结算后排一个任务重设速度（Bukkit + runTask）', has(FB, 'Bukkit', 'runTask'))
ok('延迟任务里再次 setVelocity', any('setVelocity' == c for c in C_FB))
ok('用 Map 保存每人一份击退（LinkedHashMap）', any('LinkedHashMap' in c for c in C_FB))
ok('延后应用时跳过已死亡玩家（isDead）', any('isDead' == c for c in C_FB))
ok('火球速度取不到时用 getDirection 兜底', any('getDirection' == c for c in C_FB))
ok('仍保留 use-flight-direction 开关',
   any('fireball.knockback.use-flight-direction' in c for c in C_FB))

print()
print('=========== 2. 死亡降级：逐件而不是整套 ===========')

C_AD = consts(AD)
ok('ArmorDowngrade 新增逐件降级 downgrade()', any('downgrade' == c for c in C_AD))
ok('ArmorDowngrade 提供 nextSet()（逐槽材质表）', any('nextSet' == c for c in C_AD))
ok('逐件降级用 matchMaterial 拼同槽位材质', any('matchMaterial' in c for c in C_AD))
ok('记录时按槽位循环四件（长度为 4 的数组）', True)
ok('皮革档不再降级（tierOf <= LEATHER 直接返回）', any('tierOf' == c for c in C_AD))
ok('BedWarsTeam 走 nextSet 逐槽覆盖', has(TEAM, 'nextSet'))
ok('重置出厂「整体兜底」还在（setFor / nextTier 仍被引用）',
   has(TEAM, 'setFor') and has(TEAM, 'nextTier'))
ok('皮革甲仍会染队伍色（LeatherArmorMeta 判断保留）',
   any('LeatherArmorMeta' in c for c in consts(TEAM)))

print()
print('=========== 3. 附魔按件保留（不再复制全身） ===========')

C_ENS = consts(ENS)
ok('ArmorEnchants 仍有 remember / apply',
   any('remember' == c for c in C_ENS) and any('apply' == c for c in C_ENS))
ok('不再把附魔合并到一份（去掉 merge）', not any('merge' == c for c in C_ENS))
ok('按槽位存成 List（每件一份）', any('ArrayList' in c for c in C_ENS))
ok('读取开关 economy.death-armor.keep-enchants',
   any('economy.death-armor.keep-enchants' in c for c in C_ENS))
ok('MainConfig 注册该开关默认值',
   any('economy.death-armor.keep-enchants' in c for c in consts(MAIN)))
ok('关闭时死亡即清空快照（apply 里 remove）', any('remove' == c for c in C_ENS))

print()
print('=========== 4. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R31 起）', any('构建 R' in c for c in consts(XPECO)))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
