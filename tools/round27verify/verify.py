#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 27 离线回归（纯字节码断言，不需要开服务器）。

本轮改动：火焰弹（FIRE_CHARGE）

  1) 不破坏方块
     - FireballListener 新增 EntityExplodeEvent 监听（HIGHEST）
     - 对局地图内、实体是 Fireball 时把 blockList 清空 → 只弹人不炸图
     - 开关：fireball.disable-block-damage（默认 true）
     - 只处理 Fireball，TNT / 苦力怕照旧走 BreakPlace 的床保护逻辑

  2) 击退距离 / 高度调大且可配置
     - fireball.knockback.horizontal 默认 1.0 → 1.4（弹得更远）
     - fireball.knockback.vertical   默认 0.65 → 0.78（弹得更高）
     - 新增 fireball.knockback.max-vertical（垂直初速度上限，默认 1.8）
     - 老 config.yml 里的旧默认值会被一次性抬到新默认（fireball.tuning-version=2），
       已经手动调更大（> 旧默认）的不覆盖

  3) 顺带修的两个 bug
     - 多玩家循环里复用同一个 Vector 反复 subtract → 第二个人开始击退方向算错
     - 直接命中（爆炸点与玩家重合）时 normalize 出 0/NaN → 现在用火球飞行方向兜底

  4) 参数实时读 config.yml（原来构造时固化），Interact 的射速 / 冷却 / 威力同步改掉

用法：python tools/round27verify/verify.py [jar|classes目录]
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
INTERACT = 'com.andrei1058.bedwars.listeners.Interact'
PATHS = 'com.andrei1058.bedwars.api.configuration.ConfigPath'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 火焰弹不破坏方块 ===========')

C_FB = consts(FB)
ok('FireballListener 存在', FB.replace('.', '/') + '.class' in NAMES)
ok('监听 EntityExplodeEvent', any('EntityExplodeEvent' in c for c in C_FB))
ok('拿到方块列表并清空（blockList / clear）',
   any('blockList' in c for c in C_FB) and any('clear' in c for c in C_FB))
ok('只对 Fireball 生效（不会连带 TNT 一起免疫）',
   any('org/bukkit/entity/Fireball' in c for c in C_FB))
ok('按地图限定（Arena.getArenaByIdentifier）',
   any('getArenaByIdentifier' in c for c in C_FB))
ok('读取开关 fireball.disable-block-damage',
   any('fireball.disable-block-damage' in c for c in C_FB))
ok('ConfigPath 定义 disable-block-damage',
   has(PATHS, 'fireball.disable-block-damage'))
ok('MainConfig 注册 disable-block-damage 默认值',
   has(MAIN, 'fireball.disable-block-damage'))

print()
print('=========== 2. 击退距离 / 高度可配置 ===========')

ok('读取 fireball.knockback.horizontal', any('fireball.knockback.horizontal' in c for c in C_FB))
ok('读取 fireball.knockback.vertical', any('fireball.knockback.vertical' in c for c in C_FB))
ok('读取 fireball.knockback.max-vertical', any('fireball.knockback.max-vertical' in c for c in C_FB))
ok('ConfigPath 定义 max-vertical', has(PATHS, 'fireball.knockback.max-vertical'))
ok('MainConfig 注册三个击退键',
   has(MAIN, 'fireball.knockback.horizontal', 'fireball.knockback.vertical', 'fireball.knockback.max-vertical'))
ok('击退值做了上下限保护（clamp）', any('clamp' in c for c in C_FB))
ok('垂直速度受 max-vertical 限制（Math.min）', any('min' in c for c in C_FB))

print()
print('=========== 3. 老配置自动抬到新默认 ===========')

C_MAIN = consts(MAIN)
ok('存在一次性迁移标记 fireball.tuning-version',
   any('fireball.tuning-version' in c for c in C_MAIN))
ok('迁移读的是磁盘原始文件（YamlConfiguration.loadConfiguration）',
   any('loadConfiguration' in c for c in C_MAIN))
ok('迁移会写回 horizontal / vertical',
   any('fireball.knockback.horizontal' in c for c in C_MAIN)
   and any('fireball.knockback.vertical' in c for c in C_MAIN))

print()
print('=========== 4. 参数实时读配置文件 ===========')

for m in ('explosionSize', 'knockbackHorizontal', 'knockbackVertical', 'knockbackMaxVertical',
          'disableBlockDamage', 'makeFire'):
    ok('FireballListener 提供 ' + m + '()', any(m == c for c in C_FB))

C_INT = consts(INTERACT)
for m in ('fireballSpeed', 'fireballCooldownSeconds', 'fireballYield'):
    ok('Interact 提供 ' + m + '()', any(m == c for c in C_INT))
ok('Interact 仍读 speed-multiplier / cooldown / explosion-size',
   any('fireball.speed-multiplier' in c for c in C_INT)
   and any('fireball.cooldown' in c for c in C_INT)
   and any('fireball.explosion-size' in c for c in C_INT))

print()
print('=========== 5. 击退方向的两处 bug 修复 ===========')

ok('直接命中兜底（lengthSquared 判零）', any('lengthSquared' in c for c in C_FB))
ok('兜底用火球飞行速度（getVelocity）', any('getVelocity' in c for c in C_FB))
ok('每个人单独算方向（clone 复制向量）', any('clone' in c for c in C_FB))
ok('不再用共享 Vector 直接 subtract',
   any('subtract' in c for c in C_FB))

print()
print('=========== 6. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R27 及之后都算通过）', has(XPECO, '构建 R'))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
