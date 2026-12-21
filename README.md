# 好货风向标 · 轻简选品与开店运营工作台

面向零基础新手与独立店主，提供「小红书 + 虾皮（Shopee 东南亚及中国台湾站）」电商全链路一站式工作台：

- **今日选品早晚报（10 大海内外渠道 + 实时汇率）**：每晚 19:00 自动采集国内 6 大公开渠道（淘宝买家热搜、抖音热榜、百度民生热搜、今日头条热榜、B站热搜、国内社区论坛：少数派 / V2EX / 豆瓣好物）与海外 4 大渠道（Reddit 好物与东南亚购物社区、X 马来西亚 / 新加坡 / 全球热搜、东南亚与中国台湾 Google Trends、Product Hunt），并同步实时 CNY 汇率，经由本机 **Gemini Helium (XHigh)** 整理为 15 款轻巧好发的选品清单与 2×2 海内外消费风向摘要。
- **15 款本地实拍商品图及每日自动配图**：商品图统一落地为 `public/images/products/*.jpg` 本地静态资源，刷新流水线自动调用 `scripts/fetch_product_images.py` 校验并补齐缺失图片，弱网或国内直连环境同样加载清晰稳定。
- **找货算账工作台（2026 年最新小红书与虾皮 5 站点精准算账）**：按 2026 年最新费率标准核算小红书个人店（2%–5% 类目技术服务费、运费宝、退货损耗与 2 件组合装对比）及虾皮跨境 5 站点（中国台湾 TW、马来西亚 MY、新加坡 SG、菲律宾 PH、泰国 TH）佣金、交易手续费、技术支持费、提现费与 SLS 国际段运费藏价，并结合实时汇率输出当地货币建议标价；内置 1688 / 义乌购 / 小红书直达搜货与 4 句工厂问价模板。
- **一键写文案、违禁词体检与双语客服话术**：提供多风格小红书种草笔记模板与实时违禁词体检（内置 18 个高频极限词/医疗承诺词检测与温和替换建议）；虾皮英文/繁体台湾标题、卖点及高频客服话术均配齐中文对照，跨语言沟通更省心。
- **开店学堂与官方免费资源日更**：每日 3 分钟实操微课（随每日刷新自动更新、支持中文语音朗读），严选 10 个官方免费公众号与学习网站（小红书商家助手、电商学习薯、小红书千帆、Shopee跨境电商、Shopee卖家学习中心、Shopee官方定价模拟器、1688商学院、义乌购、国家反诈中心、全国12315平台），并内置小红书 7 步开店、虾皮跨境 7 步实操、18 词通俗词典、6 条防骗红线与每日打卡。
- **清爽易用体验**：纯中文界面、顶部一键「大字模式」、电脑单行导航 + 手机底部四栏导航；选品篮清单、笔记与学习进度自动保存在本机，并支持一键复制清单发微信沟通备份。

---

## 本机一键刷新与定时同步

### 手动立即刷新一次（采集 10 大渠道、调用 Helium XHigh、补齐实拍图并推送）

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

## 国内直连访问加速（1 分钟配置）

本仓库已自动配置 GitHub Pages（每次 `git push` 自动上线）。如果当前网络直接打开 `*.github.io` 偶尔偏慢，推荐免费绑定以下任一高速节点（仓库已内置 `edgeone.json` 与 `public/_headers`）：

### 方案 A：腾讯云 EdgeOne Pages（国内直连稳定，免费版即够用）
1. 登录 [EdgeOne Pages 控制台](https://console.cloud.tencent.com/edgeone/pages)（或国际版 `pages.edgeone.ai`），选择「连接 Git 仓库」。
2. 授权并选中本 GitHub 仓库 `hotrack`，分支选 `main`。
3. 构建命令自动识别为 `npm run build`，输出目录 `dist`，点击部署即可获得国内高速访问地址。
4. 以后每晚 19:00 本机推送新数据到 GitHub，EdgeOne Pages 会自动同步更新。

### 方案 B：Cloudflare Pages（绑定自有国内域名）
1. 登录 Cloudflare Dashboard → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**。
2. 选择 `hotrack` 仓库，构建命令填 `npm run build`，输出目录填 `dist`。
3. 如直接访问 `*.pages.dev` 较慢，在自定义域绑定一个自有域名即可流畅直连。
