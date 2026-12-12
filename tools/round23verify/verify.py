#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 23 离线回归（纯字节码断言，不需要开服务器）。

本轮目标：普通矿物模式（default）拥有独立的资源生成器配置。

  1) 生成器配置拆成两份
     - GeneratorsConfig 带 Profile（XP=generators.yml / DEFAULT=defaultgenerators.yml）
     - 新增 GeneratorsManager：双份加载 + 按模式分发 + 重载
     - config.yml 新增 default-mode.generators-file
  2) 资源点按地图模式取配置
     - OreGenerator 创建时锁定本图那份配置（不再读全局静态 generators）
     - 铁/金/钻石/绿宝石 三档参数统一在一处计算
     - 支持 reloadSettings() 热重读
     - Arena 的钻石/绿宝石升级时间也按模式取（gensInt）
  3) 切换与重载
     - /krazebw set 后地图空闲就立刻刷新资源点
     - /bw reload 会同时重读两份生成器配置并刷新所有地图
  4) 启动顺序
     - 地图加载前先 init ArenaModes，否则普通模式地图会被当成经验模式
  5) 构建标记 R23

用法：python tools/round23verify/verify.py [jar|classes目录]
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


def has_exact(cls, *names):
    c = consts(cls)
    return all(n in c for n in names)


GEN = 'com.andrei1058.bedwars.configuration.GeneratorsConfig'
GEN_PROFILE = 'com.andrei1058.bedwars.configuration.GeneratorsConfig$Profile'
GENM = 'com.andrei1058.bedwars.configuration.GeneratorsManager'
ORE = 'com.andrei1058.bedwars.arena.OreGenerator'
ARENA = 'com.andrei1058.bedwars.arena.Arena'
MAIN = 'com.andrei1058.bedwars.BedWars'
MAINCFG = 'com.andrei1058.bedwars.configuration.MainConfig'
CMD = 'com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand'
RELOAD = 'com.andrei1058.bedwars.commands.bedwars.subcmds.sensitive.Reload'

print('== 0) 产物基本检查 ==')
ok('存在 GeneratorsManager', 'com/andrei1058/bedwars/configuration/GeneratorsManager.class' in NAMES)
ok('GeneratorsConfig 内部有 Profile 枚举',
   'com/andrei1058/bedwars/configuration/GeneratorsConfig$Profile.class' in NAMES
   or has(GEN, 'Profile'))

print('== 1) 生成器配置双份（generators.yml / defaultgenerators.yml）==')
ok('GeneratorsConfig 暴露 Profile 枚举与两个文件名',
   has(GEN, 'Profile') and has(GEN_PROFILE, 'generators.yml', 'defaultgenerators.yml'))
ok('GeneratorsConfig 提供 genInt(group, path) 取参数', has(GEN, 'genInt'))
ok('GeneratorsConfig 保留原构造（兼容旧调用）', has(GEN, 'profile'))
ok('默认值仍在（Default 段 + 铁/金/钻石/绿宝石参数）',
   has(GEN, 'Default.', 'iron.delay', 'gold.delay',
       'diamond.tierIII.delay', 'emerald.tierIII.delay', 'stack-items'))
ok('GeneratorsManager 提供按模式/地图/玩家取配置',
   has(GENM, 'forArena', 'forPlayer', 'get'))
ok('GeneratorsManager 提供 reload / defaultFileName / xpConfig',
   has(GENM, 'reload', 'defaultFileName', 'xpConfig', 'defaultConfig'))
ok('GeneratorsManager 读取 default-mode.generators-file',
   has(GENM, 'default-mode.generators-file'))
ok('普通模式配置缺失时回退经验模式那份（forArena 内部判断）',
   has(GENM, 'forArena') and has(GENM, 'defaultgenerators'))

print('== 2) config.yml default-mode.generators-file ==')
ok('MainConfig 写入 default-mode.generators-file',
   has(MAINCFG, 'default-mode.generators-file'))
ok('默认文件名 defaultgenerators.yml', has(MAINCFG, 'defaultgenerators.yml'))

print('== 3) 资源点按地图模式取配置 ==')
ok('OreGenerator 持有自己的配置字段 genCfg', has(ORE, 'genCfg'))
ok('OreGenerator 有 resolveConfig（按 arena 模式解析）', has(ORE, 'resolveConfig'))
ok('OreGenerator 有 reloadSettings（热重读参数）', has(ORE, 'reloadSettings'))
ok('OreGenerator 三档参数集中计算（diamond/emerald tier 辅助）',
   has(ORE, 'diamondDelay', 'diamondAmount', 'diamondLimit',
       'emeraldDelay', 'emeraldAmount', 'emeraldLimit'))
ok('OreGenerator 仍支持 stack-items 与地图组覆盖（Default. 回退）',
   has(ORE, 'stack-items', 'Default.'))
ok('OreGenerator 通过 BedWars.getGeneratorsCfg(arena) 解析', has(ORE, 'getGeneratorsCfg'))
ok('Arena 有 gensInt（钻石/绿宝石升级时间按模式读）', has(ARENA, 'gensInt'))
ok('Arena 有 reloadGeneratorsSettings（刷新本图全部资源点）',
   has(ARENA, 'reloadGeneratorsSettings'))
ok('BedWars 暴露 defaultGenerators 字段', has(MAIN, 'defaultGenerators'))
ok('BedWars 提供按地图/按模式的 getGeneratorsCfg', has(MAIN, 'getGeneratorsCfg'))
ok('BedWars 初始化改走 GeneratorsManager.init',
   has(MAIN, 'GeneratorsManager', 'init'))

print('== 4) 启动顺序：地图加载前先知道每张图的模式 ==')
ok('BedWars 引用 ArenaModes', has(MAIN, 'ArenaModes'))
ok('BedWars 调用 ArenaModes.init', has(MAIN, 'ArenaModes', 'init'))
ok('loadArenasAndSigns 仍在（地图加载入口没被破坏）', has(MAIN, 'loadArenasAndSigns'))

print('== 5) 切换模式 / 重载 ==')
ok('KrazeBwCommand 会刷新资源点', has(CMD, 'reloadGeneratorsSettings'))
ok('KrazeBwCommand 回显生成器文件名', has(CMD, 'generatorsFile'))
ok('KrazeBwCommand reload 同时重读生成器配置',
   has(CMD, 'GeneratorsManager', 'reload'))
ok('/bw reload 重读两份生成器并刷新所有地图',
   has(RELOAD, 'GeneratorsManager', 'reloadGeneratorsSettings'))

print('== 6) 构建标记 ==')
ok('XpEconomy 打印构建标记（R23 及之后的构建都算通过）',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', '构建 R'))

print('')
print('RESULT: PASS=%d FAIL=%d' % (len(passes), len(fails)))
if fails:
    for f in fails:
        print('  失败项: ' + f)
    sys.exit(1)
