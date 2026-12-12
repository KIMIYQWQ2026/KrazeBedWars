"""
把编译产物的常量池 Utf8 项按 shade 规则重定位回 'com.andrei1058.bedwars.libs.*'。

背景：为了在无 Maven 的环境下编译，上一步曾把 classpath 里的依赖字节码
「还原成原始包名」，导致新编的 .class 全部引用 org.bstats.* 等原始包名；
但 jar 里实际装的是 shade 重定位后的类，运行时 NoClassDefFoundError。
本脚本做反向操作，把 .class 里的包名字符串改回 shade 后的名字。

实现要点（为什么可以整体重建常量池）：
- class 文件里常量池之后的所有结构（字段/方法/属性）都只通过 **u2 索引**
  引用常量池，不记录字节偏移，所以常量池总长度变化不影响后续解析。
- 因此直接「逐项解析 → 改写 Utf8 → 重新序列化 → 拼回原 body」即可。
- 绝不能原地改字节再补零：常量池是顺序解析的，尾部补零会被当成下一个项的 tag。
"""
import struct
import sys
import os

# 顺序敏感：sidebarutils 必须排在 sidebar 前面，否则会被抢先匹配
RELOCATIONS = [
    ("com/andrei1058/spigot/sidebarutils/", "com/andrei1058/bedwars/libs/updater/"),
    ("com/andrei1058/spigot/sidebar/",       "com/andrei1058/bedwars/libs/sidebar/"),
    ("com/zaxxer/hikari/",                   "com/andrei1058/bedwars/libs/hikari/"),
    ("org/slf4j/",                           "com/andrei1058/bedwars/libs/slf4j/"),
    ("org/bstats/",                          "com/andrei1058/bedwars/libs/bstats/"),
]

# 需要读取固定字节数的 tag（不含 Utf8）
FIXED = {
    3: 4,   # Integer
    4: 4,   # Float
    5: 8,   # Long    (占两个索引)
    6: 8,   # Double  (占两个索引)
    7: 2,   # Class
    8: 2,   # String
    9: 4,   # Fieldref
    10: 4,  # Methodref
    11: 4,  # InterfaceMethodref
    12: 4,  # NameAndType
    15: 3,  # MethodHandle
    16: 2,  # MethodType
    17: 4,  # Dynamic
    18: 4,  # InvokeDynamic
    19: 2,  # Module
    20: 2,  # Package
}


def rewrite(text):
    new = text
    for src, dst in RELOCATIONS:
        if src in new:
            new = new.replace(src, dst)
    return new


def process(path, dry=False):
    data = open(path, "rb").read()
    if data[:4] != b"\xca\xfe\xba\xbe":
        raise ValueError("not a class file: %s" % path)
    minor, major, count = struct.unpack(">HHH", data[4:10])

    i = 10
    out = [data[:10]]
    changed = 0
    idx = 1
    while idx < count:
        tag = data[i]
        start = i
        i += 1
        if tag == 1:
            ln = struct.unpack(">H", data[i:i + 2])[0]
            i += 2
            raw = data[i:i + ln]
            i += ln
            try:
                text = raw.decode("utf-8")
                new_text = rewrite(text)
            except UnicodeDecodeError:
                new_text = text = None
            if new_text is not None and new_text != text:
                enc = new_text.encode("utf-8")
                if len(enc) > 0xFFFF:
                    raise ValueError("utf8 overflow in %s" % path)
                out.append(b"\x01" + struct.pack(">H", len(enc)) + enc)
                changed += 1
            else:
                out.append(data[start:i])
        else:
            size = FIXED.get(tag)
            if size is None:
                raise ValueError("unknown tag %d in %s" % (tag, path))
            i += size
            out.append(data[start:i])

        if tag in (5, 6):  # Long/Double 占用两个索引
            idx += 2
        else:
            idx += 1

    if idx != count:
        raise ValueError("constant pool count mismatch in %s (%d vs %d)" % (path, idx, count))

    if changed == 0:
        return 0
    if not dry:
        new_data = b"".join(out) + data[i:]
        open(path, "wb").write(new_data)
        # 立刻回读校验字节码仍然合法
        check = open(path, "rb").read()
        assert check[:4] == b"\xca\xfe\xba\xbe"
        assert struct.unpack(">H", check[8:10])[0] == count
    return changed


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    roots = [a for a in sys.argv[1:] if not a.startswith("--")]
    total_files = total_cp = 0
    for root in roots:
        for dirpath, _, files in os.walk(root):
            for f in sorted(files):
                if not f.endswith(".class"):
                    continue
                p = os.path.join(dirpath, f)
                n = process(p, dry)
                if n:
                    total_files += 1
                    total_cp += n
                    print("  %-72s %d" % (os.path.relpath(p, root), n))
    print("files changed: %d, utf8 constants rewritten: %d" % (total_files, total_cp))