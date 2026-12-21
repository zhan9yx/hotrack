# 好货风向标 · 爸妈的轻简选品与开店工作台

面向年纪较大、不大会用电脑、零英语基础的新手父母，提供「小红书 + 虾皮（Shopee 东南亚）」电商全链路一站式工作台：

- **今日选品早晚报**：每晚 19:00 本机自动从国内 6 大公开渠道（淘宝买家热搜、抖音热榜、百度民生、今日头条、B站、腾讯新闻）采集实时热词，经由本机 **Gemini Helium (XHigh)** 整理为大白话选品清单。
- **找货算账工作台**：输入进价与卖价，一键算出小红书/虾皮实际净利润、国际段运费藏价与是否值得卖；内置 1688 / 义乌购 / 小红书直达找货和 4 句工厂问价模板。
- **一键写文案与零英语客服话术**：小红书种草笔记一键复制，虾皮英文标题、卖点与 5 条高频客服话术全部配齐中文对照，看不懂英语也能放心发。
- **爸妈开店学堂**：小红书 7 步开店、虾皮跨境 7 步实操（进度打勾自动保存、支持中文语音朗读）、18 个菜市场大白话词典、6 条防骗红线与每日 15 分钟打卡。
- **长辈友好体验**：纯中文界面、顶部一键「大字模式」、电脑单行大导航 + 手机底部大图标导航、选品篮清单可一键复制发微信和子女商量。

---

## 本机一键刷新与定时同步

### 手动立即刷新一次（调用 Helium XHigh 整理并推送）

```bash
./scripts/refresh_trends.sh
```

仅在本地测试刷新（不推送 GitHub）：

```bash
./scripts/refresh_trends.sh --no-push
```

### 定时刷新（每天北京时间 19:00）

提供两种方式，二选一即可：

1. **Antigravity 定时自动化（已预配置）**：在 Antigravity 客户端的 **Automations** 面板中启用 **`好货风向标每日19点选品刷新`**，每晚 19:00 自动以 `Gemini Helium (XHigh)` 采集并推送更新。
2. **macOS 系统原生定时任务（`launchd`）**：如希望不开 Antigravity 客户端也后台定时跑，可执行：
   ```bash
   cp scripts/com.hotrack.daily-refresh.plist ~/Library/LaunchAgents/
   launchctl load -w ~/Library/LaunchAgents/com.hotrack.daily-refresh.plist
   ```

---

## 国内免翻墙稳定访问加速（1 分钟配置）

本仓库已自动配置 GitHub Pages（每次 `git push` 自动上线）。如果家里网络直接打开 `*.github.io` 偶尔偏慢，推荐免费绑定以下任一国内高速节点（仓库已内置 `edgeone.json` 与 `public/_headers`）：

### 方案 A：腾讯云 EdgeOne Pages（国内直连最稳，免费版即够用）
1. 登录 [EdgeOne Pages 控制台](https://console.cloud.tencent.com/edgeone/pages)（或国际版 `pages.edgeone.ai`），选择「连接 Git 仓库」。
2. 授权并选中本 GitHub 仓库 `hotrack`，分支选 `main`。
3. 构建命令自动识别为 `npm run build`，输出目录 `dist`，点击部署即可获得国内高速访问地址。
4. 以后每晚 19:00 本机推送新数据到 GitHub，EdgeOne Pages 会自动在 30 秒内同步更新。

### 方案 B：Cloudflare Pages（绑定自己的国内域名）
1. 登录 Cloudflare Dashboard → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**。
2. 选择 `hotrack` 仓库，构建命令填 `npm run build`，输出目录填 `dist`。
3. 如家里访问 `*.pages.dev` 较慢，在自定义域绑定一个自己的域名即可国内流畅直连。
