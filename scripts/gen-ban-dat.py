#!/usr/bin/env python3
"""
gen-ban-dat.py — 将 lists/*.txt 中的 CIDR 打包成 Xray/V2Ray geoip protobuf 格式的 ban.dat
                  Build lists/ban.dat (Xray/V2Ray geoip protobuf) from all lists/*.txt CIDR files.

用法 / Usage:
    python3 scripts/gen-ban-dat.py

输出 / Output: lists/ban.dat
在 Xray 路由中引用 / Reference in Xray routing: ext:ban.dat:cdn

Protobuf 结构 / Schema (v2ray geoip.proto):
    message CIDR       { bytes ip = 1; uint32 prefix = 2; }
    message GeoIP      { string country_code = 1; repeated CIDR cidr = 2; }
    message GeoIPList  { repeated GeoIP entry = 1; }

无外部依赖，使用 stdlib 手动编码 protobuf。
No external dependencies — pure stdlib protobuf encoding.
"""

import ipaddress
import os
import sys


# ── 最小化 protobuf 编码器 / Minimal protobuf encoder ────────────────────────

def _varint(n: int) -> bytes:
    buf = []
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            buf.append(0x80 | b)
        else:
            buf.append(b)
            break
    return bytes(buf)


def _field_ldelim(field: int, data: bytes) -> bytes:
    """Wire type 2（变长）: tag + varint(len) + data"""
    return _varint((field << 3) | 2) + _varint(len(data)) + data


def _field_varint(field: int, n: int) -> bytes:
    """Wire type 0（varint）: tag + varint(value)"""
    return _varint((field << 3) | 0) + _varint(n)


# ── protobuf 消息编码 / Message encoders ──────────────────────────────────────

def encode_cidr(cidr_str: str) -> bytes:
    net = ipaddress.ip_network(cidr_str, strict=False)
    ip_bytes = net.network_address.packed   # IPv4: 4 字节，IPv6: 16 字节
    prefix = net.prefixlen
    return _field_ldelim(1, ip_bytes) + _field_varint(2, prefix)


def encode_geoip(country_code: str, cidrs: list) -> bytes:
    data = _field_ldelim(1, country_code.upper().encode())
    for cidr in cidrs:
        data += _field_ldelim(2, encode_cidr(cidr))
    return data


def encode_geoiplist(entries: dict) -> bytes:
    data = b""
    for code, cidrs in entries.items():
        data += _field_ldelim(1, encode_geoip(code, cidrs))
    return data


# ── 主流程 / Main ──────────────────────────────────────────────────────────────

def main() -> None:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    lists_dir = os.path.join(script_dir, "..", "lists")
    out_path = os.path.join(lists_dir, "ban.dat")

    seen: set = set()
    all_cidrs = []
    files_read = 0

    for fname in sorted(os.listdir(lists_dir)):
        if not fname.endswith(".txt"):
            continue
        fpath = os.path.join(lists_dir, fname)
        with open(fpath) as f:
            for line in f:
                cidr = line.strip()
                if not cidr or cidr.startswith("#"):
                    continue
                try:
                    net = ipaddress.ip_network(cidr, strict=False)
                    key = str(net)   # 规范化后再去重 / normalise before dedup
                    if key not in seen:
                        seen.add(key)
                        all_cidrs.append(key)
                except ValueError:
                    print(f"[WARN] 跳过无效 CIDR / skipping invalid CIDR '{cidr}' in {fname}", file=sys.stderr)
        files_read += 1

    if not all_cidrs:
        print("[ERR] 未找到任何 CIDR，请确认 lists/ 目录已有数据。/ No CIDRs found — is lists/ populated?", file=sys.stderr)
        sys.exit(1)

    print(f"[INFO] 读取 {files_read} 个文件，共 {len(all_cidrs)} 条 CIDR / {files_read} files, {len(all_cidrs)} CIDRs → {out_path}")

    raw = encode_geoiplist({"cdn": all_cidrs})
    with open(out_path, "wb") as f:
        f.write(raw)

    print(f"[OK]  ban.dat 已写入 / written ({len(raw):,} bytes)")


if __name__ == "__main__":
    main()
