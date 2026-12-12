#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 18 离线回归（纯字节码断言，不需要开服务器）。

覆盖：
  1) 对局内公屏聊天：ChatFormatting 里的 arena-wide / 旁观者共享 / 队内前缀 / debug
  2) 新 API 常量：ConfigPath 的 chat-settings.* 与 Messages.FORMATTING_CHAT_ARENA
  3) config.yml 新键（MainConfig 常量池）
  4) 语言文件默认值：zh_cn / en 的 format-chat-arena
  5) 回归：原版行为仍在（setRecipients 仍读 chat-settings.global；喊话 ! 仍走原逻辑）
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
    """常量池里是否存在「包含」needle 的字面量。

    Java 9+ 的字符串拼接是 invokedynamic，多个片段会合成一条
    '前缀 \\x01 后缀' 的 recipe，所以拼接进去的文案不能按整体相等去比。
    """
    return any(needle in c for c in lst)


def javap(jar, cls):
    p = subprocess.run([JAVAP, '-c', '-p', '-cp', jar, cls],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return p.stdout.decode('utf-8', 'replace')


def clean(bc):
    """去掉 javap 的 `   839: ` 字节码偏移前缀，方便写跨行正则。"""
    return re.sub(r'^\s*\d+:\s*', '', bc, flags=re.M)


print('jar  =', JAR)
print('javap=', JAVAP)
print()

CF = 'com.andrei1058.bedwars.listeners.chat.ChatFormatting'

# ------------------------------------------------- 1. ChatFormatting 新逻辑
print('[1] ChatFormatting：对局内公屏聊天')
cf = consts(JAR, CF)
jcf = javap(JAR, CF)
jcfc = clean(jcf)
ok('ChatFormatting: 类在', len(cf) > 0)
for m in ['arenaChat', 'sendArenaWide', 'parsePHoldersCustom', 'teamTag', 'debugChat',
          'optBool', 'optString']:
    ok('ChatFormatting: 方法 ' + m, m in jcf)
for k in ['chat-settings.arena-wide',
          'chat-settings.spectators-share-chat',
          'chat-settings.team-channel-prefix',
          'chat-settings.debug']:
    ok('ChatFormatting: 常量 ' + k, anyc(cf, k))
# 注意：Messages 里的键都是 `public static String`（**不是 final**），不是编译期常量，
# 所以字面量只存在于 Messages.class 里，调用方常量池里只有字段名。
ok('ChatFormatting: 引用 Messages.FORMATTING_CHAT_ARENA', anyc(cf, 'FORMATTING_CHAT_ARENA'))
ok('ChatFormatting: 启动日志（确认配置读到了）', anyc(cf, 'Chat formatting enabled'))
ok('ChatFormatting: 收件人仍走 setRecipients', 'setRecipients' in jcf)
ok('ChatFormatting: setRecipients 仍读 chat-settings.global（原版开关保留）',
   anyc(cf, 'chat-settings.global'))
ok('ChatFormatting: 仍处理喊话/喊话冷却', 'ShoutCommand' in jcf or 'isShoutCooldown' in jcf)
ok('ChatFormatting: 队内频道先判 isShouting（不与喊话冲突）',
   re.search(r'invokestatic.*isShouting', jcfc) is not None)
ok('ChatFormatting: 旁观者分支用 FORMATTING_CHAT_SPECTATOR（arena-wide 关闭时回退原版）',
   anyc(cf, 'FORMATTING_CHAT_SPECTATOR'))
ok('ChatFormatting: 公屏用 format-chat-arena 且缺失时回退 team 格式',
   'exists' in jcf and anyc(cf, 'FORMATTING_CHAT_ARENA') and anyc(cf, 'FORMATTING_CHAT_TEAM'))
ok('ChatFormatting: {message} -> %2$s（兼容原版 String.format 渲染）',
   anyc(cf, '%2$s'))
ok('ChatFormatting: 旁观者 {team} 用 FORMAT_PAPI_PLAYER_TEAM_SPECTATOR',
   anyc(cf, 'FORMAT_PAPI_PLAYER_TEAM_SPECTATOR'))
ok('ChatFormatting: 公屏回退格式 = FORMATTING_CHAT_TEAM（MISSING_LANG 判定）',
   anyc(cf, 'MISSING_LANG'))
ok('ChatFormatting: 收件人按 UUID 去重', 'java/util/UUID' in jcf and 'java/util/HashSet' in jcf)
ok('ChatFormatting: 发言者本人一定在收件人里（getUniqueId 加入 audience）',
   re.search(r'getUniqueId', jcfc) is not None)
ok('ChatFormatting: collect 辅助方法（按 UUID 收人）', 'collect' in jcf)
ok('ChatFormatting: 竞技场列表为空时退化同世界广播', anyc(cf, '退化为同世界广播') and 'getWorld' in jcf)
ok('ChatFormatting: 该告警有节流（不刷屏）', '30000' in jcfc)
ok('ChatFormatting: 读竞技场玩家/旁观者/队伍',
   all(s in jcf for s in ('IArena.getPlayers', 'IArena.getSpectators', 'IArena.getTeam')))

# ------------------------------------------------- 2. 新 API 常量
print()
print('[2] API 常量（ConfigPath / Messages）')
cp = consts(JAR, 'com.andrei1058.bedwars.api.configuration.ConfigPath')
for k in ['chat-settings.arena-wide', 'chat-settings.spectators-share-chat',
          'chat-settings.team-channel-prefix', 'chat-settings.debug']:
    ok('ConfigPath: ' + k, k in cp)
msg = consts(JAR, 'com.andrei1058.bedwars.api.language.Messages')
ok('Messages: format-chat-arena', anyc(msg, 'format-chat-arena'))
ok('Messages: 原 format-chat-* 未动',
   all(anyc(msg, k) for k in ['format-chat-lobby', 'format-chat-waiting',
                              'format-chat-global', 'format-chat-team',
                              'format-chat-spectator']))

# ------------------------------------------------- 3. config.yml 新键
print()
print('[3] config.yml 新键（MainConfig 常量池）')
mc = consts(JAR, 'com.andrei1058.bedwars.configuration.MainConfig')
for k in ['chat-settings.arena-wide', 'chat-settings.spectators-share-chat',
          'chat-settings.team-channel-prefix', 'chat-settings.debug']:
    ok('MainConfig: ' + k, anyc(mc, k))
ok('MainConfig: 原 chat-settings.global 仍在', anyc(mc, 'chat-settings.global'))
ok('MainConfig: 原 chat-settings.format 仍在', anyc(mc, 'chat-settings.format'))

# ------------------------------------------------- 4. 语言文件默认值
print()
print('[4] 语言文件 format-chat-arena 默认值')
zh = consts(JAR, 'com.andrei1058.bedwars.language.SimplifiedChinese')
en = consts(JAR, 'com.andrei1058.bedwars.language.English')
# Messages 的键是非 final 字段，语言类常量池里只有字段名，字面量在 Messages.class
ok('zh_cn: 注册了 FORMATTING_CHAT_ARENA', anyc(zh, 'FORMATTING_CHAT_ARENA'))
ok('zh_cn: 公屏默认值含 {team} 与 {message}',
   any('{team}' in c and '{message}' in c and '%2$s' not in c and '{level}' in c for c in zh))
ok('zh_cn: 原 FORMATTING_CHAT_TEAM 仍在', anyc(zh, 'FORMATTING_CHAT_TEAM'))
ok('zh_cn: 原 FORMATTING_CHAT_SPECTATOR 仍在', anyc(zh, 'FORMATTING_CHAT_SPECTATOR'))
ok('zh_cn: 原 FORMATTING_CHAT_SHOUT 仍在', anyc(zh, 'FORMATTING_CHAT_SHOUT'))
ok('en: 注册了 FORMATTING_CHAT_ARENA', anyc(en, 'FORMATTING_CHAT_ARENA'))
ok('en: 原 FORMATTING_CHAT_TEAM 仍在', anyc(en, 'FORMATTING_CHAT_TEAM'))

# ------------------------------------------------- 5. 汇总
print()
print('=========================================')
print('PASS=%d  FAIL=%d' % (len(passes), len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
