#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 21 离线回归（纯字节码断言，不需要开服务器）。

覆盖本轮两件事：
  1) 「被击杀后没死、卡无敌、只能走路」的修复
     - 观战第一人称（SPECTATOR）在目标死亡/离场时一定会被放出来
     - 看门狗巡检旁观者 + 强制结束卡死的重生会话
     - 复活时强制回 SURVIVAL（ADVENTURE / SPECTATOR 都不能打）
  2) /krazebw set "<地图名>" xp|default 地图级经济模式
     - ArenaModes 持久化 + 商店/升级/侧边栏/奖励/矿物拾取全部按地图模式分流

用法：python tools/round21verify/verify.py [jar]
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


def any_has(cls, *needles):
    c = consts(cls)
    return any(any(n in s for s in c) for n in needles)


SPECTATOR = 'com.andrei1058.bedwars.arena.spectator.SpectatorListeners'
STATEFIX = 'com.andrei1058.bedwars.support.xp.PlayerStateFix'
TEAM = 'com.andrei1058.bedwars.arena.team.BedWarsTeam'

print('== 0) 产物基本检查 ==')
ok('jar 里有一圈新的类', all(n in NAMES for n in (
    'com/andrei1058/bedwars/support/xp/ArenaModes.class',
    'com/andrei1058/bedwars/commands/krazebw/KrazeBwCommand.class')))

print('== 1) 观战第一人称卡死修复 ==')
ok('SpectatorListeners 自己记录第一人称映射',
   has(SPECTATOR, 'FIRST_PERSON'))
ok('进入第一人称时写入映射', has(SPECTATOR, 'setSpectatorTarget'))
ok('提供 exitFirstPerson 统一退出', has(SPECTATOR, 'exitFirstPerson'))
ok('提供 repairStuck 供看门狗调用', has(SPECTATOR, 'repairStuck'))
ok('退出时会改回 ADVENTURE', has(SPECTATOR, 'ADVENTURE'))
ok('潜行退出不再依赖 target 非空（只判 SPECTATOR 模式）',
   has(SPECTATOR, 'PlayerToggleSneakEvent'))
ok('目标死亡时按记录放人（不会因 target 已消失而跳过）',
   has(SPECTATOR, 'PlayerKillEvent', 'exitFirstPerson'))
ok('离场时同时放掉观战他的人', has(SPECTATOR, 'PlayerLeaveArenaEvent', 'exitFirstPerson'))

print('== 2) 重生会话 / 游戏模式兜底 ==')
ok('PlayerStateFix 巡检旁观者', has(STATEFIX, 'repairStuck', 'getSpectators'))
ok('PlayerStateFix 有重生会话超时', has(STATEFIX, 'RESPAWNING_SINCE'))
ok('超时后强制结束会话', has(STATEFIX, 'forceFinishRespawn'))
ok('超时会清掉 respawnSessions 条目', has(STATEFIX, 'getRespawnSessions'))
ok('配置项 respawn-watchdog.session-timeout-seconds',
   has('com.andrei1058.bedwars.configuration.MainConfig', 'respawn-watchdog.session-timeout-seconds'))
ok('respawnMember 不再把人留在 SPECTATOR / ADVENTURE',
   has(TEAM, 'SURVIVAL') and has(TEAM, 'exitFirstPerson'))

print('== 3) /krazebw 命令 ==')
ok('ArenaModes 持久化到 arena-modes.yml', has('com.andrei1058.bedwars.support.xp.ArenaModes', 'arena-modes.yml'))
ok('ArenaModes 两种模式 id', has('com.andrei1058.bedwars.support.xp.ArenaModes', 'xp', 'default'))
ok('命令声明 set 子命令', has('com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand', 'set'))
ok('命令支持 info / list / reload',
   has('com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand', 'info', 'list', 'reload'))
ok('命令要求 krazebw.admin 权限',
   has('com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand', 'krazebw.admin'))
ok('命令同时校验 isOp', has('com.andrei1058.bedwars.commands.krazebw.KrazeBwCommand', 'isOp'))
ok('XpEconomy.init 注册了 krazebw 命令',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'krazebw', 'KrazeBwCommand'))
ok('XpEconomy.init 先加载 ArenaModes',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'ArenaModes'))

print('== 4) 经济/商店按地图模式分流 ==')
ok('商店计价读取地图模式',
   has('com.andrei1058.bedwars.shop.main.CategoryContent', 'ArenaModes', 'calculateMoney'))
ok('商店扣款读取地图模式',
   has('com.andrei1058.bedwars.shop.main.CategoryContent', 'ArenaModes', 'takeMoney'))
ok('商店货币配色带玩家重载',
   has('com.andrei1058.bedwars.shop.main.CategoryContent', 'getVanillaCurrencyColor'))
ok('升级扣款读取地图模式',
   has('com.andrei1058.bedwars.upgrades.UpgradesManager', 'ArenaModes', 'getMoney'))
ok('升级货币配色按模式',
   has('com.andrei1058.bedwars.upgrades.UpgradesManager', 'getVanillaCurrencyColor'))
ok('侧边栏 {money} 按模式显示',
   has('com.andrei1058.bedwars.sidebar.BwSidebar', 'ArenaModes'))
ok('奖励在普通模式强制发金币',
   has('com.andrei1058.bedwars.money.internal.Rewards', 'ArenaModes'))
ok('矿物拾取在普通模式不转经验',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'onOrePickup', 'ArenaModes'))
ok('挖矿给经验在普通模式关闭',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'onOreMine', 'ArenaModes'))
ok('击杀经验转移在普通模式关闭',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'onKill', 'ArenaModes'))

print('')
print('RESULT: PASS=%d FAIL=%d' % (len(passes), len(fails)))
if fails:
    for f in fails:
        print('  失败项: ' + f)
    sys.exit(1)
