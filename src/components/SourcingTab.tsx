import { useMemo, useRef, useState } from 'react';
import {
  BookmarkPlus,
  Copy,
  ExternalLink,
  RotateCcw,
  Search,
  X,
} from 'lucide-react';
import type { FulfillmentMode, ShopeeMarketCode, TrendProduct } from '../types';
import {
  SHOPEE_MARKETS,
  calculatePrecisionProfit,
  copyToClipboard,
  get1688SearchUrl,
  getXiaohongshuSearchUrl,
  getYiwugoSearchUrl,
} from '../utils/helpers';
import { CustomSelect } from './CustomSelect';
import { InfoTip } from './InfoTip';

interface SourcingTabProps {
  products: TrendProduct[];
  exchangeRates?: Partial<Record<ShopeeMarketCode, number>>;
  prefillProduct: TrendProduct | null;
  onSaveCalculatedToBasket: (product: TrendProduct, costPrice: number, sellPrice: number) => void;
  onNotify: (msg: string) => void;
}

const QUICK_SEARCH_CHIPS = ['门帘', '沥水垫', '桌面收纳盒', '硅胶锅盖垫'];

const FACTORY_CHAT_SCRIPTS = [
  {
    label: '问一件代发与电子面单',
    text: '老板您好！我在做小红书和虾皮无货源代发，想上架您家这款货。请问支持 1 件代发吗？支持小红书千帆电子/密文面单打单，或 1688 官方分销下单吗？单件代发报价是多少？',
  },
  {
    label: '问无痕发货不放任何卡片',
    text: '您好，确认一下咱们合作能不能严格做到无痕发货？包裹里不放厂名卡、二维码、好评返现卡或联系方式，也不要用其他电商平台的快递盒或胶带，可以吗？',
  },
  {
    label: '问近仓 24h 截单与缺货通知',
    text: '老板您好，平台考核发货时效比较严，请问常规颜色是不是现货？每天几点前拍下能当天或 24 小时内发出？如果哪个颜色临时断货，能不能提前在旺旺通知我？',
  },
  {
    label: '问售后退货直退厂址',
    text: '您好，麻烦发我一份您家确认的售后退货地址和收件电话，我在平台地址库提前填好。顾客退货如果直接退回您厂里，质量问题和无理由退件分别怎么核销？',
  },
  {
    label: '先拍 1 件样品自拍实图与称重',
    text: '老板您好，我打算自己拍 1 件样品回来实拍主图并上秤称重，顺便看看发货包装和时效。您看能按现货尽快发出吗？有干净无水印的细节尺寸图也可以一起发我参考。',
  },
  {
    label: '虾皮跨境核对普货与寄货代运费',
    text: '您好，这款准备上虾皮台湾和东南亚站，请问带外包装实测大约多少克？确认不含液体、电池、粉末和强磁吧？发义乌、东莞或泉州货代仓的快递费大概多少，几天能到？',
  },
];

const FACTORY_CHECKLIST = [
  '1 件起批与面单：明确支持 1 件代发，并能对接小红书电子/密文面单或 1688 分销，避开高起批量款。',
  '时效与近仓现货：48 小时发货率 ≥90%，优先选义乌、广东、泉州等产业带近仓 24h 现货厂，更易守住截单线。',
  '回头率与差评排查：买家回头率 ≥20%，上架前翻 3 条带图差评，重点排查异味、色差、破损和漏发。',
  '无痕发货与实测毛重：承诺不放厂名卡、二维码、好评卡及第三方平台快递盒，确认带包装毛重防跨境运费跳档。',
  '直退、备厂与拿样：提前要好厂家售后直退地址，多绑定 1 家同款备用厂防断货，主推款先拍 1 件样品自拍主图。',
];

const PLAYBOOK_STEPS: Record<
  'xiaohongshu' | 'shopee',
  { heading: string; note: string; steps: Array<{ title: string; detail: string }> }
