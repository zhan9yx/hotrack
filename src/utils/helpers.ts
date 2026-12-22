import type {
  BasketStatus,
  FulfillmentMode,
  PlatformTarget,
  ProductCategory,
  ShopeeMarketCode,
  TrendStage,
} from '../types';

export const CATEGORY_LABELS: Record<ProductCategory, string> = {
  home: '家居厨卫',
  xiaohongshu: '小红书好物',
  shopee: '虾皮轻小件',
};

export const PLATFORM_LABELS: Record<PlatformTarget, string> = {
  xiaohongshu: '小红书',
  shopee: '虾皮跨境',
  both: '小红书 / 虾皮',
};

export const STAGE_LABELS: Record<TrendStage, string> = {
  rising: '热度飙升',
  hot: '稳定热卖',
  early: '提前埋伏',
};

export const BASKET_STATUS_LABELS: Record<BasketStatus, string> = {
  watching: '先收藏看看',
  calculated: '已算清代发利润',
  sourced: '已对接主厂（待拿样）',
  sampled: '已买样自拍',
  listed: '已上架无痕代发',
  paused: '缺货 / 切换备厂',
};

export interface ShopeeMarketConfig {
  code: ShopeeMarketCode;
  name: string;
  currency: string;
  currencySymbol: string;
  defaultRate: number; // 1 CNY -> Local currency
  commissionRate: number; // Base cross-border commission (Dec 2026 verified)
  transactionFeeRate: number;
  techSupportFeeRate: number; // 5% in SG/MY/TH since Feb 2026
  fssExtraRate: number; // Taiwan 6.5% optional, PH 5.6% platform shipping fee
  fssMandatory: boolean;
  fixedFeeLocal: number; // Infrastructure fee in local currency
  tip: string;
  estimateSlsHiddenCny: (weightGrams: number, fxRate: number) => number;
}

/**
 * 2026-12 verified Shopee cross-border fee rates & SLS hidden shipping curves.
 * Designed to keep settlement variance within ~1-2 CNY on light parcels (50g-300g).
 */
export const SHOPEE_MARKETS: Record<ShopeeMarketCode, ShopeeMarketConfig> = {
  TW: {
    code: 'TW',
    name: '中国台湾站（中文最友好）',
    currency: 'TWD',
    currencySymbol: 'NT$',
    defaultRate: 4.93,
    commissionRate: 0.158, // Unified 15.8% since 2026-12-11
    transactionFeeRate: 0.025,
    techSupportFeeRate: 0,
    fssExtraRate: 0.065, // Optional 6.5% free-shipping program
    fssMandatory: false,
    fixedFeeLocal: 0,
    tip: '台湾站用繁体中文最容易上手；2026 年 12 月起统一佣金 15.8% 且取消预售上限，500 克内都在首重里。',
    estimateSlsHiddenCny: (w, rate) => {
      const safeW = Math.max(10, w);
      const baseTwd = 17.5; // Typical store-pickup hidden shipping (~3.5 CNY for <=500g)
      const extraBlocks = safeW > 500 ? Math.ceil((safeW - 500) / 500) : 0;
      const totalTwd = baseTwd + extraBlocks * 30;
      return Number((totalTwd / rate).toFixed(2));
    },
  },
  MY: {
    code: 'MY',
    name: '马来西亚站（华人多）',
    currency: 'MYR',
    currencySymbol: 'RM',
    defaultRate: 0.623,
    commissionRate: 0.1836,
    transactionFeeRate: 0.0378,
    techSupportFeeRate: 0.05, // 5% since Feb 2026
    fssExtraRate: 0,
    fssMandatory: true,
    fixedFeeLocal: 0.54,
    tip: '马来站含 5% 技术支持费，综合扣点约 27.14%，按每 10 克计运费，最适合 150 克以内的轻小件。',
    estimateSlsHiddenCny: (w, rate) => {
      const units = Math.max(1, Math.ceil(Math.max(10, w) / 10));
      // West Malaysia baseline ~0.15 MYR per 10g + slight East Malaysia safety buffer
      const localMyr = 0.35 + units * 0.155;
      return Number((localMyr / rate).toFixed(2));
    },
  },
  SG: {
    code: 'SG',
    name: '新加坡站（客单价高）',
    currency: 'SGD',
    currencySymbol: 'S$',
    defaultRate: 0.194,
    commissionRate: 0.16,
    transactionFeeRate: 0.03,
    techSupportFeeRate: 0.05, // 5% since Feb 2026
    fssExtraRate: 0,
    fssMandatory: true,
    fixedFeeLocal: 0,
    tip: '新加坡站采用官方精确 SLS 公式：40 克内固定 S$1.26，超出每 10 克加 S$0.15；越轻越划算。',
    estimateSlsHiddenCny: (w, rate) => {
      const safeW = Math.max(10, w);
      const extraUnits = safeW > 40 ? Math.ceil((safeW - 40) / 10) : 0;
      const sgd = 1.26 + extraUnits * 0.15;
      return Number((sgd / rate).toFixed(2));
    },
  },
  PH: {
    code: 'PH',
    name: '菲律宾站（销量大）',
    currency: 'PHP',
    currencySymbol: '₱',
    defaultRate: 9.56,
    commissionRate: 0.12,
    transactionFeeRate: 0.0224,
    techSupportFeeRate: 0,
    fssExtraRate: 0.056, // Mandatory Platform Shipping Fee 5.6% (capped 100 PHP)
    fssMandatory: true,
    fixedFeeLocal: 5,
    tip: '菲律宾站暂不收 5% 技术支持费，但按每 10 克严格进位，打包称重记得多预留 20 克。',
    estimateSlsHiddenCny: (w, rate) => {
      const units = Math.max(1, Math.ceil(Math.max(10, w) / 10));
      const php = 10 + units * 2.8;
      return Number((php / rate).toFixed(2));
    },
  },
  TH: {
    code: 'TH',
    name: '泰国站（扣点偏高）',
    currency: 'THB',
    currencySymbol: '฿',
    defaultRate: 5.09,
    commissionRate: 0.2247, // Updated June 2026
    transactionFeeRate: 0.0321,
    techSupportFeeRate: 0.05,
    fssExtraRate: 0,
    fssMandatory: true,
    fixedFeeLocal: 1.07,
    tip: '提醒：泰国站 2026 年综合扣点已达 30.68%，低价薄利货极易亏本，新手建议先从台湾或马来站起步。',
    estimateSlsHiddenCny: (w, rate) => {
      const units = Math.max(1, Math.ceil(Math.max(10, w) / 10));
      const thb = 6 + units * 1.45;
      return Number((thb / rate).toFixed(2));
    },
  },
};

