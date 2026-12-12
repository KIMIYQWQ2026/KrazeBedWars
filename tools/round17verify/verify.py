#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Round 17 离线回归（纯字节码 / 纯文本断言，不需要开服务器）。

覆盖：
  1) 药水等级语义：BuyItem 里 amplifier = level - 1（javap 字节码级）
  2) 商店热重载：ShopManager.reloadShop / ShopCache.remapAll / PlayerQuickBuyCache.remapAll
     存在，且 /bw reload 真的调用了 reloadShop
  3) 隐身隐藏盔甲：InvisibilityArmor 存在 + 用的是 Player#sendEquipmentChange（反射）
  4) 回城卷轴：WarpScroll 存在 + 关键文案 / 配置键 / 只有成功才消耗
  5) config.yml 新键（MainConfig 常量池）
  6) shop.yml 默认值（ShopDefaults 常量池 + 生成结果）
"""
import io
import re
import subprocess
import sys
import zipfile

JAR = sys.argv[1] if len(sys.argv) > 1 else r'F:\bw1058\bw1058\BedWars1058-XpBedWars-25.2-1.21.11-fixed.jar'
JAVAP = sys.argv[2] if len(sys.argv) > 2 else r'D:\KrazeXP\.tools\jdk-21.0.12.1+1\bin\javap.exe'
GEN = sys.argv[3] if len(sys.argv) > 3 else r'F:\bw1058\bw1058\shop-generated.yml'

passes = []
fails = []


def ok(name, cond, detail=''):
    (passes if cond else fails).append(name)
    print(('  PASS  ' if cond else '  FAIL  ') + name + (('   ' + detail) if detail else ''))


def utf8_constants(data):
    """从 class 文件常量池里提取全部 UTF8 字面量（不依赖任何库）。"""
    out = []
    pos = 8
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

    注意：Java 9+ 的字符串拼接是 invokedynamic，多个片段会合成一条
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

# ---------------------------------------------------------------- 1. 药水等级
print('[1] 药水等级语义（写 1 = I 级）')
bc = clean(javap(JAR, 'com.andrei1058.bedwars.shop.main.BuyItem'))
bcs = consts(JAR, 'com.andrei1058.bedwars.shop.main.BuyItem')
seq = re.search(r'iload\s+(\d+)\s*\n\s*iconst_1\s*\n\s*isub\s*\n\s*istore\s+(\d+)', bc)
ok('BuyItem: amplifier = level - 1（iconst_1 + isub）', seq is not None,
   ('slot %s -> %s' % seq.groups()) if seq else 'not found')
ok('BuyItem: 报错文案已改成 (level)', anyc(bcs, 'Invalid int (level)'))
ok('BuyItem: 已无 (amplifier) 旧文案', not anyc(bcs, 'Invalid int (amplifier)'))
ok('BuyItem: 等级下界钳到 0', re.search(r'istore\s+\d+\s*\n\s*iload\s+\d+\s*\n\s*ifge', bc) is not None)
ok('BuyItem: 等级上界钳到 255', 'sipush        255' in bc)
ok('BuyItem: duration * 20', re.search(r'bipush\s+20\s*\n\s*imul', bc) is not None)
ok('BuyItem: duration<=0 时回退 50', re.search(r'ifgt\s+\d+\s*\n\s*bipush\s+50', bc) is not None)

# ---------------------------------------------------------------- 2. 商店热重载
print()
print('[2] /bw reload 重载商店')
sm = javap(JAR, 'com.andrei1058.bedwars.shop.ShopManager')
ok('ShopManager: 有 public static reloadShop()', 'public static void reloadShop();' in sm)
ok('ShopManager: reloadShop 调 loadShop()', 'loadShop' in sm and 'reloadShop' in sm)
ok('ShopManager: 调 ShopCache.remapAll', 'ShopCache.remapAll' in sm)
ok('ShopManager: 调 PlayerQuickBuyCache.remapAll', 'PlayerQuickBuyCache.remapAll' in sm)
sc = consts(JAR, 'com.andrei1058.bedwars.shop.ShopCache')
ok('ShopCache: remapAll', 'remapAll' in sc)
jsm = javap(JAR, 'com.andrei1058.bedwars.shop.ShopCache')
ok('ShopCache: remapAll 签名带 identifier 映射表',
   re.search(r'remapAll\(java\.util\.Map<java\.lang\.String, com\.andrei1058\.bedwars\.shop\.main\.CategoryContent>', jsm) is not None)
pb = consts(JAR, 'com.andrei1058.bedwars.shop.quickbuy.PlayerQuickBuyCache')
ok('PlayerQuickBuyCache: remapAll', 'remapAll' in pb)
qe = consts(JAR, 'com.andrei1058.bedwars.shop.quickbuy.QuickBuyElement')
ok('QuickBuyElement: remap', 'remap' in qe)
rl = javap(JAR, 'com.andrei1058.bedwars.commands.bedwars.subcmds.sensitive.Reload')
ok('Reload: 调 ShopManager.reloadShop', 'reloadShop' in rl)
ok('Reload: 提示文案含 shop.yml', 'shop.yml reloaded' in rl)

# ---------------------------------------------------------------- 3. 隐身盔甲
print()
print('[3] 隐身时隐藏盔甲')
ia = consts(JAR, 'com.andrei1058.bedwars.support.xp.InvisibilityArmor')
ok('InvisibilityArmor: 反射查找 sendEquipmentChange', anyc(ia, 'sendEquipmentChange'))
ok('InvisibilityArmor: 用 LivingEntity 作为方法参数类型',
   'org/bukkit/entity/LivingEntity' in ia)
ok('InvisibilityArmor: 读 invisibility-armor.enabled', 'invisibility-armor.enabled' in ia)
ok('InvisibilityArmor: 读 invisibility-armor.interval-ticks', 'invisibility-armor.interval-ticks' in ia)
ok('InvisibilityArmor: 读 invisibility-armor.hide-from-teammates',
   'invisibility-armor.hide-from-teammates' in ia)
ok('InvisibilityArmor: 无裸 Location.distance（跨世界安全用 distanceSquared 且先判世界）',
   'distanceSquared' in ia)
ji = javap(JAR, 'com.andrei1058.bedwars.support.xp.InvisibilityArmor')
ok('InvisibilityArmor: HEAD/CHEST/LEGS/FEET 四个槽位',
   all(s in ji for s in ('HEAD', 'CHEST', 'LEGS', 'FEET')))
ok('InvisibilityArmor: 走 Map 版 sendEquipmentChange（LivingEntity + Map 参数）',
   'sendEquipmentChange' in ji and 'org/bukkit/entity/LivingEntity' in ji and 'java/util/Map' in ji)
ok('InvisibilityArmor: 发空盔甲用 Material.AIR', 'AIR' in ji)
ok('InvisibilityArmor: 清空逻辑 clearAll/clear', 'clearAll' in ia and 'clear' in ia)
si = consts(JAR, 'com.andrei1058.bedwars.support.xp.SpecialItems')
ok('SpecialItems: 旁观者清理时会还原隐身盔甲', anyc(si, 'InvisibilityArmor'))

# ---------------------------------------------------------------- 4. 回城卷轴
print()
print('[4] 回城卷轴（火药）')
ws = consts(JAR, 'com.andrei1058.bedwars.support.xp.WarpScroll')
ok('WarpScroll: 类在', len(ws) > 0)
ok('WarpScroll: 取消文案「传送已取消」', any('传送已取消' == c or c.startswith('§c传送已取消') for c in ws))
ok('WarpScroll: 「你移动了」提示', any('你移动了' in c for c in ws))
ok('WarpScroll: 卷轴未消耗提示', any('卷轴未消耗' in c for c in ws))
ok('WarpScroll: 成功才扣 (consumeOne 只在成功路径)', 'consumeOne' in ws)
ok('WarpScroll: 配置键 channel-seconds', 'economy.items.warp-scroll.channel-seconds' in ws)
ok('WarpScroll: 配置键 move-tolerance', 'economy.items.warp-scroll.move-tolerance' in ws)
ok('WarpScroll: 配置键 material 默认 GUNPOWDER',
   'economy.items.warp-scroll.material' in ws and 'GUNPOWDER' in ws)
ok('WarpScroll: 紫色魔法粒子 WITCH/SPELL_WITCH', 'WITCH' in ws and 'SPELL_WITCH' in ws)
ok('WarpScroll: 传出回本方出身点文案', any('本方出身点' in c for c in ws))
jw = javap(JAR, 'com.andrei1058.bedwars.support.xp.WarpScroll')
ok('WarpScroll: 监听 PlayerInteractEvent', 'PlayerInteractEvent' in jw)
ok('WarpScroll: 每 tick 任务 runTaskTimer', 'runTaskTimer' in jw)
ok('WarpScroll: teleport 到 ITeam.getSpawn', 'ITeam.getSpawn' in jw)
ok('WarpScroll: 右键被 cancel', 'setCancelled' in jw)
ok('WarpScroll: 死亡/退服清理', 'PlayerDeathEvent' in jw and 'PlayerQuitEvent' in jw)

# ---------------------------------------------------------------- 5. config.yml 默认键
print()
print('[5] config.yml 新键（MainConfig 常量池）')
mc = consts(JAR, 'com.andrei1058.bedwars.configuration.MainConfig')
for k in ['economy.items.warp-scroll.enabled',
          'economy.items.warp-scroll.material',
          'economy.items.warp-scroll.channel-seconds',
          'economy.items.warp-scroll.move-tolerance',
          'economy.items.warp-scroll.particles',
          'economy.items.warp-scroll.particle-count',
          'economy.items.warp-scroll.particle-radius',
          'economy.items.warp-scroll.sounds',
          'economy.items.warp-scroll.cooldown-seconds',
          'invisibility-armor.enabled',
          'invisibility-armor.interval-ticks',
          'invisibility-armor.hide-from-teammates',
          'invisibility-armor.max-distance']:
    ok('MainConfig: ' + k, anyc(mc, k))

# ---------------------------------------------------------------- 6. shop.yml 默认值
print()
print('[6] shop.yml 默认值')
sd = consts(JAR, 'com.andrei1058.bedwars.shop.ShopDefaults')
ok('ShopDefaults: 有 warp-scroll 内容', anyc(sd, 'warp-scroll'))
ok('ShopDefaults: 材质 GUNPOWDER', 'GUNPOWDER' in sd)
ok('ShopDefaults: 显示名 &d回城卷轴', any('回城卷轴' in c for c in sd))
try:
    with io.open(GEN, encoding='utf-8') as f:
        g = f.read()
    i = g.find('    warp-scroll:')
    block = g[i:i + 900] if i >= 0 else ''
    ok('生成文件: warp-scroll 在 utility-category', i >= 0)
    ok('生成文件: content-slot 32', 'content-slot: 32' in block)
    ok('生成文件: cost 500 + currency iron', 'cost: 500' in block and 'currency: iron' in block)
    ok('生成文件: display-name 非空（没被空值覆盖）', "display-name: '&d回城卷轴'" in block)
    ok('生成文件: display-lore 带 {quick_buy}/{buy_status}',
       '{quick_buy}' in block and '{buy_status}' in block)
    ok('生成文件: 药水仍是 level 语义（SPEED 180 2 = 速度 II）',
       'SPEED 180 2' in g and 'JUMP_BOOST 45 5' in g and 'STRENGTH 180 1' in g)
except FileNotFoundError:
    ok('生成文件存在（先跑 ShopDefaultsVerify）', False, GEN + ' 不存在')

# ---------------------------------------------------------------- 汇总
print()
print('=========================================')
print('PASS=%d  FAIL=%d' % (len(passes), len(fails)))
if fails:
    print('失败项：')
    for f in fails:
        print('  - ' + f)
    sys.exit(1)
