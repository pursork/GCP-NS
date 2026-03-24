# cdn-ip-ban

项目愿景：希望能够依托~~NS广大mjj~~开源社区的力量，不断完善脚本，实现某些极端网络环境下的流量转发技术路线的可行性验证，~~使每月的GCP账单都不扣费~~，Peace & Love。

技术栈，~~没什么技术~~：使用 **ipset + iptables** 封锁主流 CDN（Cloudflare / Fastly / Akamai）的全部 IP，阻断CDN相关的入站和出站流量，从而避免相关计费。

Block all IPs from major CDN providers (Cloudflare / Fastly / Akamai) using **ipset + iptables**, dropping both inbound and outbound traffic.

> 适用系统 / Tested on: Debian 12 · 需要 root 权限 / Requires root

---

## 一键安装 / Quick Install

```bash
curl -fsSL https://raw.githubusercontent.com/pursork/GCP-NS/main/install.sh | sudo bash
```

默认封锁全部三家 CDN 的 IPv4 + IPv6。
Blocks all three CDN providers (IPv4 + IPv6) by default.

**只封锁 Cloudflare：**
```bash
curl -fsSL https://raw.githubusercontent.com/pursork/GCP-NS/main/install.sh | sudo bash -s -- --provider=cloudflare
```

**跳过 IPv6 封锁：**
```bash
curl -fsSL https://raw.githubusercontent.com/pursork/GCP-NS/main/install.sh | sudo bash -s -- --no-ipv6
```

**安装后验证 / Post-install Verification**

```bash
# 1. 查看封锁状态，确认各 provider 已挂载 / Check status — all providers should show Hooked: 是/Yes
sudo cdn-ip-ban status

# 2. 拉取最新 IP 列表（可选，安装时已自动执行）/ Refresh IP lists (optional, already done on install)
sudo cdn-ip-ban update

# 3. 测试无 CDN 站点应正常连通 / Non-CDN site should be reachable
curl -sv --max-time 5 https://www.google.com -o /dev/null 2>&1 | grep -E "Connected|HTTP/"
# 预期 / Expected: Connected to ... — HTTP/2 200

# 4. 测试 Cloudflare 站点应被封锁 / Cloudflare site should be blocked (timeout or connection refused)
curl -sv --max-time 5 https://www.cloudflare.com -o /dev/null 2>&1 | grep -E "Connected|timed out|refused|HTTP/"
# 预期 / Expected: Connection timed out 或 / or no output (DROP 规则静默丢包 / silent drop)
```

> **说明 / Notes**
> - 步骤 3 返回 200 说明非 CDN 流量不受影响。
>   Step 3 returning 200 confirms non-CDN traffic is unaffected.
> - 步骤 4 超时（无响应）是正常现象，iptables DROP 规则会静默丢弃数据包而不发送 RST。
>   Step 4 timing out is expected — iptables DROP silently discards packets without sending a TCP RST.

---

## 命令 / Commands

```bash
sudo cdn-ip-ban status                           # 查看封锁状态 / Show status
sudo cdn-ip-ban update                           # 更新 IP 列表 / Refresh IP lists
sudo cdn-ip-ban uninstall                        # 卸载全部规则 / Remove all rules
sudo cdn-ip-ban uninstall --provider=fastly      # 只卸载 Fastly
sudo cdn-ip-ban install --provider=cloudflare    # 只封锁 Cloudflare（含 IPv6）
sudo cdn-ip-ban install --no-ipv6                # 只封锁 IPv4
```

---

## IP 列表来源 / IP List Sources

IP 列表由本仓库统一维护（[`lists/`](lists/)），GitHub Actions 每天自动从官方上游同步并提交变更。脚本优先使用仓库列表，不可用时自动回退到官方源。

IP lists are maintained in [`lists/`](lists/) and auto-synced daily from official upstreams via GitHub Actions. The script uses repo lists as primary source and falls back to official CDN URLs if unavailable.