export interface PrecisionProfitInput {
  platform: 'xiaohongshu' | 'shopee';
  fulfillmentMode?: FulfillmentMode; // Default 'dropship'
  shopeeMarket: ShopeeMarketCode;
  exchangeRates?: Partial<Record<ShopeeMarketCode, number>>;
  costPrice: number;
  sellPrice: number;
  weightGrams: number;
  domesticShipping: number;
  packagingCost: number;
  returnRatePercent: number;
  // Xiaohongshu-specific
  xhsCommissionPercent: number; // 2% to 5%, default 5%
  xhsUseShippingInsurance: boolean;
  xhsInsuranceCost: number;
  // Shopee-specific
  forwarderLabelFee?: number; // Shopee dropship mode only; default 2.5 CNY/order
  shopeeReturnLossRatio?: number; // Default 1.0 in dropship low-ticket cross-border mode; 0.5 optional for self/high-ticket
  shopeeNewStoreExemption: boolean; // First 3 months <=500 orders base commission waiver
  shopeeJoinFss: boolean; // For TW optional 6.5% FSS
  shopeeWithdrawalFeePercent: number; // Default 0.7% (LianLian)
  shopeeManualSlsOverride?: number | null;
}

export interface PrecisionProfitResult {
  platformFee: number;
  platformFeeRatePercent: number;
  withdrawalFee: number;
  forwarderFee: number;
  slsHiddenFee: number;
  shippingTotal: number;
  returnExpectedLoss: number;
  totalCost: number;
  netProfit: number;
  marginPercent: number;
  breakEvenPrice: number;
  recommendedPriceFor10Profit: number;
  localSellPrice?: number;
  localRecommendedPrice?: number;
  localCurrencySymbol?: string;
  localCurrencyCode?: string;
  fxRate?: number;
  bundle2UnitProfit: number;
  twoItemTotalProfit: number;
  twoItemProfitPerUnit: number;
  verdictLevel: 'good' | 'tight' | 'loss';
  verdictTitle: string;
  verdictAdvice: string;
}

function roundPsychologicalLocal(amount: number, currency: string): number {
  if (currency === 'MYR' || currency === 'SGD') {
    return Number((Math.ceil(amount) - 0.1).toFixed(2));
  }
  if (currency === 'TWD' || currency === 'THB' || currency === 'PHP') {
    const tens = Math.ceil(amount / 10) * 10;
    return Math.max(9, tens - 1);
  }
  return Math.ceil(amount);
}

