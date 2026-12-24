# CatVod / CatPawOpen 源镜像与自维护仓库

本仓库保存一套完整的 CatVod / CatPawOpen（MiraPlay、魔力云播、猫爪等客户端通用）Node 源，可直接作为订阅使用，也可在原站失效后自行维护。

## 文件说明

| 文件 | 作用 |
|---|---|
| `index.js` | 插件本体，打包后的 Node.js CommonJS 程序，导出 `start(config)` / `stop()` |
| `index.js.md5` | `index.js` 的 32 位 MD5，客户端的订阅入口与完整性校验 |
| `index.config.js` | 可选配置模块，由宿主 `require` 后传给 `start(config)` |
| `index.config.js.md5` | `index.config.js` 的 32 位 MD5 |
| `scripts/rehash.ps1` | 修改 JS 后重算两个 `.md5` 文件 |
| `.github/workflows/sync.yml` | 可选的每日上游同步（默认关闭） |

**关键约定**：`.md5` 内容只有 32 位小写十六进制，不带文件名。客户端按订阅 URL 的 Path 推导同目录的 `index.js` 和 `index.config.js`，所以四个文件必须同目录同名，不能只放 `.md5`。

## 订阅地址

把 `<你的用户名>` 和 `<仓库名>` 替换后，填入 MiraPlay / 魔力云播 / 猫爪的「添加源」：

```
https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/index.js.md5
```

国内直连 `raw.githubusercontent.com` 不稳定时，可套 CDN 加速，例如：

```
https://ghfast.top/https://raw.githubusercontent.com/<你的用户名>/<仓库名>/main/index.js.md5
```

仓库需为 Public，或客户端自带能访问私有仓库的凭据。

## 自己维护

1. 修改 `index.js`（或 `index.config.js`）。
2. 重算校验值：

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\rehash.ps1
   ```

3. 提交推送。客户端点「检查更新」时会先拉 32 字节的 `.md5`，有变化才下载新的 `index.js` 并校验。

**不要只改 `index.js` 不更新 `.md5`**，否则客户端校验不通过，会丢弃新版本。

## 自动同步上游（可选）

`.github/workflows/sync.yml` 默认 `SYNC_ENABLED: 'false'`，避免自动同步把你的手工修改覆盖掉。

如需自动跟随上游更新，把 `SYNC_ENABLED` 改为 `'true'`，并按需修改 `UPSTREAM_BASE`。工作流会先校验上游 `.md5` 格式、下载四个文件、逐一比对 MD5，全部通过才覆盖提交；任一步失败则保留现有文件不动。

## 安全提醒

- `index.config.js` 可能包含网盘 token / cookie，建议不要公开填写真实凭证的该文件；网络订阅时客户端通常只拉代码，个人配置由用户在本地填写。
- 本仓库保存的是第三方打包源码快照，仅作个人备份与自维护用途；公开分发前请自行确认授权与合规风险，建议优先设为私有仓库。
