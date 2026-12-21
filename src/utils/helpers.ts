import type { BasketStatus, PlatformTarget, ProductCategory, TrendStage } from '../types';

export const CATEGORY_LABELS: Record<ProductCategory, string> = {
  home: '家居厨卫与应季百货',
  xiaohongshu: '小红书高互动好物',
  shopee: '虾皮跨境轻小件',
};

export const PLATFORM_LABELS: Record<PlatformTarget, string> = {
  xiaohongshu: '主推小红书',
  shopee: '主推虾皮东南亚',
  both: '小红书 / 虾皮双适配',
};

export const STAGE_LABELS: Record<TrendStage, string> = {
  rising: '热度飙升中',
  hot: '稳定热卖款',
  early: '提前埋伏款',
};

export const BASKET_STATUS_LABELS: Record<BasketStatus, string> = {
  watching: '先收藏看看',
  sourced: '已联系货源',
  calculated: '已算好利润',
  listed: '已上架开卖',
};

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

export function get1688SearchUrl(keyword: string): string {
  return `https://s.1688.com/selloffer/offer_search.htm?keywords=${encodeURIComponent(keyword)}`;
}

export function getYiwugoSearchUrl(keyword: string): string {
  return `https://www.yiwugo.com/search/s.html?q=${encodeURIComponent(keyword)}`;
}

export function getXiaohongshuSearchUrl(keyword: string): string {
  return `https://www.xiaohongshu.com/search_result?keyword=${encodeURIComponent(keyword)}`;
}

export interface ProfitCalcInput {
  platform: 'xiaohongshu' | 'shopee';
  costPrice: number;
  sellPrice: number;
  weightGrams: number;
  domesticShipping: number;
  packagingCost: number;
  promoRatePercent: number;
}

export interface ProfitCalcResult {
  platformFee: number;
  shippingCost: number;
  promoCost: number;
  totalCost: number;
  netProfit: number;
  marginPercent: number;
  verdictLevel: 'good' | 'tight' | 'loss';
  verdictTitle: string;
  verdictAdvice: string;
}

export function calculateProfit(input: ProfitCalcInput): ProfitCalcResult {
  const safeCost = Math.max(0, input.costPrice);
  const safeSell = Math.max(0.01, input.sellPrice);
  const safeWeight = Math.max(10, input.weightGrams);
  const safeDomestic = Math.max(0, input.domesticShipping);
  const safePack = Math.max(0, input.packagingCost);
  const safePromoRate = Math.max(0, input.promoRatePercent);

  // Xiaohongshu typical individual store commission ~5%, Shopee cross-border commission + transaction + service ~12%
  const feeRate = input.platform === 'xiaohongshu' ? 0.05 : 0.12;
  const platformFee = safeSell * feeRate;

  // For Xiaohongshu: domestic courier + packaging.
  // For Shopee cross-border: domestic courier to transit warehouse (typically 2-3 CNY shared or freight forwarder 2.5 CNY)
  // plus cross-border SLS first-weight estimate (~0.028 CNY per gram, min 4 CNY).
  const crossBorderFee =
    input.platform === 'shopee' ? Math.max(4, Math.ceil(safeWeight / 10) * 0.28) : 0;
  const shippingCost = safeDomestic + crossBorderFee + safePack;

  const promoCost = safeSell * (safePromoRate / 100);
  const totalCost = safeCost + platformFee + shippingCost + promoCost;
  const netProfit = safeSell - totalCost;
  const marginPercent = (netProfit / safeSell) * 100;

  let verdictLevel: 'good' | 'tight' | 'loss' = 'good';
  let verdictTitle = '利润健康，适合新手上架';
  let verdictAdvice =
    '每卖出一单能稳稳落袋这笔钱，遇到偶尔退货也有缓冲空间，可以先少量拿样试卖。';

  if (netProfit <= 0) {
    verdictLevel = 'loss';
    verdictTitle = '这个定价会亏本，先别上架';
    verdictAdvice =
      '扣掉进货、快递和平台抽成后已经赔钱了。建议把售价提高，或者去 1688 再找一家更便宜的同款工厂。';
  } else if (marginPercent < 22 || netProfit < 6) {
    verdictLevel = 'tight';
    verdictTitle = '利润偏薄，容易白忙活';
    verdictAdvice =
      '新手前三个月建议把单件净利润留在 8 元以上、利润率超过 25%，或者两件打包一起卖来摊薄快递费。';
  }

  return {
    platformFee: Number(platformFee.toFixed(2)),
    shippingCost: Number(shippingCost.toFixed(2)),
    promoCost: Number(promoCost.toFixed(2)),
    totalCost: Number(totalCost.toFixed(2)),
    netProfit: Number(netProfit.toFixed(2)),
    marginPercent: Number(marginPercent.toFixed(1)),
    verdictLevel,
    verdictTitle,
    verdictAdvice,
  };
}