export function calculatePrecisionProfit(input: PrecisionProfitInput): PrecisionProfitResult {
  const fulfillmentMode: FulfillmentMode = input.fulfillmentMode ?? 'dropship';
  const cost = Math.max(0, input.costPrice);
  const sell = Math.max(0.01, input.sellPrice);
  const weight = Math.max(10, input.weightGrams);
  const domShip = Math.max(0, input.domesticShipping);
  const pack = Math.max(0, input.packagingCost);
  const retRate = Math.min(50, Math.max(0, input.returnRatePercent)) / 100;

  if (input.platform === 'xiaohongshu') {
    const commRate = Math.min(0.2, Math.max(0, input.xhsCommissionPercent / 100));
    const insurance = input.xhsUseShippingInsurance ? Math.max(0, input.xhsInsuranceCost) : 0;
    const platformFee = sell * commRate;
    const shippingTotal = domShip + pack + insurance;
    // Expected loss per order due to returns: outbound freight + pack + 15% restock/damage loss
    const returnExpectedLoss = retRate * (domShip + pack + cost * 0.15);
    const fixedCosts = cost + shippingTotal + returnExpectedLoss;
    const totalCost = fixedCosts + platformFee;
    const netProfit = sell - totalCost;
    const marginPercent = (netProfit / sell) * 100;

    const denom = Math.max(0.05, 1 - commRate);
    const breakEvenPrice = fixedCosts / denom;
    const recommendedPriceFor10Profit = (fixedCosts + 10) / denom;

    // 2-item bundle comparison (domestic shipping + pack barely increases!)
    const bundleSell = sell * 1.9;
    const bundleCost =
      cost * 2 +
      domShip +
      pack * 1.2 +
      insurance +
      retRate * (domShip + pack + cost * 0.3) +
      bundleSell * commRate;
    const twoItemTotalProfit = bundleSell - bundleCost;
    const twoItemProfitPerUnit = twoItemTotalProfit / 2;

    const { verdictLevel, verdictTitle, verdictAdvice } = buildVerdict(
      netProfit,
      marginPercent,
      'xiaohongshu',
    );

    return {
      platformFee: round2(platformFee),
      platformFeeRatePercent: round1(commRate * 100),
      withdrawalFee: 0,
      forwarderFee: 0,
      slsHiddenFee: 0,
      shippingTotal: round2(shippingTotal),
      returnExpectedLoss: round2(returnExpectedLoss),
      totalCost: round2(totalCost),
      netProfit: round2(netProfit),
      marginPercent: round1(marginPercent),
      breakEvenPrice: round2(breakEvenPrice),
      recommendedPriceFor10Profit: round2(recommendedPriceFor10Profit),
      bundle2UnitProfit: round2(twoItemTotalProfit),
      twoItemTotalProfit: round2(twoItemTotalProfit),
      twoItemProfitPerUnit: round2(twoItemProfitPerUnit),
      verdictLevel,
      verdictTitle,
      verdictAdvice,
    };
  }

  // Shopee Cross-Border Multi-Market Precision Engine
  const market = SHOPEE_MARKETS[input.shopeeMarket];
  const fxRate = input.exchangeRates?.[input.shopeeMarket] ?? market.defaultRate;

  const activeCommRate = input.shopeeNewStoreExemption ? 0 : market.commissionRate;
  const activeFssRate = market.fssMandatory
    ? market.fssExtraRate
    : input.shopeeJoinFss
      ? market.fssExtraRate
      : 0;
  const withdrawalRate = Math.max(0, input.shopeeWithdrawalFeePercent / 100);

  const percentFeeTotalRate =
    activeCommRate + market.transactionFeeRate + market.techSupportFeeRate + activeFssRate;
  const fixedInfraCny = market.fixedFeeLocal / fxRate;

  const autoSlsCny = market.estimateSlsHiddenCny(weight, fxRate);
  const slsHiddenFee =
    typeof input.shopeeManualSlsOverride === 'number' && !Number.isNaN(input.shopeeManualSlsOverride)
      ? Math.max(0, input.shopeeManualSlsOverride)
      : autoSlsCny;

  const forwarderFee =
    fulfillmentMode === 'dropship' ? Math.max(0, input.forwarderLabelFee ?? 2.5) : 0;
  const lossRatio = Math.min(
    1,
    Math.max(0, input.shopeeReturnLossRatio ?? (fulfillmentMode === 'dropship' ? 1.0 : 0.5)),
  );

  const platformFee = sell * percentFeeTotalRate + fixedInfraCny;
  const withdrawalFee = sell * (1 - percentFeeTotalRate) * withdrawalRate;
  const shippingTotal = domShip + forwarderFee + pack + slsHiddenFee;
  const returnExpectedLoss = retRate * (cost * lossRatio + domShip + forwarderFee + pack);
  const fixedCosts = cost + shippingTotal + fixedInfraCny + returnExpectedLoss;
  const totalCost = cost + shippingTotal + platformFee + withdrawalFee + returnExpectedLoss;
  const netProfit = sell - totalCost;
  const marginPercent = (netProfit / sell) * 100;

  const effectiveKeepRatio = Math.max(0.05, (1 - percentFeeTotalRate) * (1 - withdrawalRate));
  const breakEvenPrice = fixedCosts / effectiveKeepRatio;
  const recommendedPriceFor10Profit = (fixedCosts + 10) / effectiveKeepRatio;

  // 2-item bundle comparison (same factory shares 1x domesticShipping + 1x forwarderLabelFee + fixed infra!)
  const bundleSell = sell * 1.92;
  const bundleSls = market.estimateSlsHiddenCny(weight * 1.9, fxRate);
  const bundleFixed =
    cost * 2 +
    domShip +
    forwarderFee +
    pack * 1.2 +
    bundleSls +
    fixedInfraCny +
    retRate * (cost * 2 * lossRatio + domShip + forwarderFee + pack * 1.2);
  const twoItemTotalProfit = bundleSell * effectiveKeepRatio - bundleFixed;
  const twoItemProfitPerUnit = twoItemTotalProfit / 2;

  const localSellPrice = round2(sell * fxRate);
  const localRecommendedPrice = roundPsychologicalLocal(
    recommendedPriceFor10Profit * fxRate,
    market.currency,
  );

  const { verdictLevel, verdictTitle, verdictAdvice } = buildVerdict(
    netProfit,
    marginPercent,
    'shopee',
    market.name,
  );

  return {
    platformFee: round2(platformFee),
    platformFeeRatePercent: round1(percentFeeTotalRate * 100),
    withdrawalFee: round2(withdrawalFee),
    forwarderFee: round2(forwarderFee),
    slsHiddenFee: round2(slsHiddenFee),
    shippingTotal: round2(shippingTotal),
    returnExpectedLoss: round2(returnExpectedLoss),
    totalCost: round2(totalCost),
    netProfit: round2(netProfit),
    marginPercent: round1(marginPercent),
    breakEvenPrice: round2(breakEvenPrice),
    recommendedPriceFor10Profit: round2(recommendedPriceFor10Profit),
    localSellPrice,
    localRecommendedPrice,
    localCurrencySymbol: market.currencySymbol,
    localCurrencyCode: market.currency,
    fxRate: round2(fxRate),
    bundle2UnitProfit: round2(twoItemTotalProfit),
    twoItemTotalProfit: round2(twoItemTotalProfit),
    twoItemProfitPerUnit: round2(twoItemProfitPerUnit),
    verdictLevel,
    verdictTitle,
    verdictAdvice,
  };
}

