"""
XpBedWars 打包脚本。
以「上一版可用的 jar」为底，用本次 javac 产出的 class 覆盖同名条目，再补齐缺失条目，
最后交给 JDK 的 jar 工具重新打包。

必须用 Python zipfile 而不是 `jar uf`：shade 残留的
META-INF/versions/{9,11}/module-info.class 会让 jar 工具抛
InvalidModuleDescriptorException。这里直接跳过这些条目。
"""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BASE = ROOT / "BedWars1058-XpBedWars-25.2-1.21.11-fixed.jar"
OUT = ROOT / "build" / "XpBedWars-merged.jar"

CLASS_DIRS = [
    ROOT / "bedwars-plugin" / "target" / "classes",
    ROOT / "bedwars-api" / "target" / "classes",
    Path(r"C:\Users\Administrator\AppData\Local\Temp\libs\paf-stub"),
]

SKIP = {
    "META-INF/versions/9/module-info.class",
    "META-INF/versions/11/module-info.class",
    "module-info.class",
}

# 源码里已删除、因此必须从成品 jar 里一并剔除的条目。
# 底 jar 里残留的旧 class 不会被「覆盖」掉，只能显式丢弃。
DROP = {
    "com/andrei1058/bedwars/support/xp/PvpConfig.class",
    "com/andrei1058/bedwars/support/xp/FishingRodCombat.class",
    "com/andrei1058/bedwars/support/xp/SweepGuard.class",
    # R25：死亡快照恢复旧甲的 ArmorKeeper 整个删掉了，底 jar 里的旧 class 必须显式丢弃，
    # 否则源码已删除、成品里还在，行为跟源码不一致。
    "com/andrei1058/bedwars/support/xp/ArmorKeeper.class",
    # R42：ShopPricing 里的匿名内部类随「不再折算」一起删掉了，
    # 底 jar 里那份旧 class 必须丢弃，否则成品里留着一段死代码。
    "com/andrei1058/bedwars/support/xp/ShopPricing$1.class",
    # R49：队伍矿均衡分配整体删掉了（矿物掉回资源点），TeamBalance 连带两个
    # TeamSelector 内部类一起成了死代码；底 jar（R44）里还在，必须显式丢弃。
    "com/andrei1058/bedwars/support/xp/TeamBalance.class",
    "com/andrei1058/bedwars/support/xp/TeamSelector$Direction.class",
    "com/andrei1058/bedwars/support/xp/TeamSelector$LobbyGuard.class",
    # 旧版 MainConfig 里的两个匿名类，现在的 MainConfig 已经没有匿名内部类了
    "com/andrei1058/bedwars/configuration/MainConfig$1.class",
    "com/andrei1058/bedwars/configuration/MainConfig$2.class",
}


def relpath(root: Path, f: Path) -> str:
    return f.relative_to(root).as_posix()


def main() -> int:
    if not BASE.is_file():
        print("base jar missing:", BASE)
        return 1

    # 1) 收集要写入的 class（后者覆盖前者）
    new_entries = {}
    for d in CLASS_DIRS:
        if not d.is_dir():
            print("skip missing dir:", d)
            continue
        n = 0
        for f in d.rglob("*.class"):
            new_entries[relpath(d, f)] = f
            n += 1
        print("collected %5d classes from %s" % (n, d))
    print("total class entries:", len(new_entries))

    OUT.parent.mkdir(parents=True, exist_ok=True)

    # 2) 以旧 jar 为底，覆盖同名条目
    written, overwritten, skipped = 0, 0, 0
    with zipfile.ZipFile(BASE, "r") as zin, zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            name = item.filename
            if name in SKIP or name in DROP:
                skipped += 1
                continue
            if name in new_entries:
                zout.write(new_entries.pop(name), name)
                overwritten += 1
            else:
                zout.writestr(item, zin.read(name))
            written += 1

        # 3) 旧 jar 里没有的新类，追加进去
        appended = 0
        for name, path in sorted(new_entries.items()):
            zout.write(path, name)
            appended += 1

    print("kept=%d overwritten=%d appended=%d skipped_module_info=%d"
          % (written - overwritten, overwritten, appended, skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
