import { useMemo, useState } from 'react';
import {
  ArrowUpRight,
  Bookmark,
  BookmarkCheck,
  Calendar,
  Search,
  Volume2,
  VolumeX,
} from 'lucide-react';
import type {
  ArchiveIndex,
  ChannelRadarItem,
  PlatformTarget,
  ProductCategory,
  TrendProduct,
  TrendsPayload,
} from '../types';
import {
  PLATFORM_LABELS,
  canSpeakChinese,
  isSafeHttpUrl,
  speakChinese,
  stopSpeaking,
} from '../utils/helpers';
import { CustomSelect } from './CustomSelect';
import { InfoTip } from './InfoTip';

const DEFAULT_SELECTION_METHOD = {
  title: '选品推荐分怎么算',
  summary: '满分 100 分，按 5 项公开信号并结合 1688 实时抽样与类目轮换综合评估，优先展示轻巧、好赚钱、踩对节令的款：',
  factors: [
    '需求热度 25 分',
    '货源空间 20 分',
    '定价倍率 25 分',
    '轻小好发 15 分',
    '节令节奏 15 分',
  ],
};

interface TrendsTabProps {
  data: TrendsPayload;
  basketIds: Set<string>;
  archiveIndex: ArchiveIndex | null;
  selectedDate: string;
  isViewingArchive: boolean;
  archiveLoading: boolean;
  onSelectDate: (date: string) => void;
  onSelectProduct: (product: TrendProduct) => void;
  onToggleBasket: (product: TrendProduct) => void;
}

type CategoryFilter = 'all' | ProductCategory;
type PlatformFilter = 'all' | 'xiaohongshu' | 'shopee';

const PLATFORM_OPTIONS: Array<{ value: PlatformFilter; label: string; hint?: string }> = [
  { value: 'all', label: '全部平台', hint: '小红书与虾皮一起看' },
  { value: 'xiaohongshu', label: '适合小红书', hint: '国内图文种草好卖' },
  { value: 'shopee', label: '适合虾皮跨境', hint: '轻巧纯普货，适合东南亚与台湾' },
];

const DEFAULT_RADAR: ChannelRadarItem[] = [
  {
    id: 'radar-domestic-ec',
    region: 'domestic' as const,
    sourceName: '国内电商与短视频平台 · 淘宝 / 抖音 / 义乌购',
    categoryLabel: '冬至保暖与厨房省心小物升温',
    summary: '降温叠加年终大扫除，门缝挡风条、窄缝锅盖垫、透明冰箱沥水盒与护膝搜索量连续走高，均为轻巧低退货刚需。',
    hotKeywords: ['窄缝锅盖收纳垫', '冰箱沥水保鲜盒', '羊羔绒护膝', '2027羊年窗花'],
  },
  {
    id: 'radar-domestic-forum',
    region: 'domestic' as const,
    sourceName: '国内生活社区 · 豆瓣好物 / 少数派 / B站',
    categoryLabel: '年末仪式感与桌面治愈小物热议',
    summary: '年轻群体在年底集中挑选 20 到 40 元的平价交换礼物，2027 羊年撕撕乐日历、毛绒福袋挂件与丝绒发饰讨论度居前。',
    hotKeywords: ['2027羊年手撕日历', '毛绒福袋包挂', '丝绒珍珠抓夹', '手提奶茶收纳袋'],
  },
  {
    id: 'radar-global-reddit',
    region: 'global' as const,
    sourceName: '海外论坛社区 · Reddit 耐用好物与虾皮购物板块',
    categoryLabel: '耐用厨房工具与省时清洁小物持续复购',
    summary: 'Reddit 居家与 Shopee 买家板块近期高频推荐易清洗、耐用的厨房小工具，如旋转削皮器、空气炸锅硅胶烤盘，好评率极高。',
    hotKeywords: ['厨房旋转削皮器', '空气炸锅硅胶碗', '缝隙清洁小工具', '防油收纳垫'],
  },
  {
    id: 'radar-global-x',
    region: 'global' as const,
    sourceName: '海外社媒与热搜 · X 趋势 / 新马台搜索风向',
    categoryLabel: '东南亚华人圈提前开启农历羊年上新测款',
    summary: '马来西亚、新加坡与中国台湾地区已开始搜索 2027 农历新年装饰与烫金红包封，同时美妆气垫粉扑与空气刘海卷发筒稳居日常轻小件热销榜。',
    hotKeywords: ['2027羊年烫金红包', '静电免胶窗花', '亲水气垫粉扑', '空气刘海卷发筒'],
  },
];

