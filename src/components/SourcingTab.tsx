import { useMemo, useState } from 'react';
import { BookmarkPlus, Copy, ExternalLink, RotateCcw } from 'lucide-react';
import type { ShopeeMarketCode, TrendProduct } from '../types';
import {
  SHOPEE_MARKETS,
  calculatePrecisionProfit,
  copyToClipboard,
  get1688SearchUrl,
  getXiaohongshuSearchUrl,
  getYiwugoSearchUrl,
} from '../utils/helpers';
import { CustomSelect } from './CustomSelect';

interface SourcingTabProps {
  products: TrendProduct[];
  exchangeRates?: Partial<Record<ShopeeMarketCode, number>>;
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
    label: '问发货时效与库存稳定度',
    text: '您好，请问这款常规颜色现货充足吗？今天拍下一般多久能发出？因为平台对发货时效管得比较严，想提前跟您确认好。',
  },
  {
    label: '先拍 1 到 2 件样品自己验货',
    text: '老板您好，我想先拍 1 到 2 件样品回来看看做工和实拍图，如果质量好准备当主推款长期拿货，您看样品能尽快安排发出吗？',
  },
  {
    label: '虾皮跨境核对克重与普货属性',
    text: '您好，我想把这款货做到虾皮东南亚和台湾站，请问单个带包装大约多少克？不含液体、电池和强磁对吧？发往义乌或深圳中转仓顺畅吗？',
  },
];

const FACTORY_CHECKLIST = [
  '看商家页面：48 小时发货率在 90% 以上，别选总拖延发货的店。',
  '看回头率：买家回头率超过 20%，说明拿过货的老店主愿意反复补货。',
  '看实拍评价：翻 3 条带图差评，重点看有没有异味、色差或包装压坏。',
  '先拿 1 到 2 件样品：自己摸过用过觉得值，再放心地上架卖给客人。',
];

const MARKET_OPTIONS = (Object.keys(SHOPEE_MARKETS) as ShopeeMarketCode[]).map((code) => ({
  value: code,
  label: SHOPEE_MARKETS[code].name,
  hint: `常规扣点约 ${Math.round(
    (SHOPEE_MARKETS[code].commissionRate +
      SHOPEE_MARKETS[code].transactionFeeRate +
      SHOPEE_MARKETS[code].techSupportFeeRate +
      (SHOPEE_MARKETS[code].fssMandatory ? SHOPEE_MARKETS[code].fssExtraRate : 0)) *
      100,
  )}%`,
}));

const XHS_FEE_OPTIONS = [
  { value: '5', label: '常规日用百货（5%）', hint: '保守核算最不易算少' },
  { value: '3', label: '部分家居轻小类目（3%）', hint: '以千帆后台类目费率为准' },
  { value: '2', label: '低佣类目（2%）', hint: '部分特殊类目适用' },
];

