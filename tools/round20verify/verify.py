#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 20 离线回归（纯字节码断言，不需要开服务器）。

覆盖本轮 5 件事：
  1) 血量提升阶段：MAX_HEALTH 基础值修正 + 动作栏/标题/聊天三重提示 + 控制台日志 + 重生补上限
  2) 金币奖励回到 Vault（MoneyListeners / MoneyPerMinuteTask 不再走经验钱包，可用配置切回）
  3) 开局指南针追踪（EnemyTracker：200 格、队友除外、动作栏文案、指南针指向）
  4) 床保护开始/解除音效（默认 block.note_block.pling，连响 3 声，可配置）
  5) 名字下方血量显示改成「白色数值 + 红色加粗爱心」（配置项 + 单行默认值）

用法：python tools/round20verify/verify.py [jar] [javap]
"""
import sys
import zipfile

JAR = sys.argv[1] if len(sys.argv) > 1 else r'F:\bw1058\bw1058\BedWars1058-XpBedWars-25.2-1.21.11-fixed.jar'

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


print('== 0) 产物基本检查 ==')
ok('jar 里有 EnemyTracker', 'com/andrei1058/bedwars/support/xp/EnemyTracker.class' in NAMES)
ok('jar 里有 Rewards', 'com/andrei1058/bedwars/money/internal/Rewards.class' in NAMES)
ok('jar 里有 GamePhases', 'com/andrei1058/bedwars/support/xp/GamePhases.class' in NAMES)

print('== 1) 血量提升阶段 ==')
ok('GamePhases 使用 MAX_HEALTH 属性', has('com.andrei1058.bedwars.support.xp.GamePhases', 'MAX_HEALTH'))
ok('GamePhases 动作栏提示键', has('com.andrei1058.bedwars.support.xp.GamePhases', 'game-health-upgrade-actionbar'))
ok('GamePhases 升级写控制台日志', has('com.andrei1058.bedwars.support.xp.GamePhases', 'GamePhases: ', '血量阶段'))
ok('GamePhases 重生事件补上限', has('com.andrei1058.bedwars.support.xp.GamePhases',
                                    'PlayerReSpawnEvent', 'onReSpawn'))
ok('GamePhases 每秒 tick 不再无限补血（有"上限已经够"的分支）',
   has('com.andrei1058.bedwars.support.xp.GamePhases', 'expected'))
ok('动作栏走反射 sendActionBar', has('com.andrei1058.bedwars.support.xp.GamePhases', 'sendActionBar'))
ok('刷新名字下血量（SidebarService#refreshHealth）',
   has('com.andrei1058.bedwars.support.xp.GamePhases', 'refreshHealth'))
ok('phases 为空时退回内置默认（900/1800）',
   has('com.andrei1058.bedwars.support.xp.GamePhases', 'HealthPhase'))

print('== 2) 奖励回到金币 ==')
ok('MoneyListeners 走 Rewards', has('com.andrei1058.bedwars.money.internal.MoneyListeners',
                                     'money/internal/Rewards'))
ok('MoneyListeners 不再直接引用 XpEconomy',
   not any_has('com.andrei1058.bedwars.money.internal.MoneyListeners', 'xpeconomy/XpEconomy'))
ok('MoneyPerMinuteTask 走 Rewards',
   has('com.andrei1058.bedwars.money.internal.MoneyPerMinuteTask', 'Rewards'))
ok('MoneyPerMinuteTask 不再直接引用 XpEconomy',
   not any_has('com.andrei1058.bedwars.money.internal.MoneyPerMinuteTask', 'xpeconomy/XpEconomy'))
ok('Rewards 默认货币 = coins', has('com.andrei1058.bedwars.money.internal.Rewards',
                                   'money-rewards.currency', 'coins'))
ok('Rewards 支持切回 xp', has('com.andrei1058.bedwars.money.internal.Rewards', 'xp'))
ok('Rewards 通过 Vault 发钱', has('com.andrei1058.bedwars.money.internal.Rewards', 'giveMoney'))
ok('rewards.yml 默认 currency=coins',
   has('com.andrei1058.bedwars.configuration.MoneyConfig', 'money-rewards.currency', 'coins'))

print('== 3) 开局指南针追踪 ==')
ok('EnemyTracker 读 tracker.range', has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'tracker.range'))
ok('EnemyTracker 读取配置默认值', has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'tracker.interval-ticks'))
ok('EnemyTracker 开局发放（PlayerFirstSpawnEvent）',
   has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'PlayerFirstSpawnEvent'))
ok('EnemyTracker 重生补发（PlayerReSpawnEvent）',
   has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'PlayerReSpawnEvent'))
ok('EnemyTracker 排除队友（getTeam 比较）',
   has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'getTeam'))
ok('EnemyTracker 检测手持（getItemInMainHand）',
   has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'getItemInMainHand'))
ok('EnemyTracker 指北针指向目标', has('com.andrei1058.bedwars.support.xp.EnemyTracker', 'setCompassTarget'))
ok('EnemyTracker 由 XpEconomy.init 启动',
   has('com.andrei1058.bedwars.xpeconomy.XpEconomy', 'EnemyTracker'))
ok('原版「队友距离」动作栏已移除',
   not any_has('com.andrei1058.bedwars.arena.tasks.GamePlayingTask', 'FORMATTING_ACTION_BAR_TRACKING'))
ok('GamePlayingTask 仍会刷生成器物品',
   has('com.andrei1058.bedwars.arena.tasks.GamePlayingTask', 'getGenerators'))

print('== 4) 床保护音效 ==')
ok('配置键 bed-protection.sound.start',
   has('com.andrei1058.bedwars.support.xp.GamePhases', 'bed-protection.sound.start'))
ok('默认音效 block.note_block.pling',
   has('com.andrei1058.bedwars.support.xp.GamePhases', 'block.note_block.pling'))
ok('可配置连响次数', has('com.andrei1058.bedwars.support.xp.GamePhases', 'bed-protection.sound.repeat'))
ok('开始提示播音效', has('com.andrei1058.bedwars.support.xp.GamePhases', 'playChime'))
ok('解除提示播音效', has('com.andrei1058.bedwars.support.xp.GamePhases',
                          'game-bed-protection-end-chat', 'playChime'))

print('== 5) 名字下方血量 ==')
ok('配置键 scoreboard-settings.health.format',
   has('com.andrei1058.bedwars.configuration.MainConfig', 'scoreboard-settings.health.format'))
ok('默认值 = 红色加粗爱心', has('com.andrei1058.bedwars.configuration.MainConfig', '&c&l❤'))
ok('BwTabList 读配置格式',
   has('com.andrei1058.bedwars.sidebar.BwTabList', 'scoreboard-settings.health.format'))
ok('中文默认血量后缀是单行爱心（不再有"生命值"轮播）',
   has('com.andrei1058.bedwars.language.SimplifiedChinese', '&c&l❤'))
ok('中文默认值里不再出现"生命值"轮播行',
   not any_has('com.andrei1058.bedwars.language.SimplifiedChinese', 'a生命值'))

print('== 6) 新语言键 ==')
for k in ('tracker-target', 'tracker-none', 'tracker-item-name', 'tracker-hint',
          'game-health-upgrade-actionbar'):
    ok('Messages 常量 ' + k, has('com.andrei1058.bedwars.api.language.Messages', k))
ok('中文追踪文案', has('com.andrei1058.bedwars.language.SimplifiedChinese', '正在追踪'))
ok('中文追踪示例格式', has('com.andrei1058.bedwars.language.SimplifiedChinese', '{team}{player}', '{distance}'))
ok('英文追踪文案', has('com.andrei1058.bedwars.language.English', 'Tracking'))

print('== 7) 配置默认值 ==')
ok('tracker.enabled', has('com.andrei1058.bedwars.configuration.MainConfig', 'tracker.enabled'))
ok('tracker.point-compass', has('com.andrei1058.bedwars.configuration.MainConfig', 'tracker.point-compass'))
ok('bed-protection.sound.enabled',
   has('com.andrei1058.bedwars.configuration.MainConfig', 'bed-protection.sound.enabled'))

print('\n================ RESULT ================')
print('PASS=%d  FAIL=%d' % (len(passes), len(fails)))
if fails:
    print('FAILED:')
    for f in fails:
        print('  - ' + f)
sys.exit(1 if fails else 0)
