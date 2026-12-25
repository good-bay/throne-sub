#!/usr/bin/env python3
"""定时合并 4 个源订阅，生成 sub.txt（明文）和 sub-base64.txt。

安全规则：任一源拉取失败、或合并后节点太少时直接报错退出，
不覆盖仓库里已有的 sub.txt，避免源站抽风时把订阅清空。
"""
import base64
import sys
import time
import urllib.parse
import urllib.request

SOURCES = [
    ("年卡0126", "https://raw.githubusercontent.com/hdiwbdg18794/nekobox-sub/main/%E5%B9%B4%E5%8D%A10126"),
    ("年卡1111号", "https://raw.githubusercontent.com/hdiwbdg18794/nekobox-sub/main/%E5%B9%B4%E5%8D%A11111%E5%8F%B7"),
    ("年卡191919", "https://raw.githubusercontent.com/hdiwbdg18794/nekobox-sub/main/%E5%B9%B4%E5%8D%A1191919"),
    ("年卡222222", "https://raw.githubusercontent.com/hdiwbdg18794/nekobox-sub/main/%E5%B9%B4%E5%8D%A1222222"),
]

MIN_NODES = 10  # 合并后少于这个数视为异常，不覆盖旧订阅


def fetch(url: str) -> str:
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "throne-sub-merge"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"拉取失败: {url} -> {last_err}")


def parse_lines(text: str) -> list:
    """源文件可能是明文一行一个，也可能是整段 Base64，两种都认。"""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if lines and not any("://" in ln for ln in lines):
        try:
            padded = text.strip() + "=" * (-len(text.strip()) % 4)
            decoded = base64.b64decode(padded).decode("utf-8", "replace")
            lines = [ln.strip() for ln in decoded.splitlines() if ln.strip()]
        except Exception:
            pass
    return [ln for ln in lines if "://" in ln]


def add_prefix(link: str, source_name: str) -> str:
    """节点名前面加来源，如 [年卡0126] 美国01，避免四份同名分不清。"""
    base, sep, frag = link.partition("#")
    name = urllib.parse.unquote(frag) if sep else ""
    new_name = f"[{source_name}] {name}".strip()
    return base + "#" + urllib.parse.quote(new_name, safe="")


def merge(fetched) -> list:
    seen = set()
    out = []
    for source_name, text in fetched:
        for link in parse_lines(text):
            key = link.split("#", 1)[0]  # 同一节点在不同源出现只留一份
            if key in seen:
                continue
            seen.add(key)
            out.append(add_prefix(link, source_name))
    return out


def main() -> int:
    fetched = []
    for name, url in SOURCES:
        text = fetch(url)
        count = len(parse_lines(text))
        print(f"{name}: {count} 个节点")
        if count == 0:
            print(f"错误: {name} 没解析出节点，停止，不覆盖旧订阅", file=sys.stderr)
            return 1
        fetched.append((name, text))

    nodes = merge(fetched)
    print(f"合并去重后: {len(nodes)} 个节点")
    if len(nodes) < MIN_NODES:
        print("错误: 节点太少，疑似源站异常，停止，不覆盖旧订阅", file=sys.stderr)
        return 1

    plain = "\n".join(nodes) + "\n"
    with open("sub.txt", "w", encoding="utf-8") as f:
        f.write(plain)
    with open("sub-base64.txt", "w", encoding="utf-8") as f:
        f.write(base64.b64encode(plain.encode("utf-8")).decode("ascii") + "\n")
    print("已生成 sub.txt 和 sub-base64.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