export function TrendsTab({
  data,
  basketIds,
  archiveIndex,
  selectedDate,
  isViewingArchive,
  archiveLoading,
  onSelectDate,
  onSelectProduct,
  onToggleBasket,
}: TrendsTabProps) {
  const [category, setCategory] = useState<CategoryFilter>('all');
  const [platform, setPlatform] = useState<PlatformFilter>('all');
  const [query, setQuery] = useState('');
  const [speaking, setSpeaking] = useState(false);

  const radarItems = data.radarHighlights && data.radarHighlights.length > 0 ? data.radarHighlights : DEFAULT_RADAR;

  const archiveOptions = useMemo(() => {
    if (!archiveIndex || archiveIndex.entries.length === 0) return [];
    return archiveIndex.entries.map((entry) => {
      const tag = entry.date === archiveIndex.latestDate ? '今日' : '往期';
      return {
        value: entry.date,
        label: `${entry.date}（${tag} · ${entry.productCount}款）`,
        hint: entry.seasonTheme,
      };
    });
  }, [archiveIndex]);

  const methodInfo = useMemo(() => {
    const raw = data.selectionMethod;
    if (raw && typeof raw === 'object' && Array.isArray(raw.factors)) {
      return raw;
    }
    if (typeof raw === 'string' && raw.trim()) {
      if (raw.includes('五维100分制')) {
        return DEFAULT_SELECTION_METHOD;
      }
      return {
        title: DEFAULT_SELECTION_METHOD.title,
        summary: raw.trim(),
        factors: [] as string[],
      };
    }
    return DEFAULT_SELECTION_METHOD;
  }, [data.selectionMethod]);
  const seasonPeaks = data.activeSeasonPeaks ?? [];

  const filteredProducts = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.products
      .filter((item) => {
        if (category !== 'all' && item.category !== category) return false;
        if (platform !== 'all') {
          const matchPlatform =
            item.platform === 'both' || item.platform === (platform as PlatformTarget);
          if (!matchPlatform) return false;
        }
        if (q) {
          const hay = [
            item.name,
            item.subCategory,
            item.reason,
            item.hitAngle ?? '',
            ...item.sourceChannels,
            ...item.sourcingKeywords,
          ]
            .join(' ')
            .toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => (b.selectionScore ?? b.heatScore) - (a.selectionScore ?? a.heatScore));
  }, [data.products, category, platform, query]);

  const handleToggleSpeakDigest = () => {
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    const topThree = [...data.products]
      .sort((a, b) => (b.selectionScore ?? b.heatScore) - (a.selectionScore ?? a.heatScore))
      .slice(0, 3)
      .map((p, idx) => `第${idx + 1}款，${p.name}，推荐${p.selectionScore ?? p.heatScore}分，建议卖${p.suggestedPrice}元。`)
      .join('');
    const ok = speakChinese(
      `好货风向标今日导读。${data.seasonTheme}。${data.dailyDigest}今天最值得先看的三款货是：${topThree}`,
      () => setSpeaking(false),
    );
    if (ok) setSpeaking(true);
  };

  return (
    <div>
      <section className="page-masthead">
        <div className="masthead-copy">
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            {isViewingArchive ? '往期选品存档' : '今日选品早晚报'}
          </h1>
          <p className="page-subtitle">
            {data.seasonTheme} · 精选 {data.products.length} 款轻巧好卖的当季代发好货。
          </p>
        </div>
        <div className="masthead-meta tabular">
          {archiveOptions.length > 0 && (
            <CustomSelect
              variant="pill"
              align="end"
              ariaLabel="切换选品日期期数"
              className="archive-select"
              leadingIcon={<Calendar size={14} strokeWidth={2} />}
              value={selectedDate || archiveOptions[0].value}
              options={archiveOptions}
              onChange={onSelectDate}
            />
          )}
          <span className="masthead-updated">
            {archiveLoading ? '正在读取往期存档...' : `更新于 ${data.updatedAt}`}
          </span>
        </div>
      </section>

      <section className="briefing-bar" aria-label="今日选品导读">
        {isViewingArchive && archiveIndex && (
          <div className="archive-notice" role="status">
            <span>当前正在查看 {selectedDate} 历史选品存档</span>
            <button
              type="button"
              className="archive-return-btn"
              onClick={() => onSelectDate(archiveIndex.latestDate)}
            >
              回到今日最新
            </button>
          </div>
        )}
        <div className="briefing-top">
          <h2 className="briefing-title">
            {isViewingArchive ? `${selectedDate} 选品导读` : '今天先看这几件事'}
          </h2>
          {canSpeakChinese() && (
            <button
              type="button"
              className="utility-btn"
              onClick={handleToggleSpeakDigest}
              aria-pressed={speaking}
            >
              {speaking ? <VolumeX size={18} aria-hidden="true" /> : <Volume2 size={18} aria-hidden="true" />}
              {speaking ? '停止朗读' : '朗读今日要点'}
            </button>
          )}
        </div>
        <p className="briefing-text">{data.dailyDigest}</p>
      </section>

      <search aria-label="筛选今日选品">
        <div className="filter-bar">
          <div className="segmented-control" role="radiogroup" aria-label="按商品类目筛选">
            {(
              [
                ['all', `全部 (${data.products.length})`],
                ['home', '家居厨卫'],
                ['xiaohongshu', '小红书好物'],
                ['shopee', '虾皮轻小件'],
              ] as const
            ).map(([val, label]) => (
              <label key={val} className="segmented-option">
                <input
                  type="radio"
                  name="category-filter"
                  value={val}
                  checked={category === val}
                  onChange={() => setCategory(val)}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <div className="filter-right">
            <CustomSelect
              variant="pill"
              align="end"
              ariaLabel="按适合平台筛选"
              className="filter-select"
              value={platform}
              options={PLATFORM_OPTIONS}
              onChange={setPlatform}
            />

            <div className="search-input-wrap">
              <Search size={15} strokeWidth={2.1} className="search-icon" aria-hidden="true" />
              <label htmlFor="trend-search" className="visually-hidden">
                搜索商品名称或关键词
              </label>
              <input
                id="trend-search"
                type="search"
                className="search-input"
                placeholder="搜商品或关键词"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
              />
            </div>
          </div>
        </div>
      </search>

      <div className="season-peaks-bar" aria-label="近期上新测款窗口与推荐分说明">
        {seasonPeaks.length > 0 && (
          <div className="season-peaks-list">
            <span className="season-peaks-label">近期上新测款窗口：</span>
            {seasonPeaks.map((peak) => (
              <span
                key={`${peak.name}-${peak.daysUntil}`}
                className="season-peak-pill tabular"
                title={peak.phase ? `${peak.name} · ${peak.phase}` : peak.name}
              >
                {peak.name} · {peak.daysUntil}天
              </span>
            ))}
          </div>
        )}
        <div className="season-method-trigger">
          <span className="season-method-label">默认按推荐分排序</span>
          <InfoTip
            title={methodInfo.title}
            content={methodInfo.summary}
            example={methodInfo.factors.length > 0 ? methodInfo.factors.join(' · ') : undefined}
            align="end"
            className="season-method-tip"
          />
        </div>
      </div>

      {filteredProducts.length === 0 ? (
        <div className="panel-surface">
          <h2 className="section-heading">当前条件下没有找到商品</h2>
          <p className="section-desc">
            清空搜索词或切回“全部”即可浏览今天为您挑好的 {data.products.length} 款当季选品。
          </p>
          <button
            type="button"
            className="btn-dark"
            onClick={() => {
              setCategory('all');
              setPlatform('all');
              setQuery('');
            }}
          >
            查看全部商品
          </button>
        </div>
      ) : (
        <ul className="product-grid" role="list">
          {filteredProducts.map((item) => {
            const isSaved = basketIds.has(item.id);
            return (
              <li key={item.id} className="product-card-wrap">
                <article className="product-card">
                  <div
                    className="card-photo-frame"
                    onClick={() => onSelectProduct(item)}
                    role="presentation"
                  >
                    <img
                      src={item.image}
                      alt={item.name}
                      className="card-photo"
                      width={800}
                      height={800}
                      loading="lazy"
                    />
                  </div>

                  <div className="card-body">
                    <div className="card-meta-row">
                      <p className="card-meta-line tabular">
                        <span>{item.subCategory}</span>
                        {' · '}
                        <span>{PLATFORM_LABELS[item.platform]}</span>
                        {' · '}
                        <span className="heat-strong">
                          推荐 {item.selectionScore ?? item.heatScore} 分
                        </span>
                      </p>
                      {item.hitAngle && <span className="card-hit-angle">{item.hitAngle}</span>}
                    </div>

                    <h3 className="card-title">{item.name}</h3>

                    <p className="card-summary">{item.reason}</p>

                    <div className="card-price-strip tabular">
                      <span className="price-cost">
                        进价 <strong>¥{item.costMin}–{item.costMax}</strong>
                      </span>
                      <span className="price-profit">
                        毛利约 ¥{item.profitMin}–{item.profitMax}
                      </span>
                    </div>

                    <div className="card-actions">
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => onSelectProduct(item)}
                        aria-label={`查看 ${item.name} 的货源与文案详情`}
                      >
                        看详情与文案
                      </button>
                      <button
                        type="button"
                        className={`btn-text-action ${isSaved ? 'is-saved' : ''}`}
                        onClick={() => onToggleBasket(item)}
                        aria-pressed={isSaved}
                        aria-label={isSaved ? `将 ${item.name} 移出选品篮` : `将 ${item.name} 加入选品篮`}
                      >
                        {isSaved ? (
                          <BookmarkCheck size={19} aria-hidden="true" />
                        ) : (
                          <Bookmark size={19} aria-hidden="true" />
                        )}
                        {isSaved ? '已收藏' : '收藏'}
                      </button>
                    </div>
                  </div>
                </article>
              </li>
            );
          })}
        </ul>
      )}

      <section className="section-block">
        <h2 className="section-heading">海内外消费风向摘要</h2>
        <p className="section-desc">
          每天综合国内主流平台社区与海外 Reddit、X 及东南亚热搜，已帮您滤掉无关娱乐八卦，只留下真正能卖货的消费动向。
        </p>

        <ul className="radar-grid" role="list">
          {radarItems.map((radar) => {
            const validLinks = (radar.sourceLinks ?? []).filter((l) => isSafeHttpUrl(l.url));
            return (
              <li key={radar.id} className="radar-card">
                <p className="radar-source">{radar.sourceName}</p>
                <h3 className="radar-title">{radar.categoryLabel}</h3>
                <p className="briefing-text">{radar.summary}</p>
                <div className="radar-footer">
                  <p className="radar-keywords">近期热议：{radar.hotKeywords.join('、')}</p>
                  {validLinks.length > 0 && (
                    <p className="source-links-row">
                      <span className="source-links-prefix">来源：</span>
                      {validLinks.map((link, idx) => (
                        <span key={`${link.url}-${idx}`} className="source-link-item">
                          {idx > 0 && (
                            <span className="source-link-dot" aria-hidden="true">
                              ·
                            </span>
                          )}
                          <a
                            href={link.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="source-inline-link"
                          >
                            {link.label}
                            <ArrowUpRight size={13} strokeWidth={2.2} aria-hidden="true" />
                          </a>
                        </span>
                      ))}
                    </p>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
