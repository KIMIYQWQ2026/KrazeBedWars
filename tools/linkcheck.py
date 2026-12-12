"""
链接级验证：把 jar 内每个 class 的常量池里所有 CONSTANT_Class 项拿出来，
逐个检查是否能在 [jar 自身] 或 [外部 classpath] 中解析到。

这正是原 bug 的检测点——新编的类引用 org/bstats/*（原始包名），
但 jar 里只有 com/andrei1058/bedwars/libs/bstats/*，于是运行期 NoClassDefFoundError。
"""
import zipfile
import struct
import sys
import os

FIXED = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4,
         15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}


def parse(data):
    """返回 (utf8列表, class索引->内部名)。"""
    count = struct.unpack(">H", data[8:10])[0]
    i = 10
    utf8 = {}
    classrefs = []  # (cp_index, name)
    idx = 1
    while idx < count:
        tag = data[i]
        i += 1
        if tag == 1:
            ln = struct.unpack(">H", data[i:i + 2])[0]
            utf8[idx] = data[i + 2:i + 2 + ln].decode("utf-8", "replace")
            i += 2 + ln
        elif tag == 7:  # Class
            ni = struct.unpack(">H", data[i:i + 2])[0]
            classrefs.append((idx, ni))
            i += 2
        else:
            size = FIXED.get(tag)
            if size is None:
                raise ValueError("tag %d" % tag)
            i += size
        idx += 2 if tag in (5, 6) else 1
    return utf8, classrefs


def main(jar_path, cp_jar):
    z = zipfile.ZipFile(jar_path)
    entries = set(n[:-6] for n in z.namelist() if n.endswith(".class"))

    external = set()
    for p in cp_jar:
        if os.path.isdir(p):
            for dp, _, fs in os.walk(p):
                for f in fs:
                    if f.endswith(".class"):
                        full = os.path.join(dp, f)
                        external.add(os.path.relpath(full, p).replace(os.sep, "/")[:-6])
        else:
            external.update(n[:-6] for n in zipfile.ZipFile(p).namelist() if n.endswith(".class"))

    # 数组/基本类型的内部名形如 [I [Lcom/foo/Bar; B I J ... -> 归一化
    PRIMITIVES = set("BCDFIJSZV")
    def normalize(n):
        while n.startswith("["):
            n = n[1:]
        if n.startswith("L") and n.endswith(";"):
            n = n[1:-1]
        return n

    unresolved = {}
    total_refs = 0
    for name in sorted(entries):
        try:
            utf8, refs = parse(z.read(name + ".class"))
        except Exception as e:
            unresolved.setdefault("PARSE-FAIL:" + name, []).append(str(e))
            continue
        for ci, ni in refs:
            target = utf8.get(ni)
            if not target:
                continue
            t = normalize(target)
            total_refs += 1
            # 基本类型 / 数组 / JDK 平台类由 JVM 提供
            if t in PRIMITIVES:
                continue
            if t.startswith("java/") or t.startswith("javax/") or t.startswith("jdk/") \
               or t.startswith("sun/") or t.startswith("com/sun/"):
                continue
            if t not in entries and t not in external:
                unresolved.setdefault(t, []).append(name)

    print("classes in jar: %d | class refs checked: %d" % (len(entries), total_refs))
    print("external classpath entries: %d" % len(external))
    if not unresolved:
        print("RESULT: OK - all class references resolve")
    else:
        print("RESULT: %d unresolved target(s)" % len(unresolved))
        for t, users in sorted(unresolved.items())[:40]:
            print("   %-60s <- %d class(es), e.g. %s" % (t, len(users), users[0]))
    return 0 if not unresolved else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))