import { useMemo, useState } from 'react';
import { BookmarkPlus, Copy, ExternalLink } from 'lucide-react';
import type { TrendProduct } from '../types';
import {
  calculateProfit,
  copyToClipboard,
  get1688SearchUrl,
  getXiaohongshuSearchUrl,
  getYiwugoSearchUrl,
} from '../utils/helpers';

interface SourcingTabProps {
  products: TrendProduct[];
  prefillProduct: TrendProduct | null;
  onSaveCalculatedToBasket: (product: TrendProduct, costPrice: number, sellPrice: number) => void;
  onNotify: (msg: string) => void;
}

const FACTORY_CHAT_SCRIPTS = [
  {
    label: '问是否支持一件代发与实拍图',
    text: '老板您好！我是小红书和虾皮新手小店，想推您家这款货。请问支持一件代发吗？代发一件包快递多少钱？有干净无水印的实物图可以授权使用吗？',
  },
  {
    label: '问发货时效与缺货情况',
    text: '您好，请问这款常规颜色现货充足吗？今天拍下一般多久能发出？因为平台对发货时效管得比较严，想提前跟您确认好。',
  },
  {
    label: '先买一两件样品自己验货',
    text: '老板您好，我想先拍 1 到 2 件样品回来看看做工和实拍图，如果质量好准备当主推款长期拿货，您看样品能尽快安排发出吗？',
  },
  {
    label: '虾皮跨境问重量和是否普货',
    text: '您好，我想把这款货做到虾皮东南亚站点，请问单个带包装大约多少克？不含液体、电池和强磁对吧？发往义乌或深圳中转仓顺畅吗？',
  },
];