export function SourcingTab({
  products,
  exchangeRates,
  prefillProduct,
  onSaveCalculatedToBasket,
  onNotify,
}: SourcingTabProps) {
  const initial = prefillProduct ?? products[0] ?? null;

  const [selectedId, setSelectedId] = useState<string>(initial?.id ?? '');
  const [platform, setPlatform] = useState<'xiaohongshu' | 'shopee'>(
    initial?.platform === 'shopee' ? 'shopee' : 'xiaohongshu',
  );
  const [shopeeMarket, setShopeeMarket] = useState<ShopeeMarketCode>('TW');

  const [costPrice, setCostPrice] = useState<string>(initial ? String(initial.costMax) : '7.5');
  const [sellPrice, setSellPrice] = useState<string>(
    initial ? String(initial.suggestedPrice) : '24.9',
  );
  const [weightGrams, setWeightGrams] = useState<string>(
    initial ? String(initial.weightGrams) : '120',
  );
  const [domesticShipping, setDomesticShipping] = useState<string>(
    platform === 'shopee' ? '3.5' : '4',
  );
  const [packagingCost, setPackagingCost] = useState<string>('1');
  const [returnRate, setReturnRate] = useState<string>('5');

  // Xiaohongshu options (2026-12 verified: no universal 1M exemption)
  const [xhsCommPercent, setXhsCommPercent] = useState<string>('5');
  const [xhsUseInsurance, setXhsUseInsurance] = useState<boolean>(true);
  const [xhsInsuranceCost, setXhsInsuranceCost] = useState<string>('0.8');

  // Shopee options (2026-12 verified)
  const [shopeeNewStore, setShopeeNewStore] = useState<boolean>(false);
  const [shopeeJoinFss, setShopeeJoinFss] = useState<boolean>(false);
  const [withdrawalFee, setWithdrawalFee] = useState<string>('0.7');
  const [manualSls, setManualSls] = useState<string>('');

  const [sourcingQuery, setSourcingQuery] = useState<string>(
    initial?.sourcingKeywords[0] ?? '2027羊年 植绒福字 门贴 套装',
  );

  const productOptions = useMemo(
    () => [
      { value: '', label: '我自己手动填写数字', hint: '适合核算自己找到的新商品' },
      ...products.map((p) => ({
        value: p.id,
        label: p.name,
        hint: `进价 ¥${p.costMin}–${p.costMax} · 约 ${p.weightGrams} 克`,
      })),
    ],
    [products],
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
    setDomesticShipping(nextPlatform === 'shopee' ? '3.5' : '4');
    setManualSls('');
    if (found.sourcingKeywords[0]) {
      setSourcingQuery(found.sourcingKeywords[0]);
    }
  };

  const handlePlatformChange = (next: 'xiaohongshu' | 'shopee') => {
    setPlatform(next);
    setDomesticShipping(next === 'shopee' ? '3.5' : '4');
  };

  const adjustNumber = (current: string, delta: number, min: number, setter: (v: string) => void) => {
    const val = parseFloat(current);
    const next = Math.max(min, (Number.isNaN(val) ? 0 : val) + delta);
    setter(Number.isInteger(delta) && Number.isInteger(next) ? String(next) : next.toFixed(1));
  };

  const result = useMemo(() => {
    const parsedManualSls = manualSls.trim() !== '' ? parseFloat(manualSls) : null;
    return calculatePrecisionProfit({
      platform,
      shopeeMarket,
      exchangeRates,
      costPrice: parseFloat(costPrice) || 0,
      sellPrice: parseFloat(sellPrice) || 0,
      weightGrams: parseFloat(weightGrams) || 100,
      domesticShipping: parseFloat(domesticShipping) || 0,
      packagingCost: parseFloat(packagingCost) || 0,
      returnRatePercent: parseFloat(returnRate) || 0,
      xhsCommissionPercent: parseFloat(xhsCommPercent) || 5,
      xhsUseShippingInsurance: xhsUseInsurance,
      xhsInsuranceCost: parseFloat(xhsInsuranceCost) || 0,
      shopeeNewStoreExemption: shopeeNewStore,
      shopeeJoinFss,
      shopeeWithdrawalFeePercent: parseFloat(withdrawalFee) || 0.7,
      shopeeManualSlsOverride: parsedManualSls,
    });
  }, [
    platform,
    shopeeMarket,
    exchangeRates,
    costPrice,
    sellPrice,
    weightGrams,
    domesticShipping,
    packagingCost,
    returnRate,
    xhsCommPercent,
    xhsUseInsurance,
    xhsInsuranceCost,
    shopeeNewStore,
    shopeeJoinFss,
    withdrawalFee,
    manualSls,
  ]);

  const activeMarket = SHOPEE_MARKETS[shopeeMarket];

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
            已按 2026 年底最新小红书与虾皮 5 站点真实费率及实时汇率核算，误差尽量控制在 1 到 2 元以内。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>新手赚钱底线</strong>
          <span>每单净赚 8 元以上、净利率超 22% 更稳妥</span>
        </div>
      </section>

      <div className="workspace-split">
        <section className="panel-surface" aria-labelledby="calc-form-heading">
          <h2 id="calc-form-heading" className="section-heading">
            第一步：填好进价与克重
          </h2>
          <p className="section-desc">
            可先挑一款今日选品自动填数，再用加减号微调您在 1688 问到的真实拿货价。
          </p>

          <form
            className="form-stack"
            aria-labelledby="calc-form-heading"
            onSubmit={(e) => e.preventDefault()}
          >
            <CustomSelect
              label="挑一款今日选品自动填数"
              value={selectedId}
              options={productOptions}
              onChange={handleSelectProduct}
            />

            <div className="field-group">
              <span className="field-label">打算在哪个平台卖</span>
              <div className="segmented-control" role="radiogroup" aria-label="选择计算利润的平台">
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="calc-platform"
                    checked={platform === 'xiaohongshu'}
                    onChange={() => handlePlatformChange('xiaohongshu')}
                  />
                  <span>小红书个人店</span>
                </label>
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="calc-platform"
                    checked={platform === 'shopee'}
                    onChange={() => handlePlatformChange('shopee')}
                  />
                  <span>虾皮跨境（5 站点精准算）</span>
                </label>
              </div>
            </div>

            {platform === 'shopee' ? (
              <>
                <CustomSelect
                  label="选择虾皮目标站点"
                  value={shopeeMarket}
                  options={MARKET_OPTIONS}
                  onChange={(code) => {
                    setShopeeMarket(code);
                    setManualSls('');
                  }}
                />
                <p className="field-hint">{activeMarket.tip}</p>
              </>
            ) : (
              <CustomSelect
                label="小红书类目技术服务费（2026 年最新标准）"
                value={xhsCommPercent}
                options={XHS_FEE_OPTIONS}
                onChange={setXhsCommPercent}
              />
            )}

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-cost">1688 进货价（元）</label>
                <div className="stepper-wrap">
                  <button
                    type="button"
                    className="stepper-btn"
                    aria-label="进货价减 1 元"
                    onClick={() => adjustNumber(costPrice, -1, 0, setCostPrice)}
                  >
                    −
                  </button>
                  <input
                    id="calc-cost"
                    type="text"
                    inputMode="decimal"
                    className="stepper-input tabular"
                    value={costPrice}
                    onChange={(e) => setCostPrice(e.target.value)}
                  />
                  <button
                    type="button"
                    className="stepper-btn"
                    aria-label="进货价加 1 元"
                    onClick={() => adjustNumber(costPrice, 1, 0, setCostPrice)}
                  >
                    +
                  </button>
                </div>
              </div>

              <div className="field-group">
                <label htmlFor="calc-sell">打算卖多少钱（元）</label>
                <div className="stepper-wrap">
                  <button
                    type="button"
                    className="stepper-btn"
                    aria-label="售价减 2 元"
                    onClick={() => adjustNumber(sellPrice, -2, 1, setSellPrice)}
                  >
                    −
                  </button>
                  <input
                    id="calc-sell"
                    type="text"
                    inputMode="decimal"
                    className="stepper-input tabular"
                    value={sellPrice}
                    onChange={(e) => setSellPrice(e.target.value)}
                  />
                  <button
                    type="button"
                    className="stepper-btn"
                    aria-label="售价加 2 元"
                    onClick={() => adjustNumber(sellPrice, 2, 1, setSellPrice)}
                  >
                    +
                  </button>
                </div>
              </div>
            </div>

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-ship">
                  {platform === 'shopee' ? '国内寄仓 + 货代贴单（元）' : '国内包邮快递费（元）'}
                </label>
                <input
                  id="calc-ship"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  value={domesticShipping}
                  onChange={(e) => setDomesticShipping(e.target.value)}
                />
              </div>

              <div className="field-group">
                <label htmlFor="calc-weight">打包后总克重（克）</label>
                <input
                  id="calc-weight"
                  type="text"
                  inputMode="numeric"
                  className="field-input tabular"
                  value={weightGrams}
                  onChange={(e) => setWeightGrams(e.target.value)}
                />
              </div>
            </div>

            <div className="form-row-2">
              <div className="field-group">
                <label htmlFor="calc-pack">包装袋 / 气泡膜（元）</label>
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
                <label htmlFor="calc-ret">预计退货率（%）</label>
                <input
                  id="calc-ret"
                  type="text"
                  inputMode="decimal"
                  className="field-input tabular"
                  value={returnRate}
                  onChange={(e) => setReturnRate(e.target.value)}
                />
              </div>
            </div>

            {platform === 'xiaohongshu' ? (
              <div className="form-row-2">
                <label className="toggle-row">
                  <input
                    type="checkbox"
                    checked={xhsUseInsurance}
                    onChange={(e) => setXhsUseInsurance(e.target.checked)}
                  />
                  <span>
                    <strong>开通运费宝（退货包运费）</strong>
                    <br />
                    <span className="field-hint">日用小物通常 ¥0.5 到 ¥1 / 单</span>
                  </span>
                </label>
                {xhsUseInsurance && (
                  <div className="field-group">
                    <label htmlFor="calc-ins">运费宝单价（元）</label>
                    <input
                      id="calc-ins"
                      type="text"
                      inputMode="decimal"
                      className="field-input tabular"
                      value={xhsInsuranceCost}
                      onChange={(e) => setXhsInsuranceCost(e.target.value)}
                    />
                  </div>
                )}
              </div>
            ) : (
              <>
                <label className="toggle-row">
                  <input
                    type="checkbox"
                    checked={shopeeNewStore}
                    onChange={(e) => setShopeeNewStore(e.target.checked)}
                  />
                  <span>
                    <strong>按 2026 新店前 3 个月免基础佣金试算</strong>
                    <br />
                    <span className="field-hint">首店每月前 500 单免基础佣金（交易费与 5% 技术支持费仍正常收）</span>
                  </span>
                </label>

                {shopeeMarket === 'TW' && (
                  <label className="toggle-row">
                    <input
                      type="checkbox"
                      checked={shopeeJoinFss}
                      onChange={(e) => setShopeeJoinFss(e.target.checked)}
                    />
                    <span>
                      <strong>台湾站勾选参与「免运进阶专案（+6.5%）」</strong>
                      <br />
                      <span className="field-hint">未签约可先不勾；签约后前台带免运标签更易出单</span>
                    </span>
                  </label>
                )}

                <div className="form-row-2">
                  <div className="field-group">
                    <label htmlFor="calc-withdraw">收款提现费率（%）</label>
                    <span className="field-hint">连连国际约 0.7%，保守可填 1</span>
                    <input
                      id="calc-withdraw"
                      type="text"
                      inputMode="decimal"
                      className="field-input tabular"
                      value={withdrawalFee}
                      onChange={(e) => setWithdrawalFee(e.target.value)}
                    />
                  </div>

                  <div className="field-group">
                    <label htmlFor="calc-sls">手动覆盖跨境藏价（可选，元）</label>
                    <span className="field-hint">留空即按官方曲线自动算 ¥{result.slsHiddenFee}</span>
                    <input
                      id="calc-sls"
                      type="text"
                      inputMode="decimal"
                      className="field-input tabular"
                      placeholder={`自动 ¥${result.slsHiddenFee}`}
                      value={manualSls}
                      onChange={(e) => setManualSls(e.target.value)}
                    />
                  </div>
                </div>
              </>
            )}
          </form>
        </section>

        <section className="panel-surface" aria-labelledby="calc-result-heading">
          <h2 id="calc-result-heading" className="section-heading">
            第二步：真实到手利润报告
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
              {result.netProfit >= 0
                ? `每单净赚 ¥${result.netProfit}`
                : `每单亏本 ¥${Math.abs(result.netProfit)}`}
            </p>
            <p className="verdict-sub tabular">
              预计净利润率 <strong>{result.marginPercent}%</strong> · 最低保本价{' '}
              <strong>¥{result.breakEvenPrice}</strong>
            </p>
            <p className="verdict-sub" style={{ marginBlockStart: '0.45rem' }}>
              {result.verdictAdvice}
            </p>

            {platform === 'shopee' && result.localSellPrice && (
              <div className="local-currency-bar tabular">
                实时汇率 1 元 ≈ {result.fxRate} {result.localCurrencyCode} · 当前前台折合{' '}
                <strong>
                  {result.localCurrencySymbol} {result.localSellPrice}
                </strong>
              </div>
            )}
          </div>

          <div className="compare-strip tabular">
            <div className="compare-cell">
              <span className="field-hint">想稳赚 ¥10，建议卖</span>
              <strong>
                ¥{result.recommendedPriceFor10Profit}
                {result.localRecommendedPrice
                  ? `（${result.localCurrencySymbol}${result.localRecommendedPrice}）`
                  : ''}
              </strong>
              <button
                type="button"
                className="btn-text-action"
                style={{ paddingInline: 0, minBlockSize: '36px' }}
                onClick={() => {
                  setSellPrice(String(result.recommendedPriceFor10Profit));
                  onNotify(`已帮您把售价调为稳赚 ¥10 的建议价 ¥${result.recommendedPriceFor10Profit}`);
                }}
              >
                <RotateCcw size={15} aria-hidden="true" />
                一键套用这个定价
              </button>
            </div>
            <div className="compare-cell">
              <span className="field-hint">两件打包一起卖（摊薄运费）</span>
              <strong style={{ color: result.bundle2UnitProfit > 0 ? 'var(--green)' : 'var(--red)' }}>
                每单净赚约 ¥{result.bundle2UnitProfit}
              </strong>
              <span className="field-hint">买两件略打 95 折，快递只付一份</span>
            </div>
          </div>

          <dl className="breakdown-list tabular">
            <div className="breakdown-row">
              <dt>商品进货成本</dt>
              <dd>¥{(parseFloat(costPrice) || 0).toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>
                {platform === 'shopee'
                  ? `${activeMarket.name.split('（')[0]}总扣点（约 ${result.platformFeeRatePercent}%）`
                  : `小红书技术服务费（${result.platformFeeRatePercent}%）`}
              </dt>
              <dd>¥{result.platformFee.toFixed(2)}</dd>
            </div>
            {platform === 'shopee' && (
              <div className="breakdown-row">
                <dt>收款结汇提现费（{withdrawalFee}%）</dt>
                <dd>¥{result.withdrawalFee.toFixed(2)}</dd>
              </div>
            )}
            <div className="breakdown-row">
              <dt>
                {platform === 'shopee'
                  ? `物流合计（含跨境藏价 ¥${result.slsHiddenFee}）`
                  : '国内快递、包装与运费宝'}
              </dt>
              <dd>¥{result.shippingTotal.toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt>按 {returnRate}% 退货率平摊损耗</dt>
              <dd>¥{result.returnExpectedLoss.toFixed(2)}</dd>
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

          <div className="sourcing-links-actions">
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
                存入我的选品篮
              </button>
            )}
            {platform === 'shopee' && (
              <a
                className="inline-link-btn"
                href="https://solutions.shopee.cn/sellers/pricing-simulator/"
                target="_blank"
                rel="noopener noreferrer"
              >
                用虾皮官方模拟器复核
                <ExternalLink size={16} aria-hidden="true" />
              </a>
            )}
          </div>
        </section>
      </div>

      <section className="section-block">
        <h2 className="section-heading">源头搜货直通车与挑工厂自检</h2>
        <p className="section-desc">
          填好商品名点一下就能去 1688 和义乌购查底价，选工厂时顺手对照下面 4 条稳稳避坑。
        </p>

        <div className="workspace-split">
          <div className="panel-surface">
            <div className="field-group" style={{ marginBlockEnd: '1rem' }}>
              <label htmlFor="sourcing-keyword-input">想找什么货？填在这里</label>
              <input
                id="sourcing-keyword-input"
                type="text"
                className="field-input"
                value={sourcingQuery}
                onChange={(e) => setSourcingQuery(e.target.value)}
                placeholder="例如：硅胶锅盖收纳垫、羊羔绒护膝"
              />
            </div>

            <div className="sourcing-links-actions">
              <a
                className="btn-dark"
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
                复制关键词
              </button>
            </div>
          </div>

          <div className="panel-surface">
            <h3 className="briefing-title" style={{ marginBlockEnd: '0.65rem' }}>
              1688 挑靠谱工厂 4 步核对
            </h3>
            <ol className="lesson-steps-ol" style={{ marginBlock: 0 }}>
              {FACTORY_CHECKLIST.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section className="section-block">
        <h2 className="section-heading">跟 1688 老板问价，直接复制这 4 句</h2>
        <p className="section-desc">
          不用不好意思开口，按下面 4 句实在话去问，厂家一看就知道您懂行、好合作。
        </p>

        <ul className="glossary-grid" role="list">
          {FACTORY_CHAT_SCRIPTS.map((item) => (
            <li key={item.label} className="glossary-card">
              <h3 className="glossary-term">{item.label}</h3>
              <p className="briefing-text">{item.text}</p>
              <div style={{ marginBlockStart: '0.35rem' }}>
                <button
                  type="button"
                  className="inline-link-btn"
                  onClick={() => handleCopyText(item.text, item.label)}
                >
                  <Copy size={16} aria-hidden="true" />
                  一键复制
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
