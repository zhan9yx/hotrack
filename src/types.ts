export type ProductCategory = 'home' | 'xiaohongshu' | 'shopee';

export type PlatformTarget = 'xiaohongshu' | 'shopee' | 'both';

export type TrendStage = 'rising' | 'hot' | 'early';

export type BasketStatus = 'watching' | 'sourced' | 'calculated' | 'listed';

export type IllustrationKey =
  | 'kitchen'
  | 'storage'
  | 'warmth'
  | 'festival'
  | 'craft'
  | 'desk'
  | 'pet'
  | 'baby'
  | 'beauty'
  | 'gadget'
  | 'bag'
  | 'home_general';

export interface BilingualPoint {
  en: string;
  zh: string;
}

export interface XhsTemplate {
  title: string;
  points: string[];
  hashtags: string[];
}

export interface ShopeeTemplate {
  targetMarkets: string[];
  titleEn: string;
  titleZhExplain: string;
  bullets: BilingualPoint[];
}

export interface TrendProduct {
  id: string;
  name: string;
  category: ProductCategory;
  subCategory: string;
  illustration: IllustrationKey;
  platform: PlatformTarget;
  rating: number;
  heatScore: number;
  trendStage: TrendStage;
  sourceChannels: string[];
  reason: string;
  costMin: number;
  costMax: number;
  suggestedPrice: number;
  profitMin: number;
  profitMax: number;
  marginPercent: number;
  weightGrams: number;
  dropshipFriendly: boolean;
  sourcingKeywords: string[];
  inspectionTip: string;
  pitfallTip: string;
  xhsTemplate: XhsTemplate;
  shopeeTemplate: ShopeeTemplate;
}

export interface RawChannelSignal {
  channel: string;
  focus: string;
  updatedAt: string;
  keywords: string[];
}

export interface TrendsPayload {
  updatedAt: string;
  seasonTheme: string;
  dailyDigest: string;
  collectorModel: string;
  channels: RawChannelSignal[];
  products: TrendProduct[];
}

export interface BasketItem {
  productId: string;
  productName: string;
  category: ProductCategory;
  costPrice: number;
  sellPrice: number;
  weightGrams: number;
  status: BasketStatus;
  note: string;
  addedAt: string;
}

export interface LessonStep {
  id: string;
  title: string;
  duration: string;
  why: string;
  actions: string[];
  tip: string;
}

export interface GlossaryTerm {
  term: string;
  plainExplain: string;
  howToUse: string;
}

export interface ScamAlert {
  id: string;
  title: string;
  trick: string;
  spotIt: string;
  safeAction: string;
}

export interface ServiceScript {
  id: string;
  platform: 'xiaohongshu' | 'shopee';
  scene: string;
  zhText: string;
  enText?: string;
}

export type MainTab = 'trends' | 'sourcing' | 'copywriting' | 'academy';