export function SourcingTab({
  products,
  prefillProduct,
  onSaveCalculatedToBasket,
  onNotify,
}: SourcingTabProps) {
  const initial = prefillProduct ?? products[0] ?? null;

  const [selectedId, setSelectedId] = useState<string>(initial?.id ?? '');
  const [platform, setPlatform] = useState<'xiaohongshu' | 'shopee'>(
    initial?.platform === 'shopee' ? 'shopee' : 'xiaohongshu',
  );
  const [costPrice, setCostPrice] = useState<string>(
    initial ? String(initial.costMax) : '8',
  );
  const [sellPrice, setSellPrice] = useState<string>(
    initial ? String(initial.suggestedPrice) : '26.9',
  );
  const [weightGrams, setWeightGrams] = useState<string>(
    initial ? String(initial.weightGrams) : '120',
  );
  const [domesticShipping, setDomesticShipping] = useState<string>(
    platform === 'shopee' ? '3' : '4',
  );
  const [packagingCost, setPackagingCost] = useState<string>('1');
  const [promoRate, setPromoRate] = useState<string>('5');

  const [sourcingQuery, setSourcingQuery] = useState<string>(
    initial?.sourcingKeywords[0] ?? '2027羊年 植绒福字 门贴 套装',
  );

  const selectedProduct = useMemo(
    () => products.find((p) => p.id === selectedId) ?? null,
    [products, selectedId],
  );

  const handleSelectProduct = (id: string) => {
    setSelectedId(id);
    const found = products.find((p) => p.id === id);
    if (!found) return;
    const nextPlatform = found.platform === 'shopee' ? 'shopee' : 'xiaohongshu';
    setPlatform(nextPlatform);
    setCostPrice(String(found.costMax));
    setSellPrice(String(found.suggestedPrice));
    setWeightGrams(String(found.weightGrams));
    setDomesticShipping(nextPlatform === 'shopee' ? '3' : '4');
    if (found.sourcingKeywords[0]) {
      setSourcingQuery(found.sourcingKeywords[0]);
    }
  };

  const handlePlatformChange = (next: 'xiaohongshu' | 'shopee') => {
    setPlatform(next);
    setDomesticShipping(next === 'shopee' ? '3' : '4');
  };

  const result = useMemo(() => {
    return calculateProfit({
      platform,
      costPrice: parseFloat(costPrice) || 0,
      sellPrice: parseFloat(sellPrice) || 0,
      weightGrams: parseFloat(weightGrams) || 100,
      domesticShipping: parseFloat(domesticShipping) || 0,
      packagingCost: parseFloat(packagingCost) || 0,
      promoRatePercent: parseFloat(promoRate) || 0,
    });
  }, [platform, costPrice, sellPrice, weightGrams, domesticShipping, packagingCost, promoRate]);

  const handleCopyText = async (text: string, label: string) => {
    const ok = await copyToClipboard(text);
    onNotify(ok ? `已复制“${label}”，直接粘贴发送即可` : '复制失败，请手动选中复制');
  };

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            找货算账工作台
          </h1>
          <p className="page-subtitle">
            上架前先把进货价、快递费和平台抽成算明白，赚多少钱一眼看清，绝不做忙活半天还亏本的买卖。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>新手建议红线</strong>
          <span>单件净赚 8 元以上、利润率超过 25% 更稳妥</span>
        </div>
      </section>

      <div className="workspace-split">
        <section className="panel-surface" aria-labelledby="calc-form-heading">
          <h2 id="calc-form-heading" className="section-heading">
            第一步：填入进价与打算卖的价格
          </h2>
          <p className="section-desc">
            可以直接从今天推荐的商品里挑一款自动填入数字，再按您自己在 1688 问到的真实报价微调。
          </p>

          <form
            className="form-stack"
            aria-labelledby="calc-form-heading"
            onSubmit={(e) => e.preventDefault()}
          >
            <div className="field-group">
              <label htmlFor="calc-product-pick">选择一款今日选品自动填数</label>
              <select
                id="calc-product-pick"
                className="native-select"
                value={selectedId}
                onChange={(e) => handleSelectProduct(e.target.value)}
              >
                <option value="">我自己手动填写数字</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}（进价约 ¥{p.costMin}–{p.costMax}）
                  </option>
                ))}
              </select>
            </div>

            <div className="field-group">
              <label>打算在哪个平台卖</label>
              <div className="segmented-control" role="radiogroup" aria-label="选择计算利润的平台">
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="calc-platform"
                    checked={platform === 'xiaohongshu'}
                    onChange={() => handlePlatformChange('xiaohongshu')}
                  />
                  <span>小红书个人店（抽成约 5%）</span>
                </label>
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="calc-platform"
                    checked={platform === 'shopee'}
                    onChange={() => handlePlatformChange('shopee')}
                  />
                  <span>虾皮跨境（抽成+藏价）</span>
                </label>
              </div>
            </div>

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-cost">进货价（元）</label>
                <span id="calc-cost-hint" className="field-hint">
                  1688 或义乌拿货单价
                </span>
                <input
                  id="calc-cost"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  aria-describedby="calc-cost-hint"
                  value={costPrice}
                  onChange={(e) => setCostPrice(e.target.value)}
                />
              </div>

              <div className="field-group">
                <label htmlFor="calc-sell">打算卖多少钱（元）</label>
                <span id="calc-sell-hint" className="field-hint">
                  虾皮可填折合人民币售价
                </span>
                <input
                  id="calc-sell"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  aria-describedby="calc-sell-hint"
                  value={sellPrice}
                  onChange={(e) => setSellPrice(e.target.value)}
                />
              </div>
            </div>

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-ship">
                  {platform === 'shopee' ? '国内寄中转仓+货代贴单（元）' : '国内包邮快递费（元）'}
                </label>
                <span id="calc-ship-hint" className="field-hint">
                  {platform === 'shopee' ? '通常货代贴单约 2.5 到 3 元' : '一件代发常见 3 到 5 元'}
                </span>
                <input
                  id="calc-ship"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  aria-describedby="calc-ship-hint"
                  value={domesticShipping}
                  onChange={(e) => setDomesticShipping(e.target.value)}
                />
              </div>

              <div className="field-group">
                <label htmlFor="calc-weight">单件大约克重（克）</label>
                <span id="calc-weight-hint" className="field-hint">
                  {platform === 'shopee' ? '用于自动估算国际段运费藏价' : '轻小件通常在 50 到 300 克'}
                </span>
                <input
                  id="calc-weight"
                  type="text"
                  inputMode="numeric"
                  className="field-input tabular"
                  aria-describedby="calc-weight-hint"
                  value={weightGrams}
                  onChange={(e) => setWeightGrams(e.target.value)}
                />
              </div>
            </div>

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-pack">包装袋或纸箱费（元）</label>
                <input
                  id="calc-pack"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  value={packagingCost}
                  onChange={(e) => setPackagingCost(e.target.value)}
                />
              </div>

              <div className="field-group">
                <label htmlFor="calc-promo">优惠券与退货损耗预留（%）</label>
                <input
                  id="calc-promo"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  value={promoRate}
                  onChange={(e) => setPromoRate(e.target.value)}
                />
              </div>
            </div>
          </form>
        </section>

        <section className="panel-surface" aria-labelledby="calc-result-heading">
          <h2 id="calc-result-heading" className="section-heading">
            第二步：这单到底能落袋多少钱
          </h2>

          <div
            className={`verdict-panel ${
              result.verdictLevel === 'good'
                ? 'is-good'
                : result.verdictLevel === 'tight'
                  ? 'is-tight'
                  : 'is-loss'
            }`}
          >
            <p>
              <strong>{result.verdictTitle}</strong>
            </p>
            <p className="verdict-figure tabular">
              {result.netProfit >= 0 ? `净赚 ¥${result.netProfit}` : `每单亏损 ¥${Math.abs(result.netProfit)}`}
            </p>
            <p className="tabular">
              预计净利润率：<strong>{result.marginPercent}%</strong>
            </p>
            <p style={{ marginBlockStart: '0.5rem' }}>{result.verdictAdvice}</p>
          </div>

          <dl className="breakdown-list tabular">
            <div className="breakdown-row">
              <dt>商品进货成本</dt>
              <dd>¥{(parseFloat(costPrice) || 0).toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>
                {platform === 'shopee' ? '虾皮佣金、手续费与汇率余量（约 12%）' : '小红书平台抽成（约 5%）'}
              </dt>
              <dd>¥{result.platformFee.toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>
                {platform === 'shopee' ? '国内贴单 + 国际段运费藏价 + 包装' : '国内快递与包装成本'}
              </dt>
              <dd>¥{result.shippingCost.toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>满减优惠与偶发退货预留</dt>
              <dd>¥{result.promoCost.toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>
                <strong>每卖 1 单总成本合计</strong>
              </dt>
              <dd>
                <strong>¥{result.totalCost.toFixed(2)}</strong>
              </dd>
            </div>
          </dl>

          {selectedProduct && (
            <button
              type="button"
              className="btn-primary"
              onClick={() =>
                onSaveCalculatedToBasket(
                  selectedProduct,
                  parseFloat(costPrice) || selectedProduct.costMax,
                  parseFloat(sellPrice) || selectedProduct.suggestedPrice,
                )
              }
            >
              <BookmarkPlus size={19} aria-hidden="true" />
              把这套报价存入我的选品篮
            </button>
          )}
        </section>
      </div>

      <section className="section-block">
        <h2 className="section-heading">一键直达源头批发找货</h2>
        <p className="section-desc">
          输入想找的商品名字，不用记网址，点一下直接跳到 1688、义乌购比批发价，或者去小红书看看别人卖多少钱。
        </p>

        <div className="panel-surface">
          <div className="field-group" style={{ marginBlockEnd: '1rem' }}>
            <label htmlFor="sourcing-keyword-input">想找什么货？填在这里</label>
            <input
              id="sourcing-keyword-input"
              type="text"
              className="field-input"
              value={sourcingQuery}
              onChange={(e) => setSourcingQuery(e.target.value)}
              placeholder="例如：冰箱沥水收纳盒、空气炸锅硅胶盘"
            />
          </div>

          <div className="sourcing-links-actions">
            <a
              className="btn-pine"
              href={get1688SearchUrl(sourcingQuery || '家居收纳')}
              target="_blank"
              rel="noopener noreferrer"
            >
              去 1688 找源头工厂
              <ExternalLink size={17} aria-hidden="true" />
            </a>
            <a
              className="inline-link-btn"
              href={getYiwugoSearchUrl(sourcingQuery || '家居收纳')}
              target="_blank"
              rel="noopener noreferrer"
            >
              去义乌购看小商品
              <ExternalLink size={16} aria-hidden="true" />
            </a>
            <a
              className="inline-link-btn"
              href={getXiaohongshuSearchUrl(sourcingQuery || '家居收纳')}
              target="_blank"
              rel="noopener noreferrer"
            >
              去小红书看同款卖价
              <ExternalLink size={16} aria-hidden="true" />
            </a>
            <button
              type="button"
              className="inline-link-btn"
              onClick={() => handleCopyText(sourcingQuery, '找货关键词')}
            >
              <Copy size={16} aria-hidden="true" />
              仅复制关键词
            </button>
          </div>
        </div>
      </section>

      <section className="section-block">
        <h2 className="section-heading">跟 1688 老板问价，不会开口直接复制这 4 句</h2>
        <p className="section-desc">
          很多新手爸妈不好意思跟工厂客服谈价，其实按下面几句实在话去问，老板一看就知道您是认真做店的，往往更愿意配合。
        </p>

        <ul className="glossary-grid" role="list">
          {FACTORY_CHAT_SCRIPTS.map((item) => (
            <li key={item.label} className="glossary-card">
              <h3 className="glossary-term">{item.label}</h3>
              <p>{item.text}</p>
              <div>
                <button
                  type="button"
                  className="inline-link-btn"
                  onClick={() => handleCopyText(item.text, item.label)}
                >
                  <Copy size={16} aria-hidden="true" />
                  一键复制这句话
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
