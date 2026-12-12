# -*- coding: utf-8 -*-
"""
XpBedWars 离线回归：跨世界测距崩溃 + 大厅道具发放（不依赖 Bukkit，纯字节码断言）。

用法：
    python tools/lobbyverify/verify.py [jar 路径]

校验点：
  A. 崩溃修复
     A1  arena.Misc 里有 safeDistance(Location, Location)
     A2  DamageDeathMove / BaseListener / MenuBaseTrap / PlayerEffectAction / BedWarsTeam
         的常量池里都引用 safeDistance（不再是裸 Location.distance）
     A3  上述 5 个类里已不存在裸 Location.distance 的常量池条目
     A4  GamePlayingTask 里原「队友距离」动作栏已移除（改由 EnemyTracker 负责），生成器照常刷新
  B. 大厅道具
     B1  Arena 里有 sendLobbyCommandItems / scheduleLobbyCommandItems / giveLobbyCommandItems
     B2  Arena.class 里【没有】runTaskLaterAsynchronously（发放已回到主线程）
     B3  Arena.class 里有 runTaskLater（同步调度）与 LOBBY_ITEMS_MAX_ATTEMPTS（补发上限）
  C. 打包完整性
     C1  relocate 后的类里没有 org/bstats、org/slf4j、com/zaxxer/hikari 的裸引用
"""
import sys
import zipfile

JAR = sys.argv[1] if len(sys.argv) > 1 else r'F:\bw1058\bw1058\BedWars1058-XpBedWars-25.2-1.21.11-fixed.jar'
P = 'com/andrei1058/bedwars/'

PASS = 0
FAIL = 0


def check(name, cond, extra=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('  PASS  ' + name)
    else:
        FAIL += 1
        print('  FAIL  ' + name + ('   ' + str(extra) if extra else ''))


def utf8_entry(s):
    """常量池里精确的 UTF8 条目（tag=1, u2 length, bytes），避免 'distance' 误配 'distanceSquared'。"""
    b = s.encode('utf-8')
    return b'\x01' + len(b).to_bytes(2, 'big') + b


def load(z, cls):
    return z.read(P + cls.replace('.', '/') + '.class')


def main():
    with zipfile.ZipFile(JAR) as z:
        names = set(z.namelist())
        misc = load(z, 'arena.Misc')
        dd = load(z, 'listeners.DamageDeathMove')
        bl = load(z, 'arena.upgrades.BaseListener')
        mbt = load(z, 'upgrades.menu.MenuBaseTrap')
        pea = load(z, 'upgrades.trapaction.PlayerEffectAction')
        bwt = load(z, 'arena.team.BedWarsTeam')
        gpt = load(z, 'arena.tasks.GamePlayingTask')
        arena = load(z, 'arena.Arena')

        print('[A] 跨世界测距崩溃')
        check('A1  arena.Misc.safeDistance 存在', utf8_entry('safeDistance') in misc)
        touched = {
            'DamageDeathMove': dd,
            'BaseListener': bl,
            'MenuBaseTrap': mbt,
            'PlayerEffectAction': pea,
            'BedWarsTeam': bwt,
        }
        for n, b in touched.items():
            check('A2  %s 调用 Misc.safeDistance' % n, utf8_entry('safeDistance') in b)
            check('A3  %s 已无裸 Location.distance' % n, utf8_entry('distance') not in b)

        check('A4  GamePlayingTask 已移除队友距离动作栏', utf8_entry('FORMATTING_ACTION_BAR_TRACKING') not in gpt)
        check('A4b GamePlayingTask 仍刷新生成器', utf8_entry('getGenerators') in gpt)

        print('[B] 大厅道具发放')
        check('B1a Arena.sendLobbyCommandItems 存在', utf8_entry('sendLobbyCommandItems') in arena)
        check('B1b Arena.scheduleLobbyCommandItems 存在', utf8_entry('scheduleLobbyCommandItems') in arena)
        check('B1c Arena.giveLobbyCommandItems 存在', utf8_entry('giveLobbyCommandItems') in arena)
        check('B2  Arena 已不再异步改背包', utf8_entry('runTaskLaterAsynchronously') not in arena)
        check('B3a Arena 使用同步 runTaskLater', utf8_entry('runTaskLater') in arena)
        check('B3b Arena 有补发上限常量', utf8_entry('LOBBY_ITEMS_MAX_ATTEMPTS') in arena)

        print('[C] 打包完整性')
        leaked = []
        for n in sorted(names):
            if not n.endswith('.class'):
                continue
            data = z.read(n)
            for pkg in ('org/bstats', 'org/slf4j', 'com/zaxxer/hikari'):
                if pkg.encode() in data:
                    leaked.append((n, pkg))
        check('C1  无第三方包名泄漏', not leaked, leaked[:5])

    print()
    print('RESULT: PASS=%d FAIL=%d' % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
