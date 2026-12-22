export type ProductCategory = 'home' | 'xiaohongshu' | 'shopee';

export type PlatformTarget = 'xiaohongshu' | 'shopee' | 'both';

export type TrendStage = 'rising' | 'hot' | 'early';

export type FulfillmentMode = 'dropship' | 'self';

export type BasketStatus =
  | 'watching'
  | 'calculated'
  | 'sourced'
  | 'sampled'
  | 'listed'
  | 'paused';

export type ShopeeMarketCode = 'TW' | 'MY' | 'SG' | 'PH' | 'TH';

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
  titleTw?: string;
  titleEn: string;
  titleZhExplain: string;
  bullets: BilingualPoint[];
}

export interface ProductCopyDrafts {
  xhsHooks: {
    unbox: string;
    pain: string;
    caveat: string;
  };
  twNote: string;
  seaNote: string;
  seaNoteZh: string;
}

export interface SourceLink {
  label: string;
  url: string;
}

export interface TrendProduct {
  id: string;
  name: string;
  image: string;
  imageSourceUrl?: string;
  category: ProductCategory;
  subCategory: string;
  platform: PlatformTarget;
  rating: number;
  heatScore: number;
  selectionScore?: number;
  hitAngle?: string;
  selectionReasons?: string[];
  trendStage: TrendStage;
  sourceChannels: string[];
  sourceLinks?: SourceLink[];
  overseasBuzz?: string;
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
  copyDrafts?: ProductCopyDrafts;
}

export interface ChannelRadarItem {
  id: string;
  region: 'domestic' | 'global';
  sourceName: string;
  categoryLabel: string;
  summary: string;
  hotKeywords: string[];
  sourceLinks?: SourceLink[];
}

export interface ArchiveEntry {
  date: string;
  label: string;
  seasonTheme: string;
  productCount: number;
  file: string;
}

export interface ArchiveIndex {
  latestDate: string;
  entries: ArchiveEntry[];
}

export interface DailyMicroLesson {
  id: string;
  title: string;
  stage: string;
  readTime: string;
  points: string[];
  todayAction: string;
}

export type AcademyResourceCategory = 'official' | 'creator' | 'media' | 'tool';

export interface AcademyResource {
  id: string;
  category: AcademyResourceCategory;
  name: string;
  type: string;
  platform: '小红书' | '虾皮跨境' | '源头找货' | '防骗安全';
  badge?: string;
  howToFind: string;
  url?: string;
  searchHint?: string;
  whyGood: string;
  firstWatch: string;
  freeNote?: string;
}

export interface SeasonPeak {
  name: string;
  daysUntil: number;
  markets: string[];
  phase: string;
}

export interface SelectionMethodInfo {
  title: string;
  summary: string;
  factors: string[];
}

export interface TrendsPayload {
  updatedAt: string;
  seasonTheme: string;
  dailyDigest: string;
  activeSeasonPeaks?: SeasonPeak[];
  selectionMethod?: SelectionMethodInfo | string;
  exchangeRates?: Record<ShopeeMarketCode, number>;
  radarHighlights?: ChannelRadarItem[];
  dailyMicroLessons?: DailyMicroLesson[];
  products: TrendProduct[];
}

export interface BasketItem {
  productId: string;
  productName: string;
  image?: string;
  category: ProductCategory;
  costPrice: number;
  sellPrice: number;
  weightGrams: number;
  status: BasketStatus;
  note: string;
  mainSupplier?: string;
  backupSupplier?: string;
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

export type ServiceCategory =
  | 'presale'
  | 'pricing'
  | 'shipping'
  | 'aftersales'
  | 'shopee_tw'
  | 'shopee_sea';

export interface ServiceScript {
  id: string;
  platform: 'xiaohongshu' | 'shopee';
  category: ServiceCategory;
  scene: string;
  zhText: string;
  twText?: string;
  enText?: string;
  zhGlossary?: string;
}

export type MainTab = 'trends' | 'sourcing' | 'copywriting' | 'academy';
