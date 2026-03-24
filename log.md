# gcp-free 真机测试日志

- 测试目标: `68.183.68.166`（fr）
- 测试时间: 2026-03-24 Asia/Shanghai
- 本轮目的: 验证 `gcp-free-main` 的安装、状态查看、封锁生效、更新、卸载与恢复。

## 测试流程
1. 基线检查：系统、iptables/ipset、现有服务与 SSH 连通性。
2. 预演安装：先只读理解脚本，再在真机执行安装。
3. 安装后验证：`status`、ipset 集合、iptables 链、持久化文件。
4. 连通性验证：非 CDN 站点可达，Cloudflare/Fastly/Akamai 代表站点受阻。
5. 更新验证：`update` 可重跑且规则保持一致。
6. 卸载验证：规则、集合、持久化残留是否清理干净。
7. 风险记录：SSH 是否受影响、已有代理/站点是否异常。

## 记录

### T0 基线检查
- 目标: `68.183.68.166:33221`
- 连接方式: `~/.ssh/pursork` + 临时 `known_hosts`
- 结果: 通过
- 关键状态:
  - Debian 13 (trixie)
  - SSH 监听 `33221`
  - 现有服务已运行: `nginx` / `xray` / `sockd`
  - 当前 `www.google.com` 与 `www.cloudflare.com` 均可达
  - 当前 `iptables-save` 42 行, `ip6tables-save` 39 行
- 备注: 目标机不是空白环境，后续需要额外验证现有代理服务未被误伤。

### T1 安装与初次验证
- 执行: 远端本地快照 `/root/gcp-free-20260324-1/install.sh`
- 结果: 部分通过，发现缺陷
- 通过项:
  - `/usr/local/sbin/cdn_ip_ban.sh` 与 `cdn-ip-ban` 链接已安装
  - `cloudflare` 已加载 15 条 IPv4，并挂载 INPUT/OUTPUT
  - `akamai` 已加载 10724 条 IPv4，并挂载 INPUT/OUTPUT
  - `www.cloudflare.com` 与 `www.akamai.com` 访问超时，封锁生效
  - `www.google.com` 仍可访问
  - 新开 SSH 连接仍正常
  - 现有 `ssh/nginx/xray/danted/tailscaled` 仍为 active
- 发现:
  - 安装依赖时 `apt` 自动移除了 `ufw`
  - `fastly` 最终为 0 条且未挂载 hook，`www.fastly.com` 仍可访问
- 初步判断:
  - `cloudflare`/`akamai` 主路径有效
  - `fastly` 路径存在真实缺陷，当前默认安装并未完成 README 宣称的三家全封锁

### T2 update 验证
- 执行: `cdn-ip-ban update`
- 结果: 部分通过，发现缺陷
- 现象:
  - `cloudflare` 更新失败，提示 IPv4 下载失败
  - `fastly` 仍然是 0 条且未挂载
  - `akamai` 更新成功
  - 更新后原有 `cloudflare` 封锁仍保留，`www.cloudflare.com` 继续超时
  - `www.fastly.com` 仍可正常访问
- 初步判断:
  - `update` 在已封锁 Cloudflare 的情况下，无法自行刷新 Cloudflare 官方列表
  - 默认的 repo 列表路径也未成功命中，因此 update 路径并不稳健

### T3 uninstall 与恢复验证
- 执行: `cdn-ip-ban uninstall`
- 结果: 通过
- 验证:
  - `INPUT/OUTPUT` 中的 `*_BLOCK` hook 已移除
  - `/etc/cdn_blocked_ips` 已移除
  - `www.cloudflare.com` / `www.fastly.com` / `www.akamai.com` 再次可访问
  - 新开 SSH 连接正常
  - `ssh/nginx/xray/danted/tailscaled` 仍为 active
- 残留:
  - `/usr/local/sbin/cdn_ip_ban.sh` 与 `/usr/local/bin/cdn-ip-ban` 仍保留
  - `/etc/iptables/rules.v4` / `rules.v6` / `ipset.rules` 被重写并保留
  - 安装阶段新增的依赖包仍在，且 `ufw` 已被 apt 自动移除

### T4 根因补充检查
- `REPO_RAW=https://raw.githubusercontent.com/pursork/GCP-NS/main/lists`
- 现场验证该路径返回 `404`
- 影响:
  - 安装与 update 均不会命中仓库内维护的 lists
  - `cloudflare` 更新时会因本机已封 Cloudflare 而无法访问官方源
  - `fastly` 路径退回官方源后仍得到 0 条，需要进一步检查 JSON 解析/回退逻辑

## 本轮结论
- 脚本主功能部分有效：`cloudflare` 与 `akamai` 可成功封锁，且卸载恢复正常。
- 存在明确缺陷，当前不建议直接部署到生产:
  1. `REPO_RAW` 指向的仓库列表 URL 返回 404。
  2. 默认安装未能封锁 `fastly`，`www.fastly.com` 始终可访问。
  3. `update` 在已封锁 Cloudflare 后无法刷新 Cloudflare 官方列表。
  4. 安装依赖会导致 `ufw` 被 apt 自动移除，副作用较大。
  5. `uninstall` 只移除规则，不清理安装的脚本和新增依赖。

