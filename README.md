# 猫爪 JS 源自维护镜像

本仓库托管一份自包含的猫爪 JS 整包（`index.js` + `index.js.md5`），并自动验证多个备用端点状态。
把下面订阅地址填入 MiraPlay / 魔力云播 / 猫爪即可；主包失效时可以从下表的可用端点手动替换。

订阅地址（填这个）：

```text
https://raw.githubusercontent.com/<你的用户名>/wexfnw11-mirror/main/index.js.md5
```

- 最近验证：2026-12-24 08:57:01（北京时间）
- 最近验证到的可用端点：`作者主线` · https://9280.kstore.vip/cat/index.js.md5（仅作备用参考，不自动替换主包）
- 验证层级：①地址可达（失败间隔重试一次）②内容是真 JS 并计算 MD5 ③仅在 Actions 内 `node --check` 解析，不实跑不可信 JS。

## 端点状态

| 状态 | 端点 | JS 大小 | 实算 MD5 | 声明 MD5 一致 | 说明 |
|---|---|---:|---|---|---|
| 地址活 · JS有效（未实跑） | 作者主线 | 13.4 KB | `e91c410b471e34ed52604bb5bc2b458d` | 是 | JS 特征校验通过 |
| 地址活 · JS有效（未实跑） | 备用镜像 Darklessing/niuer | 6.36 MB | `8a8f9f95f29e4b55ecb8f89cdaef129c` | 是 | JS 特征校验通过 |
| 未确认（连不上或被拦截） | 备用直连 Darklessing/niuer | - | `-` | 否 | URLError: <urlopen error Tunnel connection failed: 502 Bad Gateway>；URLError: <urlopen error _ssl.c:1015: The handshake operation timed out> |
| 未确认（连不上或被拦截） | 备用镜像 git8477/wexfnw | - | `-` | 否 | URLError: <urlopen error _ssl.c:1015: The handshake operation timed out>；URLError: <urlopen error _ssl.c:1015: The handshake operation timed out> |

## 自维护方式

- 当前为自包含模式（`self_hosted: true`）：Actions 每 12 小时只验证端点并刷新本页，不会覆盖你维护的 `index.js`。
- 在 `sources.json` 里增删端点、或把 `self_hosted` 改为 `false` 并设 `AUTO_SYNC=true` 可启用自动同步。
- 手动改 `index.js` 后，运行 `powershell -ExecutionPolicy Bypass -File .\scripts\rehash.ps1` 重算 `index.js.md5` 再提交。
- 验证报告见 `status.json`。只添加你信任的源。
