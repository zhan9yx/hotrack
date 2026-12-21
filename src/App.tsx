import { useCallback, useEffect, useMemo, useState } from 'react';
import { BookOpen, Bookmark, Calculator, FileText, Flame, Type } from 'lucide-react';
import { AcademyTab } from './components/AcademyTab';
import { BasketDialog } from './components/BasketDialog';
import { CopywritingTab } from './components/CopywritingTab';
import { ProductDetailDialog } from './components/ProductDetailDialog';
import { SourcingTab } from './components/SourcingTab';
import { TrendsTab } from './components/TrendsTab';
import { useLocalStorage } from './hooks/useLocalStorage';
import type { ArchiveIndex, BasketItem, MainTab, TrendProduct, TrendsPayload } from './types';

const TAB_META: Array<{ id: MainTab; label: string; title: string }> = [
  { id: 'trends', label: '今日选品', title: '今日选品早晚报 | 好货风向标' },
  { id: 'sourcing', label: '找货算账', title: '找货算账工作台 | 好货风向标' },
  { id: 'copywriting', label: '一键写文案', title: '一键写文案与客服话术 | 好货风向标' },
  { id: 'academy', label: '开店学堂', title: '开店学堂 | 好货风向标' },
];

export function App() {
  const [activeTab, setActiveTab] = useState<MainTab>('trends');
  const [latestTrends, setLatestTrends] = useState<TrendsPayload | null>(null);
  const [archiveIndex, setArchiveIndex] = useState<ArchiveIndex | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>('');
  const [archiveCache, setArchiveCache] = useState<Record<string, TrendsPayload>>({});
  const [archiveLoading, setArchiveLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isScrolled, setIsScrolled] = useState(false);
  const [academySyncVersion, setAcademySyncVersion] = useState(0);

  const [largeFont, setLargeFont] = useLocalStorage<boolean>('hotrack_large_font_v1', false);
  const [basket, setBasket] = useLocalStorage<BasketItem[]>('hotrack_basket_v1', []);

  const [detailProduct, setDetailProduct] = useState<TrendProduct | null>(null);
  const [basketOpen, setBasketOpen] = useState(false);
  const [calcPrefill, setCalcPrefill] = useState<TrendProduct | null>(null);
  const [copyPrefillId, setCopyPrefillId] = useState<string | null>(null);
  const [toast, setToast] = useState<string>('');

  useEffect(() => {
    let active = true;
    const trendsReq = fetch('./data/trends.json', { cache: 'no-cache' }).then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json() as Promise<TrendsPayload>;
    });
    const archiveReq = fetch('./data/archive/index.json', { cache: 'no-cache' }).then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.json() as Promise<ArchiveIndex>;
    });

    Promise.allSettled([trendsReq, archiveReq]).then(([trendsRes, archiveRes]) => {
      if (!active) return;
      if (trendsRes.status === 'fulfilled') {
        setLatestTrends(trendsRes.value);
        setLoadError(null);
      } else {
        setLoadError('今日选品数据加载失败，请稍后刷新页面重试。');
      }
      if (archiveRes.status === 'fulfilled' && Array.isArray(archiveRes.value.entries)) {
        setArchiveIndex(archiveRes.value);
        setSelectedDate(archiveRes.value.latestDate || archiveRes.value.entries[0]?.date || '');
      }
    });

    return () => {
      active = false;
    };
  }, []);

  const isViewingArchive = Boolean(
    archiveIndex && selectedDate && selectedDate !== archiveIndex.latestDate,
  );

  const activeTrends = useMemo(() => {
    if (isViewingArchive && archiveCache[selectedDate]) {
      return archiveCache[selectedDate];
    }
    return latestTrends;
  }, [isViewingArchive, archiveCache, selectedDate, latestTrends]);

  useEffect(() => {
    document.documentElement.dataset.fontScale = largeFont ? 'large' : 'standard';
  }, [largeFont]);

  useEffect(() => {
    const meta = TAB_META.find((t) => t.id === activeTab);
    if (meta) {
      document.title = meta.title;
    }
  }, [activeTab]);

  useEffect(() => {
    const onScroll = () => setIsScrolled(window.scrollY > 8);
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const notify = useCallback((message: string) => {
    setToast(message);
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(''), 3400);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const basketIds = useMemo(() => new Set(basket.map((b) => b.productId)), [basket]);

  const handleToggleBasket = useCallback(
    (product: TrendProduct) => {
      setBasket((prev) => {
        const exists = prev.some((it) => it.productId === product.id);
        if (exists) {
          notify(`已将“${product.name}”移出选品篮`);
          return prev.filter((it) => it.productId !== product.id);
        }
        notify(`已收藏“${product.name}”到我的选品篮`);
        return [
          {
            productId: product.id,
            productName: product.name,
            image: product.image,
            category: product.category,
            costPrice: product.costMax,
            sellPrice: product.suggestedPrice,
            weightGrams: product.weightGrams,
            status: 'watching',
            note: '',
            addedAt: new Date().toISOString().slice(0, 10),
          },
          ...prev,
        ];
      });
    },
    [notify, setBasket],
  );

  const handleSaveCalculatedToBasket = useCallback(
    (product: TrendProduct, costPrice: number, sellPrice: number) => {
      setBasket((prev) => {
        const idx = prev.findIndex((it) => it.productId === product.id);
        if (idx >= 0) {
          const copy = [...prev];
          copy[idx] = {
            ...copy[idx],
            image: product.image,
            costPrice,
            sellPrice,
            status: 'calculated',
          };
          return copy;
        }
        return [
          {
            productId: product.id,
            productName: product.name,
            image: product.image,
            category: product.category,
            costPrice,
            sellPrice,
            weightGrams: product.weightGrams,
            status: 'calculated',
            note: '',
            addedAt: new Date().toISOString().slice(0, 10),
          },
          ...prev,
        ];
      });
      notify(`已把“${product.name}”的核算报价存入选品篮`);
    },
    [notify, setBasket],
  );

  const handleUpdateBasketItem = useCallback(
    (productId: string, patch: Partial<BasketItem>) => {
      setBasket((prev) =>
        prev.map((it) => (it.productId === productId ? { ...it, ...patch } : it)),
      );
    },
    [setBasket],
  );

  const handleRemoveBasketItem = useCallback(
    (productId: string) => {
      setBasket((prev) => prev.filter((it) => it.productId !== productId));
      notify('已从选品篮移出该商品');
    },
    [notify, setBasket],
  );

  const handleSelectDate = useCallback(
    async (date: string) => {
      if (!archiveIndex || date === archiveIndex.latestDate) {
        setSelectedDate(archiveIndex?.latestDate ?? '');
        return;
      }
      if (archiveCache[date]) {
        setSelectedDate(date);
        return;
      }
      const entry = archiveIndex.entries.find((e) => e.date === date);
      if (!entry) return;
      setArchiveLoading(true);
      try {
        const res = await fetch(entry.file, { cache: 'no-cache' });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const payload = (await res.json()) as TrendsPayload;
        setArchiveCache((prev) => ({ ...prev, [date]: payload }));
        setSelectedDate(date);
        notify(`已切换至 ${date} 历史选品存档（共 ${payload.products.length} 款）`);
      } catch {
        notify(`未能读取 ${date} 存档，请稍后重试`);
      } finally {
        setArchiveLoading(false);
      }
    },
    [archiveIndex, archiveCache, notify],
  );

  const handleRestoreBackup = useCallback(
    (payload: {
      basket: BasketItem[];
      doneLessons: string[];
      dailyCheck: Record<string, string[]>;
    }) => {
      setBasket(payload.basket);
      try {
        window.localStorage.setItem('hotrack_done_lessons_v1', JSON.stringify(payload.doneLessons));
        window.localStorage.setItem('hotrack_daily_check_v1', JSON.stringify(payload.dailyCheck));
      } catch {
        // Ignore storage quota errors gracefully
      }
      setAcademySyncVersion((v) => v + 1);
      const dayCount = Object.values(payload.dailyCheck).reduce(
        (sum, arr) => sum + (Array.isArray(arr) ? arr.length : 0),
        0,
      );
      notify(
        `已恢复备份：${payload.basket.length} 件选品、${payload.doneLessons.length} 步课程与 ${dayCount} 条打卡`,
      );
    },
    [notify, setBasket],
  );

  const handleJumpToCalculator = (product: TrendProduct) => {
    setCalcPrefill(product);
    setActiveTab('sourcing');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleJumpToCopywriting = (product: TrendProduct) => {
    setCopyPrefillId(product.id);
    setActiveTab('copywriting');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleOpenCalculatorFromBasket = (item: BasketItem) => {
    const found =
      activeTrends?.products.find((p) => p.id === item.productId) ??
      latestTrends?.products.find((p) => p.id === item.productId) ??
      null;
    setCalcPrefill(found);
    setActiveTab('sourcing');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleOpenCopywritingFromBasket = (productId: string) => {
    setCopyPrefillId(productId);
    setActiveTab('copywriting');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const navIcon = (id: MainTab) => {
    switch (id) {
      case 'trends':
        return <Flame size={18} aria-hidden="true" />;
      case 'sourcing':
        return <Calculator size={18} aria-hidden="true" />;
      case 'copywriting':
        return <FileText size={18} aria-hidden="true" />;
      case 'academy':
        return <BookOpen size={18} aria-hidden="true" />;
    }
  };

  return (
    <>
      <a href="#main-heading" className="skip-link visually-hidden">
        跳到主要内容
      </a>

      <header className={`site-header ${isScrolled ? 'is-scrolled' : ''}`}>
        <div className="header-inner">
          <a
            href="#top"
            className="brand-mark"
            onClick={(e) => {
              e.preventDefault();
              setActiveTab('trends');
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
          >
            <svg
              className="brand-icon"
              viewBox="0 0 64 64"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              aria-hidden="true"
            >
              <rect width="64" height="64" rx="15" fill="#1D1D1F" />
              <path
                d="M17 44L29 23l9 12 9-15"
                stroke="#0071E3"
                strokeWidth="5.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <circle cx="47" cy="20" r="4.5" fill="#FFFFFF" />
            </svg>
            <span className="brand-title">好货风向标</span>
          </a>

          <nav className="desktop-nav" aria-label="主导航">
            {TAB_META.map((tab) => (
              <button
                key={tab.id}
                type="button"
                className="nav-tab"
                aria-current={activeTab === tab.id ? 'page' : undefined}
                onClick={() => {
                  if (tab.id === 'sourcing' && activeTab !== 'sourcing') {
                    setCalcPrefill(null);
                  }
                  setActiveTab(tab.id);
                  window.scrollTo({ top: 0, behavior: 'smooth' });
                }}
              >
                {navIcon(tab.id)}
                <span>{tab.label}</span>
              </button>
            ))}
          </nav>

          <div className="header-actions">
            <button
              type="button"
              className="utility-btn"
              aria-pressed={largeFont}
              onClick={() => {
                setLargeFont((prev) => !prev);
                notify(!largeFont ? '已开启大字模式，看字更轻松' : '已切回标准字号');
              }}
            >
              <Type size={17} aria-hidden="true" />
              <span>{largeFont ? '大字已开' : '大字模式'}</span>
            </button>

            <button
              type="button"
              className="basket-trigger tabular"
              onClick={() => setBasketOpen(true)}
            >
              <Bookmark size={17} aria-hidden="true" />
              <span>选品篮 ({basket.length})</span>
            </button>
          </div>
        </div>
      </header>

      <main className="main-shell">
        {loadError ? (
          <div className="panel-surface" role="alert">
            <h1 id="main-heading" className="page-title">
              数据加载遇到一点小问题
            </h1>
            <p className="page-subtitle">{loadError}</p>
          </div>
        ) : !activeTrends ? (
          <div className="panel-surface">
            <h1 id="main-heading" className="page-title">
              正在为您打开今日选品早晚报
            </h1>
            <p className="page-subtitle">请稍等两秒钟，最新好货马上呈现。</p>
          </div>
        ) : (
          <>
            {activeTab === 'trends' && (
              <TrendsTab
                data={activeTrends}
                basketIds={basketIds}
                archiveIndex={archiveIndex}
                selectedDate={selectedDate}
                isViewingArchive={isViewingArchive}
                archiveLoading={archiveLoading}
                onSelectDate={handleSelectDate}
                onSelectProduct={setDetailProduct}
                onToggleBasket={handleToggleBasket}
              />
            )}
            {activeTab === 'sourcing' && (
              <SourcingTab
                key={calcPrefill?.id ?? 'default-calc'}
                products={activeTrends.products}
                exchangeRates={activeTrends.exchangeRates}
                prefillProduct={calcPrefill}
                onSaveCalculatedToBasket={handleSaveCalculatedToBasket}
                onNotify={notify}
              />
            )}
            {activeTab === 'copywriting' && (
              <CopywritingTab
                key={copyPrefillId ?? 'default-copy'}
                products={activeTrends.products}
                initialProductId={copyPrefillId}
                onNotify={notify}
              />
            )}
            {activeTab === 'academy' && (
              <AcademyTab
                key={academySyncVersion}
                dailyMicroLessons={activeTrends.dailyMicroLessons}
                onNotify={notify}
              />
            )}
          </>
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <span>好货风向标 · 轻简电商选品与运营工作台</span>
          <span>每晚更新当季选品与学习微课 · 收藏与学习进度自动保存在本机</span>
        </div>
      </footer>

      <nav className="mobile-bottom-nav" aria-label="手机底部快捷导航">
        {TAB_META.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className="mobile-nav-btn"
            aria-current={activeTab === tab.id ? 'page' : undefined}
            onClick={() => {
              if (tab.id === 'sourcing' && activeTab !== 'sourcing') {
                setCalcPrefill(null);
              }
              setActiveTab(tab.id);
              window.scrollTo({ top: 0, behavior: 'smooth' });
            }}
          >
            {navIcon(tab.id)}
            <span>{tab.label}</span>
          </button>
        ))}
      </nav>

      <ProductDetailDialog
        product={detailProduct}
        isSaved={detailProduct ? basketIds.has(detailProduct.id) : false}
        onClose={() => setDetailProduct(null)}
        onToggleBasket={handleToggleBasket}
        onJumpToCalculator={handleJumpToCalculator}
        onJumpToCopywriting={handleJumpToCopywriting}
        onNotify={notify}
      />

      <BasketDialog
        open={basketOpen}
        items={basket}
        onClose={() => setBasketOpen(false)}
        onUpdateItem={handleUpdateBasketItem}
        onRemoveItem={handleRemoveBasketItem}
        onOpenCalculator={handleOpenCalculatorFromBasket}
        onOpenCopywriting={handleOpenCopywritingFromBasket}
        onRestoreBackup={handleRestoreBackup}
        onNotify={notify}
      />

      <div aria-live="polite" aria-atomic="true">
        {toast ? <div className="toast-banner">{toast}</div> : null}
      </div>
    </>
  );
}
export default App;