function buildVerdict(
  netProfit: number,
  marginPercent: number,
  platform: 'xiaohongshu' | 'shopee',
  marketName?: string,
) {
  if (netProfit <= 0) {
    return {
      verdictLevel: 'loss' as const,
      verdictTitle: '当前定价会亏本，先别上架',
      verdictAdvice:
        platform === 'shopee'
          ? `扣掉${marketName ?? '虾皮'}最新扣点和国际运费藏价后已经赔钱了。建议直接按右侧「稳赚 10 元建议标价」调高售价，或换更轻巧的货。`
          : '扣掉进货、快递和平台技术服务费后已经赔钱了。建议调高售价，或去 1688 换一家单价更低的工厂。',
    };
  }
  if (marginPercent < 20 || netProfit < 6) {
    return {
      verdictLevel: 'tight' as const,
      verdictTitle: '利润偏薄，容易白忙活',
      verdictAdvice:
        '新手建议把每单净赚留在 8 到 10 元以上、净利率超过 22%，或者做成「2 件实惠组合装」摊薄运费，赚得更稳当。',
    };
  }
  return {
    verdictLevel: 'good' as const,
    verdictTitle: '利润健康，适合新手上架',
    verdictAdvice:
      '已经把最新平台抽成、运费和偶发退货都扣干净了，这笔净利润能稳稳落袋，先核对无痕代发与 24h 发货，买 1 件样品自拍后再上架测款。',
  };
}

function round2(n: number): number {
  return Number(n.toFixed(2));
}

function round1(n: number): number {
  return Number(n.toFixed(1));
}

/* ---------------- Prohibited-Word Guard for Copywriting ---------------- */

export interface ProhibitedMatch {
  word: string;
  suggestion: string;
}

