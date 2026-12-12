#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 32 离线回归（纯字节码断言，不需要开服务器）。

本轮：所有对局世界「永远白天 + 永远不下雨/不打雷」。

三层保证（断言逐条覆盖）：
  1) 游戏规则：doDaylightCycle=false / doWeatherCycle=false
  2) 事件拦截：WeatherChangeEvent 取消（/weather、其它插件改天气都挡住）
  3) 定时校准：world-environment.refresh-ticks（默认 100 = 5 秒）把时间拨回 day-time
     并清 storm / thundering —— 挡住绕过事件直接改世界状态的情况

配置（config.yml）：
  world-environment.always-day / no-weather / day-time / refresh-ticks / extra-worlds

用法：python tools/round32verify/verify.py [jar|classes目录]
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


ENV = 'com.andrei1058.bedwars.support.xp.ArenaEnvironment'
MAIN = 'com.andrei1058.bedwars.configuration.MainConfig'
XPECO = 'com.andrei1058.bedwars.xpeconomy.XpEconomy'

print('=========== 1. 模块与注册 ===========')

C_ENV = consts(ENV)
ok('存在 ArenaEnvironment', ENV.replace('.', '/') + '.class' in NAMES)
ok('提供 init / apply / loadSettings',
   all(any(c == x for c in C_ENV) for x in ('init', 'apply', 'loadSettings')))
ok('XpEconomy 里注册（单模块 try/catch）', has(XPECO, 'ArenaEnvironment'))

print()
print('=========== 2. 游戏规则锁死 ===========')

ok('设置 doDaylightCycle=false', any('doDaylightCycle' == c for c in C_ENV))
ok('设置 doWeatherCycle=false', any('doWeatherCycle' == c for c in C_ENV))
ok('把世界时间设为白天（setTime）', any('setTime' == c for c in C_ENV))
ok('清掉下雨（setStorm）', any('setStorm' == c for c in C_ENV))
ok('清掉打雷（setThundering）', any('setThundering' == c for c in C_ENV))
ok('清掉天气持续时间（setWeatherDuration）', any('setWeatherDuration' == c for c in C_ENV))

print()
print('=========== 3. 事件拦截 ===========')

ok('拦截 WeatherChangeEvent', any('WeatherChangeEvent' in c for c in C_ENV))
ok('天气变化事件 setCancelled', any('setCancelled' == c for c in C_ENV))
ok('只处理「变成坏天气」的方向（toWeatherState）', any('toWeatherState' == c for c in C_ENV))
ok('不依赖 1.13+ 的 TimeSkipEvent（老版本也能跑）',
   not any('TimeSkipEvent' in c for c in C_ENV))
ok('不依赖 ThunderChangeEvent（打雷由 gamerule + 定时校准清掉）',
   not any('ThunderChangeEvent' in c for c in C_ENV))

print()
print('=========== 4. 定时校准 + 作用范围 ===========')

ok('有定时任务（runTaskTimer）', any('runTaskTimer' == c for c in C_ENV))
ok('按竞技场取世界（Arena.getArenas → IArena.getWorld）',
   any('getArenas' in c for c in C_ENV) and any('getWorld' == c for c in C_ENV))
ok('支持额外世界（extra-worlds）', any('extra-worlds' in c for c in C_ENV))
ok('只认竞技场地图（getArenaByIdentifier）', any('getArenaByIdentifier' in c for c in C_ENV))

print()
print('=========== 5. 配置默认值 ===========')

C_MAIN = consts(MAIN)
for key in ('world-environment.always-day', 'world-environment.no-weather',
            'world-environment.day-time', 'world-environment.refresh-ticks',
            'world-environment.extra-worlds'):
    ok('MainConfig 注册 ' + key, any(key == c for c in C_MAIN))

print()
print('=========== 6. 构建标记 ===========')

ok('XpEconomy 打印构建标记（R32 起）', any('构建 R' in c for c in consts(XPECO)))

print()
print('--------------------------------------------------')
print('PASS=%d  FAIL=%d  TOTAL=%d' % (len(passes), len(fails), len(passes) + len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
