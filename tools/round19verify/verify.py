#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 19 离线回归（纯字节码断言，不需要开服务器）。

覆盖：
  1) 死亡后卡无敌 / 斜躺红皮 / 不能操作：PlayerStateFix + respawnMember 守卫
  2) 床保护阶段（默认 120 秒，开局 5 秒提示，结束时全员 title）
  3) 血量提升阶段（15 分钟 +8，30 分钟再 +12）
  4) 淘汰转旁观的「再来一局」纸张道具（第五格）
  5) 回归：config.yml / 语言文件新键都在，旧逻辑没被破坏
"""
import re
import subprocess
import sys
import zipfile

JAR = sys.argv[1] if len(sys.argv) > 1 else r'F:\bw1058\bw1058\BedWars1058-XpBedWars-25.2-1.21.11-fixed.jar'
JAVAP = sys.argv[2] if len(sys.argv) > 2 else r'D:\KrazeXP\.tools\jdk-21.0.12.1+1\bin\javap.exe'

passes = []
fails = []


def ok(name, cond, detail=''):
    (passes if cond else fails).append(name)
    print(('  PASS  ' if cond else '  FAIL  ') + name + (('   ' + detail) if detail else ''))


def utf8_constants(data):
    """从 class 文件常量池里提取全部 UTF8 字面量（不依赖任何库）。"""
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


def consts(jar, cls):
    with zipfile.ZipFile(jar) as z:
        return utf8_constants(z.read(cls.replace('.', '/') + '.class'))


def anyc(lst, needle):
    """常量池里是否存在「包含」needle 的字面量（拼接 recipe 用子串包含判定）。"""
    return any(needle in c for c in lst)


def javap(jar, cls):
    p = subprocess.run([JAVAP, '-c', '-p', '-cp', jar, cls],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.stdout.decode('utf-8', 'replace')


def clean(bc):
    return re.sub(r'^\s*\d+:\s*', '', bc, flags=re.M)


PKG = 'com.andrei1058.bedwars.'


def C(name):
    return PKG + name


print('JAR = ' + JAR)
print()

# =====================================================================
print('[1] 死亡卡死修复：不再「setHealth 造幽灵」')
# =====================================================================
team = javap(JAR, C('arena.team.BedWarsTeam'))
btc = clean(team)
ok('respawnMember 先判「服务端是否还死着」', 'PlayerStateFix.isDead' in btc)
ok('respawnMember 死着时走 respawnBeforeMember（先发重生包）',
   'PlayerStateFix.respawnBeforeMember' in btc)
ok('respawnMember 里有 healToFull 调用', 'healToFull' in btc)
ok('respawnMember 两处回血都改成 healToFull（不再写死 20）',
   btc.count('Method healToFull') + btc.count('healToFull:') >= 2)
ok('healToFull 用 getMaxHealth（血量阶段后上限 28/40 也能回满）', 'getMaxHealth' in btc)

ddm = clean(javap(JAR, C('listeners.DamageDeathMove')))
ok('onDeath 交给 PlayerStateFix.onDeath（去重 + 兜底补发）', 'PlayerStateFix.onDeath' in ddm)
ok('onRespawn 清「等待重生」状态', 'PlayerStateFix.onRespawn' in ddm)
ok('onRespawn 识别 respawnBeforeMember 的续单', 'consumeMemberRespawn' in ddm)

psf = consts(JAR, C('support.xp.PlayerStateFix'))
psfj = clean(javap(JAR, C('support.xp.PlayerStateFix')))
ok('PlayerStateFix: 读 force-respawn-after-seconds', anyc(psf, 'respawn-watchdog.force-respawn-after-seconds'))
ok('PlayerStateFix: 真的会发重生包（Player.spigot + respawn）',
   'spigot' in psfj and 'respawn' in psfj)
ok('PlayerStateFix: 修 SPECTATOR 卡模式', 'GameMode.SPECTATOR' in psfj and 'GameMode.SURVIVAL' in psfj)
ok('PlayerStateFix: 清 invulnerable / noDamageTicks / fireTicks',
   'setInvulnerable' in psfj and 'setNoDamageTicks' in psfj and 'setFireTicks' in psfj)
ok('PlayerStateFix: 有 dedupe 时间窗口（PENDING）', 'PENDING' in psfj)

arena = clean(javap(JAR, C('arena.Arena')))
ok('Arena#addPlayer 复活前先判 isDead', 'PlayerStateFix.isDead' in arena)
pg = clean(javap(JAR, C('arena.PlayerGoods')))
ok('PlayerGoods 进局/恢复都防「死着 setHealth」', 'PlayerStateFix.isDead' in pg)
ok('PlayerGoods#restore 还原血量上限（不带加成出局）', 'GamePhases.resetPlayer' in pg)

# =====================================================================
print()
print('[2] 床保护阶段')
# =====================================================================
gp = consts(JAR, C('support.xp.GamePhases'))
gpj = clean(javap(JAR, C('support.xp.GamePhases')))
ok('GamePhases: 读 bed-protection.enabled', anyc(gp, 'bed-protection.enabled'))
ok('GamePhases: 读 bed-protection.seconds', anyc(gp, 'bed-protection.seconds'))
ok('GamePhases: 读 bed-protection.announce-after-seconds', anyc(gp, 'bed-protection.announce-after-seconds'))
ok('GamePhases: 有 isBedProtected / bedProtectionRemaining',
   'public static boolean isBedProtected' in gpj and 'public static int bedProtectionRemaining' in gpj)
ok('GamePhases: 爆炸事件也会挡床（EntityExplode / BlockExplode）',
   'onEntityExplode' in gpj and 'onBlockExplode' in gpj)
ok('GamePhases: 用 nms.isBed 判定床方块', 'isBed' in gpj)
ok('GamePhases: 开局 5 秒提示 + 结束提示（START/END 两套消息）',
   anyc(gp, 'game-bed-protection-start-title') and anyc(gp, 'game-bed-protection-end-title'))

bp = clean(javap(JAR, C('listeners.BreakPlace')))
ok('BreakPlace: 拆床前先查床保护', 'GamePhases.isBedProtected' in bp)
ok('BreakPlace: 保护期提示剩余秒数', 'bedProtectionRemaining' in bp)

# =====================================================================
print()
print('[3] 血量提升阶段')
# =====================================================================
ok('GamePhases: 读 health-upgrade.phases', anyc(gp, 'health-upgrade.phases'))
ok('GamePhases: 支持 heal-on-upgrade', anyc(gp, 'health-upgrade.heal-on-upgrade'))
ok('GamePhases: 用 Attribute.MAX_HEALTH 改上限',
   'Attribute.MAX_HEALTH' in gpj and 'setBaseValue' in gpj)
ok('GamePhases: 阶段按 time-seconds / add-health 解析',
   anyc(gp, 'time-seconds') and anyc(gp, 'add-health'))
ok('GamePhases: 有 resetPlayer（离局还原 20）', 'public static void resetPlayer' in gpj)
ok('GamePhases: 每秒 tick（runTaskTimer）', 'runTaskTimer' in gpj)
ok('GamePhases: 中途加入补上限（ensureMax）', 'ensureMax' in gpj)

mc = consts(JAR, C('configuration.MainConfig'))
ok('MainConfig: bed-protection.seconds 默认键', anyc(mc, 'bed-protection.seconds'))
ok('MainConfig: health-upgrade.phases 默认键', anyc(mc, 'health-upgrade.phases'))
ok('MainConfig: play-again.slot 默认键', anyc(mc, 'play-again.slot'))
ok('MainConfig: force-respawn-after-seconds 默认键', anyc(mc, 'respawn-watchdog.force-respawn-after-seconds'))

# =====================================================================
print()
print('[4] 旁观「再来一局」纸张')
# =====================================================================
pa = consts(JAR, C('support.xp.PlayAgainItem'))
paj = clean(javap(JAR, C('support.xp.PlayAgainItem')))
ok('PlayAgainItem: 自定义数据标记存在', anyc(pa, 'XPP-LAY-AGAIN'))
ok('PlayAgainItem: 读 play-again.slot / material / enabled',
   anyc(pa, 'play-again.slot') and anyc(pa, 'play-again.material') and anyc(pa, 'play-again.enabled'))
ok('PlayAgainItem: 先 removeSpectator 再 addPlayer',
   'removeSpectator' in paj and 'addPlayer' in paj)
ok('PlayAgainItem: 只匹配 waiting / starting', 'GameState.waiting' in paj and 'GameState.starting' in paj)
ok('PlayAgainItem: 右键只处理主手', 'EquipmentSlot.HAND' in paj)
ok('Arena#sendSpectatorCommandItems 会发这张纸', 'PlayAgainItem.give' in arena)

xp = clean(javap(JAR, C('xpeconomy.XpEconomy')))
ok('XpEconomy: 注册 PlayerStateFix', 'PlayerStateFix.init' in xp)
ok('XpEconomy: 注册 GamePhases', 'GamePhases.init' in xp)
ok('XpEconomy: 注册 PlayAgainItem', 'PlayAgainItem.init' in xp)

# =====================================================================
print()
print('[5] 语言键（zh_cn / en）')
# =====================================================================
zh = consts(JAR, C('language.SimplifiedChinese'))
en = consts(JAR, C('language.English'))
for key in ['game-bed-protection-start-title', 'game-bed-protection-start-subtitle',
            'game-bed-protection-end-title', 'game-bed-protection-end-subtitle',
            'game-bed-protection-deny', 'game-health-upgrade-title',
            'game-health-upgrade-subtitle', 'spectator-play-again-name',
            'spectator-play-again-lore', 'spectator-play-again-no-arena']:
    ok('zh_cn: ' + key, anyc(zh, key))
for key in ['game-bed-protection-start-title', 'game-bed-protection-end-title',
            'game-health-upgrade-title', 'spectator-play-again-name']:
    ok('en: ' + key, anyc(en, key))
ok('zh_cn: 床保护解除文案是「你可以去挖其他队伍的床啦」',
   anyc(zh, '你可以去挖其他队伍的床啦'))
ok('zh_cn: 开局副标题文案正确', anyc(zh, '此期间你无法挖掉其他队伍的床'))

# =====================================================================
print()
print('================ RESULT ================')
print('PASS=%d  FAIL=%d' % (len(passes), len(fails)))
if fails:
    print('FAILED:')
    for f in fails:
        print('  - ' + f)
sys.exit(1 if fails else 0)