const PROHIBITED_DICT: Array<[string, string]> = [
  ['全网最低', '改成“性价比很高”或“很划算”'],
  ['全网第一', '改成“家里常备好物”'],
  ['最好', '改成“非常顺手”或“用着很舒服”'],
  ['第一', '改成“很受欢迎”或直接删掉'],
  ['绝对', '改成“平时用着很稳”'],
  ['顶级', '改成“做工扎实”'],
  ['极致', '改成“细节很到位”'],
  ['根治', '严禁医疗承诺，改成“日常居家护理更舒心”'],
  ['包治', '严禁医疗承诺，直接删掉'],
  ['特效', '改成“实用顺手”'],
  ['永久', '改成“结实耐用”'],
  ['百分百', '改成“大多数家庭都适用”'],
  ['100%', '改成“实测很靠谱”'],
  ['万能', '改成“一物多用”'],
  ['国家级', '严禁夸大宣传，直接删掉'],
  ['销量冠军', '改成“人气热卖款”'],
  ['独家', '改成“精选好物”'],
  ['纯天然', '如无质检报告建议改成“清爽材质”'],
];

export function checkProhibitedWords(text: string): ProhibitedMatch[] {
  const found: ProhibitedMatch[] = [];
  for (const [word, suggestion] of PROHIBITED_DICT) {
    if (text.includes(word)) {
      found.push({ word, suggestion });
    }
  }
  return found;
}

/* ---------------- Clipboard, Speech & Sourcing URLs ---------------- */

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fallback below
  }
  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.top = '-9999px';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    return ok;
  } catch {
    return false;
  }
}

export function canSpeakChinese(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window;
}

export function speakChinese(text: string, onEnd?: () => void): boolean {
  if (!canSpeakChinese()) return false;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = 'zh-CN';
    utter.rate = 0.92;
    utter.pitch = 1;
    if (onEnd) {
      utter.onend = onEnd;
      utter.onerror = onEnd;
    }
    window.speechSynthesis.speak(utter);
    return true;
  } catch {
    return false;
  }
}

export function stopSpeaking(): void {
  if (canSpeakChinese()) {
    window.speechSynthesis.cancel();
  }
}

let gbkReverseMap: Map<string, string> | null = null;

function getGbkReverseMap(): Map<string, string> {
  if (gbkReverseMap) return gbkReverseMap;
  const map = new Map<string, string>();
  try {
    const decoder = new TextDecoder('gbk', { fatal: true });
    const bytes = new Uint8Array(2);
    for (let hi = 0x81; hi <= 0xfe; hi += 1) {
      bytes[0] = hi;
      for (let lo = 0x40; lo <= 0xfe; lo += 1) {
        if (lo === 0x7f) continue;
        bytes[1] = lo;
        try {
          const ch = decoder.decode(bytes);
          if (ch.length === 1 && !map.has(ch)) {
            const hex =
              hi.toString(16).toUpperCase().padStart(2, '0') +
              lo.toString(16).toUpperCase().padStart(2, '0');
            map.set(ch, hex);
          }
        } catch {
          // Skip unassigned GBK byte pairs
        }
      }
    }
  } catch {
    // Fallback if runtime lacks GBK TextDecoder
  }
  gbkReverseMap = map;
  return map;
}

export function encodeGbkHex(keyword: string): string {
  const cleaned = keyword
    .replace(/[·•、，,。；;：:（）()【】[\]/|]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  if (!cleaned) return '';

  const map = getGbkReverseMap();
  let hex = '';
  for (const ch of cleaned) {
    const code = ch.codePointAt(0) ?? 0;
    if (code < 0x80) {
      hex += code.toString(16).toUpperCase().padStart(2, '0');
    } else {
      const mapped = map.get(ch);
      if (mapped) {
        hex += mapped;
      }
    }
  }
  return hex;
}

export function get1688SearchUrl(keyword: string): string {
  const gbkHex = encodeGbkHex(keyword);
  if (!gbkHex) {
    return 'https://www.1688.com/';
  }
  return `https://www.1688.com/chanpin/-${gbkHex}.html`;
}

export function getYiwugoSearchUrl(keyword: string): string {
  return `https://www.yiwugo.com/search/s.html?q=${encodeURIComponent(keyword)}`;
}

export function getXiaohongshuSearchUrl(keyword: string): string {
  return `https://www.xiaohongshu.com/search_result/?keyword=${encodeURIComponent(keyword)}&type=51`;
}

export function isSafeHttpUrl(url?: string): url is string {
  if (!url) return false;
  return /^https?:\/\//i.test(url.trim());
}