| Provider   | 格式        | 官方上游 / Official Upstream |
|------------|-------------|------------------------------|
| Cloudflare | 纯文本/text | https://www.cloudflare.com/ips-v4 · /ips-v6 |
| Fastly     | JSON        | https://api.fastly.com/public-ip-list |
| Akamai     | 纯文本/text | [platformbuilds/Akamai-ASN-and-IPs-List](https://github.com/platformbuilds/Akamai-ASN-and-IPs-List) |

---

> 欢迎为本项目做出贡献（你也能够成为开发团队的一员），Just Do it!

> Fork后可以在自己仓库里可以直接修改后pr，不过需要注意，pr时请遵守模板，**防止cdn的ip封锁段被污染**

## 添加新 CDN 来源 / Contributing: Add a New CDN Provider

### 第一步：确认 IP 是否属于 CDN / Step 1: Verify an IP belongs to a CDN

**Cloudflare**
```bash
# 访问任意 Cloudflare 站点的 /cdn-cgi/trace，返回结果含 fl=（数据中心）和 ip=（你的 IP）
curl -s https://cloudflare.com/cdn-cgi/trace
# 或直接查询 1.1.1.1
curl -s https://1.1.1.1/cdn-cgi/trace
# 对比 Cloudflare 官方 IP 列表
curl -s https://www.cloudflare.com/ips-v4
```

**Fastly**
```bash
# Fastly 在响应头中注入 X-Served-By 和 X-Cache，可用 -I 检查
curl -sI https://www.fastly.com | grep -i "x-served-by\|x-cache"
# 对比官方 IP 列表（JSON 格式）
curl -s https://api.fastly.com/public-ip-list | jq '.addresses[]'
```

**Akamai**
```bash
# Akamai 响应头通常含 X-Check-Cacheable 或 AkamaiGHost
curl -sI https://www.akamai.com | grep -i "akamai\|x-check"
# 通过反向 DNS 判断（Akamai 节点 PTR 记录通常含 akamai.net / akamaiedge.net）
dig -x <IP>
```

**通用方法 / General Methods**
```bash
# ASN / 组织信息查询（最直接）
curl -s https://ipinfo.io/<IP> | jq '{org, asn}'
# 或用 whois
whois <IP> | grep -iE "org|netname|descr|owner"
# 反向 DNS
dig -x <IP> +short
```

> 常见 ASN 参考：Cloudflare = AS13335，Fastly = AS54113，Akamai = AS20940 / AS16625

### 第二步：根据模板提 PR / Step 2: Open a PR

在 [`providers/`](providers/) 目录下新建 `.conf` 文件，格式如下：

```bash
# providers/example.conf
PROVIDER_NAME="Example CDN"
PROVIDER_FORMAT="text"          # text | fastly_json
PROVIDER_IPV4_URL="https://example.com/ips-v4.txt"
PROVIDER_IPV6_URL="https://example.com/ips-v6.txt"
```
请在PR中给出为何要阻断该ip/该ip属于付费cdn的证据。

一般情况，我会在周末人工审核并合并PR，请务必参考PR的模板，若证据充分且合理会进行合并。

PR 提交时会自动加载模板，要求提供 IP 归属证明并确认无重复。合并后 GitHub Actions 自动更新 `lists/`，无需手动操作。

When opening a PR, a template will guide you to provide ownership evidence and confirm no duplicates. After merge, GitHub Actions updates `lists/` automatically.

---

## 工作原理 / How It Works

1. 从上述来源下载各 CDN 最新 IP 列表（IPv4 + IPv6）
   Downloads latest IP lists from the sources above (IPv4 + IPv6)
2. 写入 ipset（`hash:net`）
   Loads them into ipsets (`hash:net`)
3. 在 iptables / ip6tables 的 `INPUT` 和 `OUTPUT` 链添加 DROP 规则
   Adds DROP rules to iptables/ip6tables `INPUT` and `OUTPUT` chains
4. 规则持久化到 `/etc/iptables/rules.v4`（IPv4）和 `/etc/iptables/rules.v6`（IPv6），重启后自动恢复
   Persists rules to `/etc/iptables/rules.v4` (IPv4) and `/etc/iptables/rules.v6` (IPv6) for automatic restore on reboot

---

## 注意 / Note

封锁后，这些 CDN 所承载的网站（Cloudflare Pages、npm CDN、GitHub Assets 等）将无法访问，甚至有些时候无法使用apt更新源，~~因为源也用了cdn~~。
一些建议：可以配置代理工具（如 Xray、sing-box）进行流量分流，将本仓库封锁的cdn源做转发，其实很简单，这里贴一段我自己使用xray的tun模式代理相关流量的配置（wg内网情况下s5做出入口是安全的，其它情况不推荐s5和http等非加密协议）。

After blocking, websites hosted on these CDNs will be unreachable. Configure your own proxy tool (e.g. Xray, sing-box) to route around the blocks if needed.

### 准备 ban.dat / Prepare ban.dat

本仓库的 GitHub Actions 每天自动将 [`lists/`](lists/) 中所有 IP 段打包成 [`lists/ban.dat`](lists/ban.dat)（Xray geoip protobuf 格式，tag 为 `cdn`），直接下载即可使用：

The repository's GitHub Actions automatically build [`lists/ban.dat`](lists/ban.dat) daily from all IP lists (Xray geoip protobuf format, tag `cdn`). Download it directly:

```bash
# 下载到 Xray 资源目录 / Download to Xray asset directory
curl -fsSL https://raw.githubusercontent.com/pursork/GCP-NS/main/lists/ban.dat \
  -o /usr/local/share/xray/ban.dat
```

也可手动生成 / Or generate locally:

```bash
python3 scripts/gen-ban-dat.py   # 输出到 lists/ban.dat / outputs to lists/ban.dat
```

### Xray config.json 示例 / Example

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [
    {
      "tag": "tun-in",
      "type": "tun",
      "interface_name": "xray-tun",
      "inet4_address": "172.19.0.1/30",
      "mtu": 1500,
      "auto_route": true,
      "strict_route": false,
      "stack": "system",
      "sniff": true,
      "sniff_override_destination": false
    }
  ],
  "outbounds": [
    {
      "tag": "cdn-proxy",
      "protocol": "socks",
      "settings": {
        "servers": [
          {
            "address": "10.0.0.1",
            "port": 1080
          }
        ]
      }
    },
    {
      "tag": "direct",
      "protocol": "freedom"
    }
  ],
  "routing": {
    "domainStrategy": "IPIfNonMatch",
    "rules": [
      {
        "type": "field",
        "ip": ["ext:ban.dat:cdn"],
        "outboundTag": "cdn-proxy"
      },
      {
        "type": "field",
        "ip": ["0.0.0.0/0", "::/0"],
        "outboundTag": "direct"
      }
    ]
  }
}
```

> **说明 / Notes**
> - `10.0.0.1:1080` 替换为 WireGuard 对端内网地址和实际 SOCKS5 端口。
>   Replace `10.0.0.1:1080` with your WireGuard peer's LAN address and SOCKS5 port.
> - `ban.dat` 默认放在 Xray 的资源目录（`/usr/local/share/xray/`），也可通过环境变量 `XRAY_LOCATION_ASSET` 指定自定义路径。
>   Place `ban.dat` in Xray's asset directory (`/usr/local/share/xray/`) or set `XRAY_LOCATION_ASSET` to a custom path.
> - `auto_route: true` 让 Xray 自动接管全局流量，再由路由规则将 CDN IP 导向代理、其余直连。
>   `auto_route: true` lets Xray capture all traffic; routing rules then send CDN IPs to the proxy and everything else direct.

---

## Star History

[![Star History Chart](https://api.star-history.com/svg?repos=pursork/GCP-NS&type=Date)](https://star-history.com/#pursork/GCP-NS&Date)