> = {
  xiaohongshu: {
    heading: '小红书合规一件代发 4 步',
    note: '千帆官方打单 + 无痕直发 + 售后直退厂址',
    steps: [
      {
        title: '千帆收单走电子面单',
        detail: '在小红书千帆授权合规打单或 1688 官方分销下单，严禁手工复制地址去拼多多、淘宝代拍。',
      },
      {
        title: '盯紧 48 小时揽收线',
        detail: '现货付款后 48h 内要有真实揽收记录；偶发缺货提前在千帆走延迟报备或协商发货，减少判罚。',
      },
      {
        title: '核查无痕发货标准',
        detail: '提前与厂家确认不放厂名卡、二维码、好评返现卡，也绝不用第三方平台快递盒与胶带。',
      },
      {
        title: '退货直退厂家地址',
        detail: '在千帆地址库填好厂家确认的售后退回地址，避免退件寄回自己家再多花二次运费。',
      },
    ],
  },
  shopee: {
    heading: '虾皮跨境货代代发 4 步',
    note: '同省近仓厂 + 货代质检换袋贴单 + 严守 12:00 截单线',
    steps: [
      {
        title: '盯紧 12:00 截单线',
        detail: '中午 12:00 前订单须 1 个发货工作日送仓，12:00 后须 2 个工作日（按周一至周六计算）。',
      },
      {
        title: '1688 下单寄货代仓',
        detail: '收货地址填货代仓址和专属客户编码，同步把虾皮后台 SLS 国际面单发给货代系统匹配。',
      },
      {
        title: '货代质检换袋贴单',
        detail: '货代收件拆原包、核对颜色数量、换防水袋贴国际面单，当天送入虾皮官方中转仓。',
      },
      {
        title: '隔天看入仓与备厂',
        detail: '盯紧后台“已入仓扫描”，如主厂临时缺货当天立刻切换备用厂，稳控 LSR < 10%、NFR < 5%。',
      },
    ],
  },
};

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
  { value: '5', label: '常规日用百货（5%）', hint: '保守核算不易算少' },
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
  const initialCalc = prefillProduct ?? products[0] ?? null;

  const initialPlatform: 'xiaohongshu' | 'shopee' =
    initialCalc?.platform === 'shopee' ? 'shopee' : 'xiaohongshu';

  const [selectedId, setSelectedId] = useState<string>(initialCalc?.id ?? '');
  const [platform, setPlatform] = useState<'xiaohongshu' | 'shopee'>(initialPlatform);
  const [fulfillmentMode, setFulfillmentMode] = useState<FulfillmentMode>('dropship');
  const [playbookPlatform, setPlaybookPlatform] = useState<'xiaohongshu' | 'shopee'>(initialPlatform);
  const [shopeeMarket, setShopeeMarket] = useState<ShopeeMarketCode>('TW');

  const [costPrice, setCostPrice] = useState<string>(initialCalc ? String(initialCalc.costMax) : '7.5');
  const [sellPrice, setSellPrice] = useState<string>(
    initialCalc ? String(initialCalc.suggestedPrice) : '24.9',
  );
  const [weightGrams, setWeightGrams] = useState<string>(
    initialCalc ? String(initialCalc.weightGrams) : '120',
  );
  const [domesticShipping, setDomesticShipping] = useState<string>(
    initialPlatform === 'shopee' ? '2.5' : '4',
  );
  const [forwarderLabelFee, setForwarderLabelFee] = useState<string>('2.5');
  const [packagingCost, setPackagingCost] = useState<string>('0');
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

  // Keep search box strictly blank unless user explicitly jumped from a product card/modal
  const [sourcingQuery, setSourcingQuery] = useState<string>(
    prefillProduct?.sourcingKeywords[0] ?? '',
  );
  const [searchHint, setSearchHint] = useState<string>('');
  const sourcingInputRef = useRef<HTMLInputElement>(null);

  const productOptions = useMemo(
    () => [
      { value: '', label: '手动输入新商品数字', hint: '适合核算自己新找到的货' },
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

  const trimmedQuery = sourcingQuery.trim();

  const applyLogisticsDefaults = (nextPlatform: 'xiaohongshu' | 'shopee', nextMode: FulfillmentMode) => {
    if (nextPlatform === 'shopee') {
      if (nextMode === 'dropship') {
        setDomesticShipping('2.5');
        setForwarderLabelFee('2.5');
        setPackagingCost('0');
      } else {
        setDomesticShipping('3.5');
        setPackagingCost('1');
      }
      return;
    }
    if (nextMode === 'dropship') {
      setDomesticShipping('4');
      setPackagingCost('0');
    } else {
      setDomesticShipping('3.5');
      setPackagingCost('1');
    }
  };

  const handleSelectProduct = (id: string) => {
    setSelectedId(id);
    const found = products.find((p) => p.id === id);
    if (!found) return;
    const nextPlatform = found.platform === 'shopee' ? 'shopee' : 'xiaohongshu';
    setPlatform(nextPlatform);
    setPlaybookPlatform(nextPlatform);
    setCostPrice(String(found.costMax));
    setSellPrice(String(found.suggestedPrice));
    setWeightGrams(String(found.weightGrams));
    applyLogisticsDefaults(nextPlatform, fulfillmentMode);
    setManualSls('');
  };

  const handlePlatformChange = (next: 'xiaohongshu' | 'shopee') => {
    setPlatform(next);
    setPlaybookPlatform(next);
    applyLogisticsDefaults(next, fulfillmentMode);
  };

  const handleFulfillmentModeChange = (nextMode: FulfillmentMode) => {
    setFulfillmentMode(nextMode);
    applyLogisticsDefaults(platform, nextMode);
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
      fulfillmentMode,
      shopeeMarket,
      exchangeRates,
      costPrice: parseFloat(costPrice) || 0,
      sellPrice: parseFloat(sellPrice) || 0,
      weightGrams: parseFloat(weightGrams) || 100,
      domesticShipping: parseFloat(domesticShipping) || 0,
      forwarderLabelFee: parseFloat(forwarderLabelFee) || 0,
      shopeeReturnLossRatio: fulfillmentMode === 'dropship' ? 1.0 : 0.5,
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
    fulfillmentMode,
    shopeeMarket,
    exchangeRates,
    costPrice,
    sellPrice,
    weightGrams,
    domesticShipping,
    forwarderLabelFee,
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

  const requireQueryOrGuide = (e?: React.MouseEvent | React.FormEvent): boolean => {
    if (trimmedQuery) {
      setSearchHint('');
      return true;
    }
    e?.preventDefault();
    setSearchHint('请先输入想找的商品名称，或点下方常用词一键填入。');
    sourcingInputRef.current?.focus();
    return false;
  };

  const handleApplyChip = (kw: string) => {
    setSourcingQuery(kw);
    setSearchHint('');
    sourcingInputRef.current?.focus();
  };

  const handleClearSearch = () => {
    setSourcingQuery('');
    setSearchHint('');
    sourcingInputRef.current?.focus();
  };

  const handleSearchSubmit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!requireQueryOrGuide(e)) return;
    window.open(get1688SearchUrl(trimmedQuery), '_blank', 'noopener,noreferrer');
  };

  const handleSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && e.nativeEvent.isComposing) {
      e.preventDefault();
    }
  };

  const activeSelectedKeyword = selectedProduct?.sourcingKeywords[0]?.trim() ?? '';

  return (
    <div className="sourcing-workspace">
      <section className="page-masthead">
        <div className="masthead-copy">
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            找货算账工作台
          </h1>
          <p className="page-subtitle">
            按 2026 年底小红书与虾皮 5 站点最新费率及实时汇率核算。关键项旁点「i」就能看通俗说明。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>新手选品底线</strong>
          <span>每单净赚 8 元以上、净利率超 22% 更稳妥</span>
        </div>
      </section>

      <nav className="step-nav-strip" aria-label="找货算账操作步骤">
        <a href="#step-source" className="step-nav-pill">
          <span className="step-badge" aria-hidden="true">1</span>
          <span>搜货比价</span>
        </a>
        <span className="step-nav-arrow" aria-hidden="true">›</span>
        <a href="#step-calc" className="step-nav-pill">
          <span className="step-badge" aria-hidden="true">2</span>
          <span>填进价和售价</span>
        </a>
        <span className="step-nav-arrow" aria-hidden="true">›</span>
        <a href="#step-result" className="step-nav-pill">
          <span className="step-badge" aria-hidden="true">3</span>
          <span>看每单赚多少</span>
        </a>
      </nav>

      {/* Step 1: Blank-by-default Sourcing Search */}
      <section id="step-source" className="panel-surface sourcing-search-card sourcing-section-anchor" aria-labelledby="source-step-heading">
        <div className="step-card-header">
          <span className="step-badge is-solid" aria-hidden="true">1</span>
          <div>
            <h2 id="source-step-heading" className="section-heading">
              搜货比价
            </h2>
            <p className="section-desc" style={{ marginBlockEnd: 0 }}>
              输入商品名，一键去 1688、义乌购查底价，或看小红书同款卖价。
            </p>
          </div>
        </div>

        <search>
          <form onSubmit={handleSearchSubmit} className="sourcing-search-form">
            <div className="field-group">
              <label htmlFor="sourcing-keyword-input">想找什么货？直接输入</label>
              <div className="keyword-input-row">
                <div className="keyword-input-wrap">
                  <Search size={18} className="keyword-search-icon" aria-hidden="true" />
                  <input
                    ref={sourcingInputRef}
                    id="sourcing-keyword-input"
                    name="sourcingQuery"
                    type="search"
                    enterKeyHint="search"
                    autoComplete="off"
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    className={`field-input keyword-input ${sourcingQuery ? 'has-clear' : ''}`}
                    value={sourcingQuery}
                    onChange={(e) => {
                      setSourcingQuery(e.target.value);
                      if (searchHint && e.target.value.trim()) {
                        setSearchHint('');
                      }
                    }}
                    onKeyDown={handleSearchKeyDown}
                    placeholder="输入商品名称，例如：门帘、沥水垫、桌面收纳盒"
                    aria-describedby={searchHint ? 'sourcing-search-hint' : undefined}
                  />
                  {sourcingQuery ? (
                    <button
                      type="button"
                      className="keyword-clear-btn"
                      onClick={handleClearSearch}
                      aria-label="清空找货关键词"
                    >
                      <X size={16} strokeWidth={2.2} aria-hidden="true" />
                    </button>
                  ) : null}
                </div>
                <button type="submit" className="btn-dark keyword-submit-btn">
                  去 1688 找货
                  <ExternalLink size={16} aria-hidden="true" />
                </button>
              </div>
              {searchHint ? (
                <p id="sourcing-search-hint" className="inline-hint-msg" role="status">
                  {searchHint}
                </p>
              ) : null}
            </div>

            <div className="quick-chips" aria-label="快速填入找货词">
              <span className="quick-chips-label">快速填入：</span>
              {activeSelectedKeyword && trimmedQuery !== activeSelectedKeyword ? (
                <button
                  type="button"
                  className="chip-btn is-accent"
                  onClick={() => handleApplyChip(activeSelectedKeyword)}
                >
                  当前所选词：{activeSelectedKeyword}
                </button>
              ) : null}
              {QUICK_SEARCH_CHIPS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  className="chip-btn"
                  onClick={() => handleApplyChip(chip)}
                >
                  {chip}
                </button>
              ))}
            </div>

            <div className="sourcing-links-actions">
              <a
                className="inline-link-btn"
                href={trimmedQuery ? getYiwugoSearchUrl(trimmedQuery) : '#step-source'}
                target={trimmedQuery ? '_blank' : undefined}
                rel={trimmedQuery ? 'noopener noreferrer' : undefined}
                onClick={(e) => {
                  requireQueryOrGuide(e);
                }}
              >
                去义乌购看小商品
                <ExternalLink size={15} aria-hidden="true" />
              </a>
              <a
                className="inline-link-btn"
                href={trimmedQuery ? getXiaohongshuSearchUrl(trimmedQuery) : '#step-source'}
                target={trimmedQuery ? '_blank' : undefined}
                rel={trimmedQuery ? 'noopener noreferrer' : undefined}
                onClick={(e) => {
                  requireQueryOrGuide(e);
                }}
              >
                去小红书看同款卖价
                <ExternalLink size={15} aria-hidden="true" />
              </a>
              <button
                type="button"
                className="inline-link-btn"
                onClick={() => {
                  if (!requireQueryOrGuide()) return;
                  handleCopyText(trimmedQuery, '找货关键词');
                }}
              >
                <Copy size={15} aria-hidden="true" />
                复制关键词
              </button>
            </div>
          </form>
        </search>
      </section>

      {/* Step 2 + Step 3 Split */}
      <div className="workspace-split sourcing-calc-split">
        <section id="step-calc" className="panel-surface sourcing-section-anchor" aria-labelledby="calc-form-heading">
          <div className="step-card-header">
            <span className="step-badge is-solid" aria-hidden="true">2</span>
            <div>
              <h2 id="calc-form-heading" className="section-heading">
                填进价和售价
              </h2>
              <p className="section-desc" style={{ marginBlockEnd: 0 }}>
                可先选一款参考商品自动填数，再用加减号改成实际问到的报价。
              </p>
            </div>
          </div>

          <form
            className="form-stack"
            aria-labelledby="calc-form-heading"
            onSubmit={(e) => e.preventDefault()}
          >
            {/* Group A: Product & Platform */}
            <div className="calc-group">
              <p className="calc-group-title">选商品与平台</p>

              <CustomSelect
                label="套用今日选品数字（可选）"
                value={selectedId}
                options={productOptions}
                onChange={handleSelectProduct}
              />

              <div className="field-group">
                <span className="field-label">在哪个平台卖</span>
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
                    <span>虾皮跨境（5 站点）</span>
                  </label>
                </div>
              </div>

              {platform === 'shopee' ? (
                <div className="field-group">
                  <div className="field-label-row">
                    <span className="field-label">虾皮目标站点</span>
                    <InfoTip
                      title="虾皮各站点综合扣点"
                      content="包含基础佣金、交易手续费、部分站点 5% 技术支持费以及固定基建或免运服务费。台湾站自 2026 年 12 月起统一佣金 15.8%，泰国站综合扣点约 30.68%，选品时记得核对。"
                      example="建议起步顺序：台湾站 → 马来站 → 新加坡站"
                    />
                  </div>
                  <CustomSelect
                    ariaLabel="选择虾皮目标站点"
                    value={shopeeMarket}
                    options={MARKET_OPTIONS}
                    onChange={(code) => {
                      setShopeeMarket(code);
                      setManualSls('');
                    }}
                  />
                  <p className="field-hint">{activeMarket.tip}</p>
                </div>
              ) : (
                <div className="field-group">
                  <div className="field-label-row">
                    <span className="field-label">类目技术服务费</span>
                    <InfoTip
                      title="小红书技术服务费"
                      content="小红书个人店按实际成交额抽取技术服务费，常见日用家居类目在 2% 到 5% 之间。2026 年已不再实行全店统一免佣，保守核算建议先按 5% 计算，最终以千帆后台类目费率为准。"
                      example="例：卖 ¥24.9 按 5% 计，服务费约 ¥1.25/单"
                    />
                  </div>
                  <CustomSelect
                    ariaLabel="选择小红书类目技术服务费"
                    value={xhsCommPercent}
                    options={XHS_FEE_OPTIONS}
                    onChange={setXhsCommPercent}
                  />
                </div>
              )}
            </div>

            {/* Group B: Core Price & Weight */}
            <div className="calc-group">
              <p className="calc-group-title">核心价格与重量</p>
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
                      name="costPrice"
                      type="text"
                      inputMode="decimal"
                      autoComplete="off"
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
                      name="sellPrice"
                      type="text"
                      inputMode="decimal"
                      autoComplete="off"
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

              <div className="field-group field-compact">
                <label htmlFor="calc-weight">打包后总克重（克）</label>
                <input
                  id="calc-weight"
                  name="weightGrams"
                  type="text"
                  inputMode="numeric"
                  autoComplete="off"
                  className="field-input tabular"
                  value={weightGrams}
                  onChange={(e) => setWeightGrams(e.target.value)}
                />
              </div>
            </div>

            {/* Group C: Fulfillment Mode, Shipping, Packaging & Return Loss */}
            <div className="calc-group">
              <p className="calc-group-title">物流、包材与售后损耗</p>

              <div className="field-group">
                <span className="field-label">发货方式</span>
                <div className="segmented-control" role="radiogroup" aria-label="选择订单发货方式">
                  <label className="segmented-option">
                    <input
                      type="radio"
                      name="calc-fulfillment-mode"
                      value="dropship"
                      checked={fulfillmentMode === 'dropship'}
                      onChange={() => handleFulfillmentModeChange('dropship')}
                    />
                    <span>一件代发（默认）</span>
                  </label>
                  <label className="segmented-option">
                    <input
                      type="radio"
                      name="calc-fulfillment-mode"
                      value="self"
                      checked={fulfillmentMode === 'self'}
                      onChange={() => handleFulfillmentModeChange('self')}
                    />
                    <span>自家发货</span>
                  </label>
                </div>
              </div>

              {platform === 'shopee' && fulfillmentMode === 'dropship' ? (
                <>
                  <div className="form-row-2">
                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-ship">1688 寄到货代运费（元）</label>
                        <InfoTip
                          title="1688 寄货代国内段运费"
                          content="同省近仓厂（如义乌厂寄义乌货代、广东厂寄东莞货代）通常 ¥0 到 ¥3 且次日达，能更稳守住中午 12:00 截单红线。"
                          example="常见参考：同省近仓约 ¥0–¥3/单，默认填 ¥2.5"
                        />
                      </div>
                      <input
                        id="calc-ship"
                        name="domesticShipping"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={domesticShipping}
                        onChange={(e) => setDomesticShipping(e.target.value)}
                      />
                    </div>

                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-forwarder">虾皮货代代贴单费（元）</label>
                        <InfoTip
                          title="货代代收质检与贴单费"
                          content="2026 义乌 / 东莞 / 泉州货代一口价通常 ¥2.0 到 ¥3.5/单，含签收拆包、核对款式、换防水袋、打印贴 SLS 国际面单并当天送入虾皮中转仓；警惕 ¥1.5 低价另收杂费。"
                          example="常见参考：一口价约 ¥2.0–¥3.5/单"
                          align="end"
                        />
                      </div>
                      <input
                        id="calc-forwarder"
                        name="forwarderLabelFee"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={forwarderLabelFee}
                        onChange={(e) => setForwarderLabelFee(e.target.value)}
                      />
                    </div>
                  </div>

                  <div className="form-row-2">
                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-pack">额外加固包材（元）</label>
                        <InfoTip
                          title="额外加固包材"
                          content="货代一口价通常已含标准防水快递袋，一般填 0 即可；如果卖易折压小件想额外加气泡膜或小盒，可按实际加填。"
                          example="常见参考：标准防水袋填 0，加固填 ¥0.5–¥1"
                        />
                      </div>
                      <input
                        id="calc-pack"
                        name="packagingCost"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={packagingCost}
                        onChange={(e) => setPackagingCost(e.target.value)}
                      />
                    </div>

                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-ret">预估退货率（%）</label>
                        <InfoTip
                          title="跨境代发退货怎么算"
                          content="低客单跨境订单退货通常不会寄回中国，所以代发模式保守按 100% 货值全损加国内寄货代、代贴单和包材折算。好在货代在国内拆包质检时，可提前拦截错发与破损并直接退回厂家。"
                          example="轻小日用参考：通常按 5% 到 10% 预留"
                          align="end"
                        />
                      </div>
                      <input
                        id="calc-ret"
                        name="returnRate"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={returnRate}
                        onChange={(e) => setReturnRate(e.target.value)}
                      />
                    </div>
                  </div>

                  <p className="dts-notice-bar" role="note">
                    <strong>时效提醒：</strong>
                    中午 12:00 前订单 1 个工作日送仓、12:00 后 2 个工作日送仓（周一至周六），建议优先挑义乌/广东/泉州同省 24h 发货厂。
                  </p>
                </>
              ) : (
                <>
                  <div className="form-row-2">
                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-ship">
                          {platform === 'shopee'
                            ? '寄到官方中转仓运费（元）'
                            : fulfillmentMode === 'dropship'
                              ? '厂家代发运费（元）'
                              : '国内包邮快递费（元）'}
                        </label>
                        <InfoTip
                          title={
                            platform === 'shopee'
                              ? '自发寄仓运费'
                              : fulfillmentMode === 'dropship'
                                ? '厂家一件代发运费'
                                : '国内包邮快递费'
                          }
                          content={
                            platform === 'shopee'
                              ? '自家打包后寄往义乌、深圳、东莞或泉州官方中转仓的国内快递费。国际 SLS 运费藏价系统会按克重自动折算并算进总成本。'
                              : fulfillmentMode === 'dropship'
                                ? '由工厂直接打包寄给买家，填厂家报的单件包邮运费。记得在千帆地址库填好厂家确认的售后直退地址，避免退件绕回自己家再花运费。'
                                : '自家打包从家门口发出的国内通票快递费，常见日用轻小件一般在 ¥3 到 ¥4.5/单。'
                          }
                          example={
                            platform === 'shopee'
                              ? '常见参考：自发寄中转仓约 ¥3–¥4/单'
                              : fulfillmentMode === 'dropship'
                                ? '常见参考：厂家代发通票约 ¥3.5–¥4.5/单'
                                : '常见参考：轻小件通票约 ¥3–¥4/单'
                          }
                        />
                      </div>
                      <input
                        id="calc-ship"
                        name="domesticShipping"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={domesticShipping}
                        onChange={(e) => setDomesticShipping(e.target.value)}
                      />
                    </div>

                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-pack">
                          {fulfillmentMode === 'dropship' ? '额外包材杂费（元）' : '包材与贴单杂费（元）'}
                        </label>
                        <InfoTip
                          title={fulfillmentMode === 'dropship' ? '额外包材杂费' : '包材与贴单杂费'}
                          content={
                            fulfillmentMode === 'dropship'
                              ? '厂家一件代发通常已含基础包装袋，默认填 0 即可；如要求厂家更换无痕外袋或额外加固，可按实际加填。'
                              : '包括气泡袋、快递袋、小纸箱、胶带和打印面单等耗材摊到每一单的费用。'
                          }
                          example={
                            fulfillmentMode === 'dropship'
                              ? '常见参考：厂包填 0，加固填 ¥0.5–¥1'
                              : '常见参考：气泡袋 + 面单约 ¥0.5–¥1'
                          }
                          align="end"
                        />
                      </div>
                      <input
                        id="calc-pack"
                        name="packagingCost"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={packagingCost}
                        onChange={(e) => setPackagingCost(e.target.value)}
                      />
                    </div>
                  </div>

                  <div className="field-group field-compact">
                    <div className="field-label-row">
                      <label htmlFor="calc-ret">预估退货率（%）</label>
                      <InfoTip
                        title="预估退货率怎么算"
                        content={
                          platform === 'shopee'
                            ? '意思是每卖出 100 单大概会有几单退货或拒收。自家发货/高客单模式按 50% 货值损耗加寄仓与包材平摊到每一单里。'
                            : '意思是每卖出 100 单大概会有几单退货或拒收。系统会把去程运费、包装费以及 15% 货损平摊到每一单里，退货直退厂址能省下二次转寄运费。'
                        }
                        example="日用百货参考：通常在 5% 到 12% 之间"
                      />
                    </div>
                    <input
                      id="calc-ret"
                      name="returnRate"
                      type="text"
                      inputMode="decimal"
                      autoComplete="off"
                      className="field-input tabular"
                      value={returnRate}
                      onChange={(e) => setReturnRate(e.target.value)}
                    />
                  </div>
                </>
              )}
            </div>

            {/* Group D: Platform Specific Options */}
            <div className="calc-group">
              <p className="calc-group-title">
                {platform === 'xiaohongshu' ? '小红书专项设置' : '虾皮跨境专项设置'}
              </p>

              {platform === 'xiaohongshu' ? (
                <div className="form-row-2">
                  <div className="toggle-row">
                    <input
                      id="calc-xhs-ins-toggle"
                      type="checkbox"
                      checked={xhsUseInsurance}
                      onChange={(e) => setXhsUseInsurance(e.target.checked)}
                    />
                    <div className="toggle-copy">
                      <div className="field-label-row">
                        <label htmlFor="calc-xhs-ins-toggle" className="toggle-title">
                          开通运费宝
                        </label>
                        <InfoTip
                          title="运费宝（退货包运费）"
                          content="每单花几毛钱提前买好退货运费保障。买家退货时由保障赔付或抵扣退回运费，能明显减少售后扯皮和退货损失。"
                          example="常见参考：日用小物约 ¥0.3–¥1.0/单"
                        />
                      </div>
                      <span className="field-hint">退货包运费，降低售后纠纷</span>
                    </div>
                  </div>

                  {xhsUseInsurance ? (
                    <div className="field-group">
                      <label htmlFor="calc-ins">运费宝单价（元）</label>
                      <input
                        id="calc-ins"
                        name="xhsInsuranceCost"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={xhsInsuranceCost}
                        onChange={(e) => setXhsInsuranceCost(e.target.value)}
                      />
                    </div>
                  ) : null}
                </div>
              ) : (
                <div className="form-stack" style={{ gap: '0.85rem' }}>
                  <div className="toggle-row">
                    <input
                      id="calc-shopee-new"
                      type="checkbox"
                      checked={shopeeNewStore}
                      onChange={(e) => setShopeeNewStore(e.target.checked)}
                    />
                    <div className="toggle-copy">
                      <div className="field-label-row">
                        <label htmlFor="calc-shopee-new" className="toggle-title">
                          新店前 3 个月免基础佣金
                        </label>
                        <InfoTip
                          title="2026 新店免基础佣金"
                          content="虾皮 2026 年政策下，符合条件的首店前 3 个月每月前 500 单可免除基础佣金。但交易手续费与 5% 技术支持费仍会按比例正常收取。"
                          example="建议：也用未勾状态算一遍，确保免佣期后照样赚钱"
                        />
                      </div>
                      <span className="field-hint">首店每月前 500 单免基础佣金</span>
                    </div>
                  </div>

                  {shopeeMarket === 'TW' ? (
                    <div className="toggle-row">
                      <input
                        id="calc-shopee-fss"
                        type="checkbox"
                        checked={shopeeJoinFss}
                        onChange={(e) => setShopeeJoinFss(e.target.checked)}
                      />
                      <div className="toggle-copy">
                        <div className="field-label-row">
                          <label htmlFor="calc-shopee-fss" className="toggle-title">
                            台湾站免运进阶专案（+6.5%）
                          </label>
                          <InfoTip
                            title="台湾站免运进阶专案"
                            content="报名后商品前台会展示免运标签，更容易促进买家下单，但平台会在基础费率外加收 6.5% 服务费。新店未签约可先不勾。"
                            example="例：卖 ¥30 额外增加约 ¥1.95/单服务费"
                          />
                        </div>
                        <span className="field-hint">未签约可先不勾</span>
                      </div>
                    </div>
                  ) : null}

                  <div className="form-row-2">
                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-withdraw">提现手续费（%）</label>
                        <InfoTip
                          title="跨境收款提现手续费"
                          content="虾皮货款回国内银行卡时，需经过连连国际、派安盈等持牌收款工具结汇提现。费率按平台结算回款金额折算，新手保守一点可按 1% 估算。"
                          example="常见参考：连连国际约 0.7%，保守可填 1%"
                        />
                      </div>
                      <input
                        id="calc-withdraw"
                        name="withdrawalFee"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        value={withdrawalFee}
                        onChange={(e) => setWithdrawalFee(e.target.value)}
                      />
                    </div>

                    <div className="field-group">
                      <div className="field-label-row">
                        <label htmlFor="calc-sls">手动改 SLS 藏价（元）</label>
                        <InfoTip
                          title="SLS 跨境藏价（可选覆盖）"
                          content="“藏价”是指国际物流里卖家需要补贴、提前包进售价里的那部分运费。留空时系统按各站点首重和每 10 克续重公式自动算；若您有最新报价表，也可直接填入覆盖。"
                          example={`当前自动测算：¥${result.slsHiddenFee}/单`}
                          align="end"
                        />
                      </div>
                      <input
                        id="calc-sls"
                        name="manualSls"
                        type="text"
                        inputMode="decimal"
                        autoComplete="off"
                        className="field-input tabular"
                        placeholder={`自动 ¥${result.slsHiddenFee}`}
                        value={manualSls}
                        onChange={(e) => setManualSls(e.target.value)}
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>
          </form>
        </section>

        {/* Step 3: Sticky Result Summary */}
        <section
          id="step-result"
          className="panel-surface calc-result-sticky sourcing-section-anchor"
          aria-labelledby="calc-result-heading"
        >
          <div className="step-card-header">
            <span className="step-badge is-solid" aria-hidden="true">3</span>
            <div>
              <h2 id="calc-result-heading" className="section-heading">
                看每单赚多少
              </h2>
              <p className="section-desc" style={{ marginBlockEnd: 0 }}>
                改动左侧任意数字，结果都会实时重算。
              </p>
            </div>
          </div>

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

            <div className="verdict-metrics-row tabular">
              <span className="verdict-metric-chip">
                <span>
                  净利率 <strong>{result.marginPercent}%</strong>
                </span>
                <InfoTip
                  title="净利与净利率"
                  content="净利是售价扣掉进货、运费、平台扣点、提现费与预估退货损耗后真正留下的钱；净利率 = 净利 ÷ 售价。留出 22% 以上，遇到活动降价也更有缓冲。"
                  example="公式：净利率 = 单件净利 ÷ 售价 × 100%"
                />
              </span>
              <span className="verdict-metric-sep" aria-hidden="true">·</span>
              <span className="verdict-metric-chip">
                <span>
                  保本价 <strong>¥{result.breakEvenPrice.toFixed(2)}</strong>
                </span>
                <InfoTip
                  title="最低保本价"
                  content="卖到这个价格刚好不赔不赚，把进货、快递、平台扣点和预估退货损耗全部覆盖。实际定价建议比保本价再高出 8 到 10 元。"
                  example={`低于 ¥${result.breakEvenPrice.toFixed(2)} 时，每卖一单都会贴钱`}
                  align="end"
                />
              </span>
            </div>

            <p className="verdict-sub" style={{ marginBlockStart: '0.55rem' }}>
              {result.verdictAdvice}
            </p>

            {platform === 'shopee' && result.localSellPrice ? (
              <div className="local-currency-bar tabular">
                实时汇率 1 元 ≈ {result.fxRate} {result.localCurrencyCode} · 前台折合{' '}
                <strong>
                  {result.localCurrencySymbol} {result.localSellPrice}
                </strong>
              </div>
            ) : null}
          </div>

          <div className="compare-strip tabular">
            <div className="compare-cell">
              <span className="field-hint">想稳赚 ¥10，建议卖</span>
              <strong>
                ¥{result.recommendedPriceFor10Profit.toFixed(2)}
                {result.localRecommendedPrice ? (
                  <span className="compare-local">
                    折合 {result.localCurrencySymbol}
                    {result.localRecommendedPrice}
                  </span>
                ) : null}
              </strong>
              <button
                type="button"
                className="btn-text-action"
                style={{ paddingInline: 0, minBlockSize: '36px' }}
                onClick={() => {
                  setSellPrice(String(result.recommendedPriceFor10Profit));
                  onNotify(`已把售价调为稳赚 ¥10 的建议价 ¥${result.recommendedPriceFor10Profit}`);
                }}
              >
                <RotateCcw size={15} aria-hidden="true" />
                一键套用这个定价
              </button>
            </div>

            <div className="compare-cell">
              <div className="field-label-row">
                <span className="field-hint">2 件凑单利润</span>
                <InfoTip
                  title="为什么要看 2 件凑单利润"
                  content="不管国内还是跨境，第一份包裹都要付起步运费和固定杂费。让买家两件一起买，即便略打 92 到 95 折，也只付一份寄仓或首重运费，单笔净赚通常高出不少。"
                  example="适合：低客单价的厨房小物、日用消耗品"
                  align="end"
                />
              </div>
              <strong style={{ color: result.twoItemTotalProfit > 0 ? 'var(--green)' : 'var(--red)' }}>
                每单净赚约 ¥{result.twoItemTotalProfit}
              </strong>
              <span className="field-hint">
                {platform === 'shopee' && fulfillmentMode === 'dropship'
                  ? `折合每件 ¥${result.twoItemProfitPerUnit} · 同厂共用 1 份寄货代与贴单费`
                  : `折合每件 ¥${result.twoItemProfitPerUnit} · 省一份首重运费`}
              </span>
            </div>
          </div>

          <dl className="breakdown-list tabular">
            <div className="breakdown-row">
              <dt>商品进货成本</dt>
              <dd>¥{(parseFloat(costPrice) || 0).toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt className="breakdown-dt-wrap">
                <span>
                  {platform === 'shopee'
                    ? `${activeMarket.name.split('（')[0]}总扣点（约 ${result.platformFeeRatePercent}%）`
                    : `小红书技术服务费（${result.platformFeeRatePercent}%）`}
                </span>
                <InfoTip
                  title="平台扣点明细"
                  content={
                    platform === 'shopee'
                      ? '按当前所选站点和是否勾选新店免佣计算，已合并基础佣金、交易手续费、适用的 5% 技术支持费、固定基建或免运服务费。'
                      : '按售价乘以所选的小红书类目技术服务费率（2%–5%）计算。'
                  }
                />
              </dt>
              <dd>¥{result.platformFee.toFixed(2)}</dd>
            </div>
            {platform === 'shopee' ? (
              <div className="breakdown-row">
                <dt className="breakdown-dt-wrap">
                  <span>提现手续费（{withdrawalFee || '0'}%）</span>
                  <InfoTip
                    title="跨境提现手续费"
                    content="按扣除平台费后实际结算到账户的金额，乘以提现费率（默认 0.7%）估算。"
                  />
                </dt>
                <dd>¥{result.withdrawalFee.toFixed(2)}</dd>
              </div>
            ) : null}
            {result.forwarderFee > 0 ? (
              <div className="breakdown-row">
                <dt className="breakdown-dt-wrap">
                  <span>虾皮货代代贴单</span>
                  <InfoTip
                    title="货代代收质检与贴单费"
                    content="含货代签收拆原包、核对款式数量、换防水袋、打印贴 SLS 国际面单并当天送入官方中转仓。"
                  />
                </dt>
                <dd>¥{result.forwarderFee.toFixed(2)}</dd>
              </div>
            ) : null}
            <div className="breakdown-row">
              <dt className="breakdown-dt-wrap">
                <span>
                  {platform === 'shopee'
                    ? result.forwarderFee > 0
                      ? `寄货代 + 包材 + 藏价 ¥${result.slsHiddenFee}`
                      : `物流合计（含藏价 ¥${result.slsHiddenFee}）`
                    : fulfillmentMode === 'dropship'
                      ? '厂家代发运费、包材与运费宝'
                      : '国内快递、包材与运费宝'}
                </span>
                <InfoTip
                  title="物流与藏价合计"
                  content={
                    platform === 'shopee'
                      ? result.forwarderFee > 0
                        ? `包含 1688 寄货代运费 ¥${(parseFloat(domesticShipping) || 0).toFixed(2)}、额外包材 ¥${(parseFloat(packagingCost) || 0).toFixed(2)}，以及按克重估算的 SLS 国际藏价 ¥${result.slsHiddenFee.toFixed(2)}（货代贴单费已单独列示）。`
                        : `包含寄中转仓运费 ¥${(parseFloat(domesticShipping) || 0).toFixed(2)}、包材 ¥${(parseFloat(packagingCost) || 0).toFixed(2)}，以及按克重估算的 SLS 国际藏价 ¥${result.slsHiddenFee.toFixed(2)}。`
                      : `包含${fulfillmentMode === 'dropship' ? '厂家代发运费' : '国内快递'} ¥${(parseFloat(domesticShipping) || 0).toFixed(2)}、包材 ¥${(parseFloat(packagingCost) || 0).toFixed(2)}，以及运费宝 ¥${(xhsUseInsurance ? parseFloat(xhsInsuranceCost) || 0 : 0).toFixed(2)}。`
                  }
                />
              </dt>
              <dd>¥{(result.shippingTotal - result.forwarderFee).toFixed(2)}</dd>
            </div>
            <div className="breakdown-row">
              <dt className="breakdown-dt-wrap">
                <span>退货损耗（按 {returnRate || '0'}% 摊）</span>
                <InfoTip
                  title="退货损耗平摊"
                  content="把偶发退货的运费和货损折算到每一单上。这样算出的利润更接近月底真实落袋金额。"
                  example={
                    platform === 'shopee'
                      ? fulfillmentMode === 'dropship'
                        ? '跨境代发估算：退货率 × (100% 进价 + 寄货代 + 代贴单 + 额外包材)'
                        : '跨境自发估算：退货率 × (50% 进价 + 寄仓 + 包材)'
                      : '国内估算：退货率 × (去程运费 + 包材 + 15% 货值)'
                  }
                />
              </dt>
              <dd>¥{result.returnExpectedLoss.toFixed(2)}</dd>
            </div>
            <div className="breakdown-row breakdown-total-row">
              <dt>
                <strong>每卖 1 单总成本合计</strong>
              </dt>
              <dd>
                <strong>¥{result.totalCost.toFixed(2)}</strong>
              </dd>
            </div>
          </dl>

          <div className="sourcing-links-actions">
            {selectedProduct ? (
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
            ) : null}
            {platform === 'shopee' ? (
              <a
                className="inline-link-btn"
                href="https://solutions.shopee.cn/sellers/pricing-simulator/"
                target="_blank"
                rel="noopener noreferrer"
              >
                用虾皮官方模拟器复核
                <ExternalLink size={16} aria-hidden="true" />
              </a>
            ) : null}
          </div>
        </section>
      </div>

      {/* Helper Reference Section: 4-Step Playbook, 5-Item Checklist & 6 Dropship Scripts */}
      <section className="section-block" aria-labelledby="factory-guide-heading">
        <h2 id="factory-guide-heading" className="section-heading">
          无痕一件代发：履约流程与谈厂话术
        </h2>
        <p className="section-desc">
          不囤货也能跑稳每单时效。出单按 4 步履约，谈厂核对 5 项标准，开口直接复制 6 条现成话术。
        </p>

        <details className="fulfillment-playbook-details" open>
          <summary className="fulfillment-playbook-summary">
            <span>出单后怎么代发（4 步履约流程 · 当前：{playbookPlatform === 'xiaohongshu' ? '小红书' : '虾皮跨境'}）</span>
          </summary>
          <div className="fulfillment-playbook-body">
            <div className="fulfillment-playbook-head">
              <div className="segmented-control" role="radiogroup" aria-label="切换查看平台代发 4 步流程">
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="playbook-platform"
                    value="xiaohongshu"
                    checked={playbookPlatform === 'xiaohongshu'}
                    onChange={() => setPlaybookPlatform('xiaohongshu')}
                  />
                  <span>小红书密文代发</span>
                </label>
                <label className="segmented-option">
                  <input
                    type="radio"
                    name="playbook-platform"
                    value="shopee"
                    checked={playbookPlatform === 'shopee'}
                    onChange={() => setPlaybookPlatform('shopee')}
                  />
                  <span>虾皮货代贴单</span>
                </label>
              </div>
              <p className="field-hint">{PLAYBOOK_STEPS[playbookPlatform].note}</p>
            </div>

            <ol className="fulfillment-steps-grid">
              {PLAYBOOK_STEPS[playbookPlatform].steps.map((st, idx) => (
                <li key={st.title} className="fulfillment-step-card">
                  <span className="step-badge is-solid" aria-hidden="true">
                    {idx + 1}
                  </span>
                  <div className="fulfillment-step-copy">
                    <h3 className="fulfillment-step-title">{st.title}</h3>
                    <p className="field-hint">{st.detail}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </details>

        <div className="panel-surface" style={{ marginBlockEnd: '1.25rem' }}>
          <h3 className="briefing-title" style={{ marginBlockEnd: '0.65rem' }}>
            代发谈厂 5 项核对
          </h3>
          <ol className="lesson-steps-ol factory-checklist-grid" style={{ marginBlock: 0 }}>
            {FACTORY_CHECKLIST.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ol>
        </div>

        <h3 className="briefing-title" style={{ marginBlockEnd: '0.75rem' }}>
          6 条无痕代发谈厂话术（一键复制）
        </h3>
        <ul className="glossary-grid factory-script-grid" role="list">
          {FACTORY_CHAT_SCRIPTS.map((item) => (
            <li key={item.label} className="glossary-card">
              <h4 className="glossary-term">{item.label}</h4>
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
