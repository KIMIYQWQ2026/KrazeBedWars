<p align="center">
  <img src=".github/assets/logo_300x300.png" width="180" alt="XpBedWars">
</p>

<h1 align="center">XpBedWars</h1>

<p align="center">
  基于 <a href="https://github.com/andrei1058/BedWars1058">BedWars1058</a> 二次开发的「经验起床战争」服务端插件<br>
  <b>Minecraft 1.21.11 · Paper / Spigot · Java 17+ · GPL-3.0</b>
</p>

---

## 这是什么

XpBedWars 在原版 BedWars1058（25.2）的基础上，把「用经验等级当货币」这条玩法线做成了一个可切换的地图模式，
并补齐了一整套中式起床战争服务器常用的战斗手感、菜单、提示与平衡逻辑。

- 同一台服务器上，**每张地图可以独立选择经济模式**：`xp`（经验模式）或 `default`（原版矿物模式）
- 经验模式下商店、升级店、附魔店、矿物生成器、护甲降级、重生护甲全部按经验体系重做
- 模式切换即时生效，不需要重启服务器

## 主要特性

**经济与商店**

- 双经济模式（`xp` / `default`），按地图独立配置，两套商店、两套生成器配置互不干扰
- 普通模式商店回归 BedWars1058 官方默认商品与定价
- 经验模式：死亡后护甲逐件降一级、按件保留附魔、重生自动给队伍色皮革套
- 商店价格、附魔等级、矿物产出均有独立配置文件

**战斗手感**

- 近战、火球、TNT 的击退交回服务端原版计算，避免多重叠加导致「飞天」
- 仅保留击退棒（带击退附魔的木棍）单一倍率加成，水平分量缩放、Y 分量不变
- 火焰弹按弹射距离与高度计算伤害，带伤害上限，不炸地形
- 鱼竿伤害归零（钩人不再扣血），副手鱼竿禁止抛竿
- 摔落伤害按超出格数计算并吃护甲减免
- 力量药水伤害改为可配置的加法模型，消除等级跳变

**资源与平衡**

- 队伍矿物生成器的掉落改为「池化平分」：范围内多名玩家按人数均分，中心格全额、外圈半额
- 开局队伍平衡：保留玩家自选队伍，只把人数最多的队伍里的散人挪给最少的队伍，`max-min <= 1` 即停
- 队伍间碰撞与挤压处理

**界面与交互**

- 选择游戏菜单：固定模式网格 → 房间列表 → 随机/搜索，支持再来一局按模式匹配
- 结算菜单：对局结束给赢家开 GUI（再来一局 / 返回大厅 / 个人战绩）
- 伤害提示（DamageIndicator）、血量提升提示、侧边栏与 TAB 中文化
- 个人设置菜单、快捷存入（左键末影箱）、回城卷轴、救援平台、指南针追踪敌人
- 全部道具接入冷却动画（`Player#setCooldown`）

**管理命令**

```
/krazebw                          查看帮助
/krazebw list                     列出所有地图及当前经济模式
/krazebw info <地图>               查看某张地图的模式
/krazebw set <地图> <xp|default>   切换某张地图的经济模式
/krazebw name set <地图> <显示名>   设置地图显示名（侧边栏/TAB/菜单共用）
/krazebw name list                列出地图显示名
/krazebw shops                    重载商店配置
/krazebw reload                   重载配置
```

别名：`/kbw`。权限：`krazebw.admin`（默认仅 OP）。

## 目录结构

```
XpBedWars/
├── bedwars-api/                 公共 API 模块
├── bedwars-plugin/              主插件（游戏逻辑、菜单、命令、xp 扩展）
│   └── src/main/java/com/andrei1058/bedwars/support/xp/   经验模式与手感相关模块
├── versionsupport_*/            各服务端版本的 NMS 适配
├── resetadapter_*/              地图重置适配（SlimeWorldManager / ASWM / SlimePaper）
├── tools/                       开发期的构建与离线验证脚本（含本机路径，仅作参考）
├── release/                     已构建的插件 jar
└── pom.xml                      Maven 聚合工程
```

## 构建

需要 **JDK 17+** 与 Maven 3.8+：

```bash
mvn -B clean package -DskipTests
```

产物：

```
bedwars-plugin/target/BedWars1058-<version>.jar
```

若依赖无法从中央仓库拉取（`codemc-nms` 等镜像偶发不稳定），重试或改用本地 `~/.m2` 缓存即可。

`release/` 下是已在 Paper 1.21.11 上验证过的构建，可直接放进 `plugins/` 使用。

## 使用前提

- 服务端：Paper / Spigot 1.21.11（NMS 适配模块需与服务端版本对应）
- 地图重置：内置 zip 重置，或安装 SlimeWorldManager / AdvancedSlimePaper 获得更快速度
- 可选依赖：Vault、PlaceholderAPI、Citizens、Parties、PartyAndFriends

## 许可与致谢

本项目遵循 **GNU GPL-3.0**（见 [LICENSE](LICENSE)），与上游保持一致。

- 上游：[BedWars1058](https://github.com/andrei1058/BedWars1058) by Andrei Dascălu 及贡献者
- 本项目在原作基础上修改，修改部分版权归 KIMIYQWQ 所有
- 二次分发请同样以 GPL-3.0 开源，并保留本文件与 LICENSE

上游更新日志见 [CHANGELOG](CHANGELOG)，贡献指南见 [CONTRIBUTING.md](CONTRIBUTING.md)。
