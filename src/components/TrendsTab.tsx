import { useMemo, useState } from 'react';
import { Bookmark, BookmarkCheck, Search, Volume2, VolumeX } from 'lucide-react';
import type { PlatformTarget, ProductCategory, TrendProduct, TrendsPayload } from '../types';
import {
  PLATFORM_LABELS,
  STAGE_LABELS,
  canSpeakChinese,
  speakChinese,
  stopSpeaking,
} from '../utils/helpers';
import { ProductArtwork } from './ProductArtwork';

interface TrendsTabProps {
  data: TrendsPayload;
  basketIds: Set<string>;
  onSelectProduct: (product: TrendProduct) => void;
  onToggleBasket: (product: TrendProduct) => void;
}

type CategoryFilter = 'all' | ProductCategory;
type PlatformFilter = 'all' | 'xiaohongshu' | 'shopee';

export function TrendsTab({
  data,
  basketIds,
  onSelectProduct,
  onToggleBasket,
}: TrendsTabProps) {
  const [category, setCategory] = useState<CategoryFilter>('all');
  const [platform, setPlatform] = useState<PlatformFilter>('all');
  const [query, setQuery] = useState('');
  const [speaking, setSpeaking] = useState(false);

  const filteredProducts = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.products.filter((item) => {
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
          ...item.sourceChannels,
          ...item.sourcingKeywords,
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [data.products, category, platform, query]);

  const handleToggleSpeakDigest = () => {
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    const topThree = data.products
      .slice(0, 3)
      .map((p, idx) => `第${idx + 1}款，${p.name}，建议售价${p.suggestedPrice}元。`)
      .join('');
    const ok = speakChinese(
      `好货风向标今日导读。${data.seasonTheme}。${data.dailyDigest}今天热度最高的三款货是：${topThree}`,
      () => setSpeaking(false),
    );
    if (ok) setSpeaking(true);
  };

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            今日选品早晚报
          </h1>
          <p className="page-subtitle">
            {data.seasonTheme}，已为您筛出 {data.products.length} 款新手好上手、支持一件代发的当季热卖品。
          </p>
        </div>
        <div className="masthead-meta tabular">
          <strong>更新于 {data.updatedAt}</strong>
          <span>每日 19:00 本机自动采集同步</span>
        </div>
      </section>

      <section className="digest-strip" aria-label="今日选品导读">
        <div className="digest-top">
          <h2 className="digest-heading">今天先看这几件事</h2>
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
        <p className="digest-text">{data.dailyDigest}</p>
        <div className="channel-strip">
          <span>
            <strong>已接入国内热源：</strong>
            {data.channels.map((c) => c.channel).join('、')}
          </span>
          <span>
            <strong>分析整理：</strong>
            本机智能选品助手（每日定时更新）
          </span>
        </div>
      </section>

      <search aria-label="筛选今日选品">
        <div className="filter-bar">
          <div className="segmented-control" role="radiogroup" aria-label="按商品类目筛选">
            {(
              [
                ['all', `全部好货 (${data.products.length})`],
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
            <label htmlFor="platform-filter" className="visually-hidden">
              按适合开店平台筛选
            </label>
            <select
              id="platform-filter"
              className="native-select"
              value={platform}
              onChange={(e) => setPlatform(e.target.value as PlatformFilter)}
            >
              <option value="all">全部平台</option>
              <option value="xiaohongshu">适合小红书开店</option>
              <option value="shopee">适合虾皮东南亚</option>
            </select>

            <div className="search-input-wrap">
              <Search size={18} className="search-icon" aria-hidden="true" />
              <label htmlFor="trend-search" className="visually-hidden">
                搜索商品名称或关键词
              </label>
              <input
                id="trend-search"
                type="search"
                className="search-input"
                placeholder="搜商品，如 羊年、收纳"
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

      {filteredProducts.length === 0 ? (
        <div className="panel-surface">
          <h2 className="section-heading">当前条件下没有找到商品</h2>
          <p className="section-desc">
            试试清空搜索框，或切换回“全部好货”查看今天为您整理的 {data.products.length} 款当季选品。
          </p>
          <button
            type="button"
            className="btn-pine"
            onClick={() => {
              setCategory('all');
              setPlatform('all');
              setQuery('');
            }}
          >
            恢复查看全部商品
          </button>
        </div>
      ) : (
        <ul className="product-grid" role="list">
          {filteredProducts.map((item) => {
            const isSaved = basketIds.has(item.id);
            return (
              <li key={item.id} className="product-card-wrap">
                <article className="product-card">
                  <div className="card-header">
                    <ProductArtwork kind={item.illustration} className="card-artwork" />
                    <div>
                      <h3 className="card-title">{item.name}</h3>
                      <p className="card-meta-line tabular">
                        <span>{item.subCategory}</span>
                        {' · '}
                        <span>{PLATFORM_LABELS[item.platform]}</span>
                        <br />
                        <span className="heat-strong">热度 {item.heatScore}</span>
                        {' · '}
                        <span>{STAGE_LABELS[item.trendStage]}</span>
                        {' · '}
                        <span>{item.sourceChannels.slice(0, 2).join(' / ')}</span>
                      </p>
                    </div>
                  </div>

                  <p className="card-reason">{item.reason}</p>

                  <dl className="card-metrics tabular">
                    <div className="metric-cell">
                      <dt>1688 进价</dt>
                      <dd>
                        ¥{item.costMin}–{item.costMax}
                      </dd>
                    </div>
                    <div className="metric-cell">
                      <dt>建议售价</dt>
                      <dd>¥{item.suggestedPrice}</dd>
                    </div>
                    <div className="metric-cell">
                      <dt>预估毛利</dt>
                      <dd className="profit-val">
                        ¥{item.profitMin}–{item.profitMax}
                      </dd>
                    </div>
                  </dl>

                  <p className="card-pitfall">
                    <strong>新手提醒：</strong>
                    {item.pitfallTip}
                  </p>

                  <div className="card-actions">
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => onSelectProduct(item)}
                      aria-label={`查看 ${item.name} 的货源与文案详情`}
                    >
                      看货源与文案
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
                      {isSaved ? '已在选品篮' : '放进选品篮'}
                    </button>
                  </div>
                </article>
              </li>
            );
          })}
        </ul>
      )}

      <section className="section-block">
        <h2 className="section-heading">国内各大渠道实时热词快照</h2>
        <p className="section-desc">
          每天晚上 7 点，电脑会自动从淘宝、抖音、百度、头条、B站等国内公开渠道拉取当天热门词，再结合应季消费规律为您整理上面的选品清单。
        </p>
        <div className="channel-table-wrap">
          <table className="data-table">
            <caption>最近一次采集时间：{data.updatedAt}（北京时间）</caption>
            <thead>
              <tr>
                <th scope="col">国内渠道</th>
                <th scope="col">主要捕捉信号</th>
                <th scope="col">当日抓取热词示例</th>
              </tr>
            </thead>
            <tbody>
              {data.channels.map((ch) => (
                <tr key={ch.channel}>
                  <th scope="row">{ch.channel}</th>
                  <td>{ch.focus}</td>
                  <td>{ch.keywords.slice(0, 6).join('、')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
