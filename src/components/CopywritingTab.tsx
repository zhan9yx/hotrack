import { useEffect, useMemo, useState } from 'react';
import { Copy, RotateCcw, Search, X } from 'lucide-react';
import { SERVICE_SCRIPTS } from '../data/academyData';
import type { ServiceCategory, TrendProduct } from '../types';
import { checkProhibitedWords, copyToClipboard } from '../utils/helpers';
import { CustomSelect } from './CustomSelect';

interface CopywritingTabProps {
  products: TrendProduct[];
  initialProductId: string | null;
  onNotify: (msg: string) => void;
}

type CopySubTab = 'listing' | 'service';
type XhsStyle = 'unbox' | 'pain' | 'list';
type ShopeeLang = 'en' | 'tw';
type ServiceFilter = 'all' | ServiceCategory;

const XHS_STYLES: ReadonlyArray<readonly [XhsStyle, string]> = [
  ['unbox', '真实开箱分享'],
  ['pain', '生活痛点直击'],
  ['list', '清单对比实用派'],
];

const SERVICE_CATEGORY_META: Record<ServiceCategory, { label: string; badge: string }> = {
  presale: { label: '售前咨询', badge: '小红书 · 售前咨询' },
  pricing: { label: '议价与凑单', badge: '小红书 · 议价与凑单' },
  shipping: { label: '发货与物流', badge: '小红书 · 发货与物流' },
  aftersales: { label: '售后与退换', badge: '小红书 · 售后与退换' },
  shopee_tw: { label: '虾皮台湾繁体', badge: '虾皮台湾站 · 繁体' },
  shopee_sea: { label: '虾皮东南亚英语', badge: '虾皮东南亚 · 英语' },
};

const SERVICE_CATEGORY_ORDER: ServiceCategory[] = [
  'presale',
  'pricing',
  'shipping',
  'aftersales',
  'shopee_tw',
  'shopee_sea',
];

const TW_TERM_MAP: ReadonlyArray<readonly [string, string]> = [
  ['空气炸锅', '氣炸鍋'],
  ['性价比', 'CP值'],
  ['魔术贴', '魔鬼氈'],
  ['洗手池', '流理台'],
  ['利是封', '紅包袋'],
  ['红包', '紅包'],
  ['质量', '品質'],
  ['发货', '出貨'],
  ['包邮', '免運'],
  ['硅胶', '矽膠'],
  ['鼠标', '滑鼠'],
  ['桌面', '桌面'],
];

const TW_SHIPPING_FOOTER = `【出貨與購物提醒】
• 海外跨境出貨，下單後約 1 到 2 個工作天寄至蝦皮轉運倉，超取／店到店通常 5 到 10 天送達，有急用請先評估時間。
• 依台灣海關規定，海外包裹需完成【EZ WAY 易利委】實名認證才能放行。
• 收到商品有任何狀況，請先聊聊傳照片給我們，或於訂單頁點【退貨／退款】由蝦皮保障款項。`;

const SEA_SHIPPING_LINE_EN =
  'Overseas shipping: packed in 1-2 working days, est. 5-10 days delivery.';
const SEA_SHIPPING_LINE_ZH = '海外发货：1 到 2 个工作日内打包送仓，预计 5 到 10 天送达。';

function trimEndPunct(text: string): string {
  return text.trim().replace(/[。！!；;，,]+$/u, '');
}

function ensureSentenceEnd(text: string): string {
  const cleaned = text.trim();
  if (!cleaned) return '';
  return /[。！!？?]$/u.test(cleaned) ? cleaned : `${cleaned}。`;
}

function normalizeToTw(text: string): string {
  let out = text;
  for (const [sc, tc] of TW_TERM_MAP) {
    out = out.split(sc).join(tc);
  }
  return out;
}

function parseGlossary(glossary?: string): string[] {
  if (!glossary) return [];
  return glossary
    .split('·')
    .map((part) => part.trim())
    .filter(Boolean);
}

function buildXhsDraft(product: TrendProduct, style: XhsStyle): string {
  const { title, points, hashtags } = product.xhsTemplate;
  const hooks = product.copyDrafts?.xhsHooks;
  const p0 = trimEndPunct(points[0] ?? '材质厚实，日常拿取顺手');
  const p1 = trimEndPunct(points[1] ?? '细节做工干净，尺寸标注清楚');
  const p2 = points[2] ? trimEndPunct(points[2]) : '';
  const tagLine = hashtags.join(' ');
  const priceText = `¥${product.suggestedPrice}`;

  if (hooks) {
    const unbox = ensureSentenceEnd(hooks.unbox);
    const pain = ensureSentenceEnd(hooks.pain);
    const caveat = ensureSentenceEnd(hooks.caveat);

    if (style === 'pain') {
      return `${title}

${pain}

换成这款${product.name}后，${p0}${p1 ? `，${p1}` : ''}。
下单前先说清楚：${caveat}

平时入手大概 ${priceText}，拿不准自家尺寸或型号的朋友可以直接留言核对。

${tagLine}`;
    }

    if (style === 'list') {
      const detailLines = [
        `· 实用点：${p0}`,
        `· 细节：${p1}`,
        p2 ? `· 适用场景：${p2}` : null,
        `· 参考价：约 ${priceText}`,
        `· 使用提醒：${trimEndPunct(hooks.caveat)}`,
      ]
        .filter(Boolean)
        .join('\n');

      return `${product.name}实话清单

${unbox}

${detailLines}

没有多余花哨功能，就是把日常顺手这件事做扎实。有疑问评论区直接问。

${tagLine}`;
    }

    return `${title}

${unbox}

用下来这几点挺实在：${p0}，${p1}${p2 ? `，${p2}` : ''}。
${caveat}

参考价约 ${priceText}，想看颜色和尺寸直接点左下角商品卡。

${tagLine}`;
  }

  // Graceful fallback for archive entries without copyDrafts (never leak seller pitfallTip)
  if (style === 'pain') {
    return `${title}

平时碰到小地方难归置、手边缺一件顺手工具时，才觉得这种朴实小物确实用得上。
这款${product.name}的重点很直白：${p0}；${p1}${p2 ? `；${p2}` : ''}。

参考价约 ${priceText}，下单前可以先核对一下要摆放的位置和尺寸。

${tagLine}`;
  }

  if (style === 'list') {
    const detailLines = [
      `· 品类：${product.subCategory}`,
      `· 亮点：${p0}`,
      `· 细节：${p1}`,
      p2 ? `· 补充：${p2}` : null,
      `· 参考价：约 ${priceText}`,
    ]
      .filter(Boolean)
      .join('\n');

    return `${product.name}使用清单

${detailLines}

建议结合自家常用尺寸按需挑选，有问题随时在评论区沟通。

${tagLine}`;
  }

  return `${title}

刚把这款${product.name}拆开用了几天，整体手感比想象中稳。
${p0}，${p1}${p2 ? `，${p2}` : ''}。

参考价约 ${priceText}，想看实拍尺寸和规格点左下角商品卡，有疑问留言我回。

${tagLine}`;
}

function buildCustomXhsDraft(
  style: XhsStyle,
  rawName: string,
  rawHighlight: string,
  rawCaveat: string,
  rawPrice: string,
): string {
  const name = rawName.trim() || '这款日用小物';
  const highlight = trimEndPunct(rawHighlight) || '尺寸顺手、用起来不占地，日常频率高';
  const caveat = rawCaveat.trim() ? ensureSentenceEnd(rawCaveat) : '';
  const priceText = rawPrice.trim() ? `约 ¥${rawPrice.trim()}` : '按实际定价填写';
  const tags = '#居家日用 #实用好物 #生活记录 #好物分享 #真实体验';

  if (style === 'pain') {
    return `原来总觉得这块地方顺不顺手差一点，试了这个${name}后确实利索不少

平时用着别扭的小事，换成顺手的工具就省很多功夫。这款${name}我主要看中：${highlight}。
${caveat ? `下单前也提个醒：${caveat}\n` : ''}参考价：${priceText}，拿不准适不适配自己家情况可以先留言核对。

${tags}`;
  }

  if (style === 'list') {
    const lines = [
      `· 商品：${name}`,
      `· 实用点：${highlight}`,
      `· 参考价：${priceText}`,
      caveat ? `· 适用提醒：${trimEndPunct(caveat)}` : null,
    ]
      .filter(Boolean)
      .join('\n');

    return `${name}要点整理

${lines}

功能不多但用得勤，需要核对细节或尺寸的朋友评论区直接问。

${tags}`;
  }

  return `近期用得比较顺手的小物：${name}

拆开用了几天，整体做工和预期差不多，${highlight}。
${caveat ? `${caveat}\n` : ''}参考价：${priceText}，有想了解细节或使用场景的朋友可以直接问我。

${tags}`;
}

function buildTaiwanPack(product: TrendProduct): {
  title: string;
  body: string;
  fullText: string;
} {
  const title = product.shopeeTemplate.titleTw?.trim()
    ? product.shopeeTemplate.titleTw.trim()
    : `${normalizeToTw(product.name)}（海外出貨）`;
  const bullets = product.shopeeTemplate.bullets
    .map((b, idx) => `${idx + 1}. ${normalizeToTw(b.zh)}`)
    .join('\n');
  const twNote = product.copyDrafts?.twNote?.trim();

  const sections = [`【商品亮點】\n${bullets}`];
  if (twNote) {
    sections.push(`【使用提醒】\n${twNote}`);
  }
  sections.push(TW_SHIPPING_FOOTER);

  const body = sections.join('\n\n');
  return {
    title,
    body,
    fullText: `${title}\n\n${body}`,
  };
}

function buildSeaPack(product: TrendProduct): {
  title: string;
  bodyEn: string;
  fullText: string;
} {
  const title = product.shopeeTemplate.titleEn.trim();
  const bulletLines = product.shopeeTemplate.bullets.map((b) => `• ${b.en.trim()}`).join('\n');
  const seaNote = product.copyDrafts?.seaNote?.trim();

  const sections = [bulletLines];
  if (seaNote) {
    sections.push(`Note: ${seaNote}`);
  }
  sections.push(SEA_SHIPPING_LINE_EN);

  const bodyEn = sections.join('\n\n');
  return {
    title,
    bodyEn,
    fullText: `${title}\n\n${bodyEn}`,
  };
}

export function CopywritingTab({ products, initialProductId, onNotify }: CopywritingTabProps) {
  const [subTab, setSubTab] = useState<CopySubTab>('listing');
  const [selectedId, setSelectedId] = useState<string>(
    initialProductId ?? products[0]?.id ?? 'custom',
  );
  const [xhsStyle, setXhsStyle] = useState<XhsStyle>('unbox');
  const [shopeeLang, setShopeeLang] = useState<ShopeeLang>('en');

  const [serviceFilter, setServiceFilter] = useState<ServiceFilter>('all');
  const [serviceQuery, setServiceQuery] = useState('');

  // Custom product inputs start blank with clear placeholders so users can type right away
  const [customName, setCustomName] = useState('');
  const [customHighlight, setCustomHighlight] = useState('');
  const [customCaveat, setCustomCaveat] = useState('');
  const [customPrice, setCustomPrice] = useState('');

  const selectedProduct = useMemo(
    () => products.find((p) => p.id === selectedId) ?? null,
    [products, selectedId],
  );

  const generatedXhs = useMemo(() => {
    if (selectedProduct) {
      return buildXhsDraft(selectedProduct, xhsStyle);
    }
    return buildCustomXhsDraft(xhsStyle, customName, customHighlight, customCaveat, customPrice);
  }, [selectedProduct, xhsStyle, customName, customHighlight, customCaveat, customPrice]);

  const [editableDraft, setEditableDraft] = useState<string>(generatedXhs);

  useEffect(() => {
    setEditableDraft(generatedXhs);
  }, [generatedXhs]);

  const isDraftModified = editableDraft !== generatedXhs;
  const prohibitedMatches = useMemo(() => checkProhibitedWords(editableDraft), [editableDraft]);

  const productOptions = useMemo(
    () => [
      ...products.map((p) => ({
        value: p.id,
        label: p.name,
        hint: `${p.subCategory} · 建议售价 ¥${p.suggestedPrice}`,
      })),
      { value: 'custom', label: '自己输入一件新商品生成文案', hint: '支持实时检测违禁敏感词' },
    ],
    [products],
  );

  const categoryCounts = useMemo(() => {
    const counts: Record<ServiceFilter, number> = {
      all: SERVICE_SCRIPTS.length,
      presale: 0,
      pricing: 0,
      shipping: 0,
      aftersales: 0,
      shopee_tw: 0,
      shopee_sea: 0,
    };
    for (const s of SERVICE_SCRIPTS) {
      counts[s.category] += 1;
    }
    return counts;
  }, []);

  const activeScripts = useMemo(() => {
    const q = serviceQuery.trim().toLowerCase();
    return SERVICE_SCRIPTS.filter((s) => {
      if (serviceFilter !== 'all' && s.category !== serviceFilter) return false;
      if (!q) return true;
      return (
        s.scene.toLowerCase().includes(q) ||
        s.zhText.toLowerCase().includes(q) ||
        (s.twText && s.twText.toLowerCase().includes(q)) ||
        (s.enText && s.enText.toLowerCase().includes(q)) ||
        (s.zhGlossary && s.zhGlossary.toLowerCase().includes(q))
      );
    });
  }, [serviceFilter, serviceQuery]);

  const handleCopy = async (text: string, label: string) => {
    const ok = await copyToClipboard(text);
    onNotify(ok ? `已复制“${label}”，直接去小红书或虾皮后台粘贴即可` : '复制失败，请手动选中复制');
  };

  const twPack = selectedProduct ? buildTaiwanPack(selectedProduct) : null;
  const seaPack = selectedProduct ? buildSeaPack(selectedProduct) : null;

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            一键写文案与客服话术
          </h1>
          <p className="page-subtitle">
            内置广告法违禁词自动体检，小红书可切 3 种自然表达，虾皮支持台湾繁体与东南亚英文双语对照。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>防扣分、零英语</strong>
          <span>每一句外文与繁体旁都附大白话中文说明</span>
        </div>
      </section>

      <div className="sub-tablist" role="tablist" aria-label="文案与客服模块切换">
        <button
          type="button"
          role="tab"
          id="tab-listing"
          className="sub-tab"
          aria-selected={subTab === 'listing'}
          onClick={() => setSubTab('listing')}
        >
          商品上架文案
        </button>
        <button
          type="button"
          role="tab"
          id="tab-service"
          className="sub-tab"
          aria-selected={subTab === 'service'}
          onClick={() => setSubTab('service')}
        >
          客服话术（{SERVICE_SCRIPTS.length} 条）
        </button>
      </div>

      {subTab === 'listing' ? (
        <div role="tabpanel" aria-labelledby="tab-listing">
          <div className="panel-surface" style={{ marginBlockEnd: '1.5rem' }}>
            <CustomSelect
              label="先挑一件准备上架的商品"
              value={selectedId}
              options={productOptions}
              onChange={setSelectedId}
            />
          </div>

          {selectedProduct ? (
            <div className="workspace-split">
              <section className="panel-surface">
                <div className="copy-heading-row">
                  <h2 className="section-heading">小红书图文笔记</h2>
                  {selectedProduct.copyDrafts && (
                    <span className="custom-draft-badge">已按今日商品定制</span>
                  )}
                </div>
                <p className="field-hint" style={{ marginBlockEnd: '0.9rem' }}>
                  挑一种顺口的表达方式，下面文字可以直接改字，系统会实时检查有没有易扣分的敏感词。
                </p>

                <div className="segmented-control" role="radiogroup" aria-label="选择小红书笔记风格">
                  {XHS_STYLES.map(([val, label]) => (
                    <label key={val} className="segmented-option">
                      <input
                        type="radio"
                        name="xhs-style"
                        checked={xhsStyle === val}
                        onChange={() => setXhsStyle(val)}
                      />
                      <span>{label}</span>
                    </label>
                  ))}
                </div>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <span className="copy-box-title tabular">
                      当前字数：{editableDraft.length} 字
                    </span>
                    <div className="copy-action-row">
                      {isDraftModified && (
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => setEditableDraft(generatedXhs)}
                        >
                          <RotateCcw size={16} aria-hidden="true" />
                          恢复默认
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleCopy(editableDraft, '整篇小红书笔记')}
                      >
                        <Copy size={17} aria-hidden="true" />
                        一键复制整篇笔记
                      </button>
                    </div>
                  </div>
                  <label htmlFor="xhs-editable-draft" className="visually-hidden">
                    可微调的小红书笔记正文
                  </label>
                  <textarea
                    id="xhs-editable-draft"
                    className="field-textarea copy-draft-textarea"
                    value={editableDraft}
                    onChange={(e) => setEditableDraft(e.target.value)}
                  />

                  <div
                    role="status"
                    aria-live="polite"
                    className={`guard-banner ${
                      prohibitedMatches.length === 0 ? 'is-safe' : 'is-warn'
                    }`}
                  >
                    {prohibitedMatches.length === 0 ? (
                      <span>违禁词体检通过：未发现常见易扣分敏感词，可以放心发布。</span>
                    ) : (
                      <div>
                        <strong>发现 {prohibitedMatches.length} 处易扣分敏感词，建议修改后再发：</strong>
                        <ul style={{ paddingInlineStart: '1.2rem', marginBlockStart: '0.35rem' }}>
                          {prohibitedMatches.map((m) => (
                            <li key={m.word}>
                              「{m.word}」建议：{m.suggestion}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </div>
              </section>

              <section className="panel-surface">
                <h2 className="section-heading">虾皮（Shopee）零英语上架包</h2>
                <p className="field-hint" style={{ marginBlockEnd: '0.9rem' }}>
                  推荐站点：{selectedProduct.shopeeTemplate.targetMarkets.join('、')}
                </p>

                <div className="segmented-control" role="radiogroup" aria-label="选择虾皮站点语言">
                  <label className="segmented-option">
                    <input
                      type="radio"
                      name="shopee-lang"
                      checked={shopeeLang === 'en'}
                      onChange={() => setShopeeLang('en')}
                    />
                    <span>东南亚英文（SG/MY/PH）</span>
                  </label>
                  <label className="segmented-option">
                    <input
                      type="radio"
                      name="shopee-lang"
                      checked={shopeeLang === 'tw'}
                      onChange={() => setShopeeLang('tw')}
                    />
                    <span>中国台湾站（繁体中文）</span>
                  </label>
                </div>

                {shopeeLang === 'en' && seaPack ? (
                  <>
                    <div className="copy-box-actions-bar">
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleCopy(seaPack.fullText, '完整英文上架说明')}
                      >
                        <Copy size={17} aria-hidden="true" />
                        复制完整英文上架说明
                      </button>
                      <button
                        type="button"
                        className="inline-link-btn"
                        onClick={() => handleCopy(seaPack.bodyEn, '英文详情正文')}
                      >
                        <Copy size={16} aria-hidden="true" />
                        仅复制详情正文
                      </button>
                    </div>

                    <div className="copy-box">
                      <div className="copy-box-head">
                        <h3 className="copy-box-title tabular">
                          海外标题（{seaPack.title.length} 字符）
                        </h3>
                        <button
                          type="button"
                          className="btn-dark"
                          onClick={() => handleCopy(seaPack.title, '虾皮英文标题')}
                        >
                          <Copy size={17} aria-hidden="true" />
                          复制英文标题
                        </button>
                      </div>
                      <p className="bilingual-en copy-primary-text" lang="en">
                        {seaPack.title}
                      </p>
                      <p className="bilingual-zh-sub">
                        中文解释：{selectedProduct.shopeeTemplate.titleZhExplain}
                      </p>
                    </div>

                    <div className="copy-box">
                      <div className="copy-box-head">
                        <h3 className="copy-box-title">商品详情卖点与跨境说明</h3>
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => {
                            const allEn = selectedProduct.shopeeTemplate.bullets
                              .map((b) => `• ${b.en}`)
                              .join('\n');
                            handleCopy(allEn, '虾皮英文卖点');
                          }}
                        >
                          <Copy size={16} aria-hidden="true" />
                          仅复制卖点
                        </button>
                      </div>
                      <ul className="bilingual-list" role="list">
                        {selectedProduct.shopeeTemplate.bullets.map((b, idx) => (
                          <li key={idx} className="bilingual-item">
                            <p className="bilingual-en copy-primary-text" lang="en">
                              • {b.en}
                            </p>
                            <p className="bilingual-zh-sub">中文：{b.zh}</p>
                          </li>
                        ))}
                      </ul>

                      {selectedProduct.copyDrafts?.seaNote && (
                        <div className="shopee-extra-note">
                          <p className="bilingual-en copy-primary-text" lang="en">
                            Note: {selectedProduct.copyDrafts.seaNote}
                          </p>
                          <p className="bilingual-zh-sub">
                            中文：{selectedProduct.copyDrafts.seaNoteZh}
                          </p>
                        </div>
                      )}

                      <div className="shopee-shipping-note">
                        <p className="bilingual-en copy-primary-text" lang="en">
                          {SEA_SHIPPING_LINE_EN}
                        </p>
                        <p className="bilingual-zh-sub">中文：{SEA_SHIPPING_LINE_ZH}</p>
                      </div>
                    </div>
                  </>
                ) : (
                  twPack && (
                    <>
                      <div className="copy-box-actions-bar">
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={() => handleCopy(twPack.fullText, '完整繁体上架文案')}
                        >
                          <Copy size={17} aria-hidden="true" />
                          复制完整繁体上架文案
                        </button>
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => handleCopy(twPack.title, '台湾站繁体标题')}
                        >
                          <Copy size={16} aria-hidden="true" />
                          仅复制标题
                        </button>
                      </div>

                      <div className="copy-box">
                        <div className="copy-box-head">
                          <h3 className="copy-box-title">台湾站繁体标题（如实标注海外出货）</h3>
                        </div>
                        <p className="copy-pre" lang="zh-Hant">
                          {twPack.title}
                        </p>
                      </div>

                      <div className="copy-box">
                        <div className="copy-box-head">
                          <h3 className="copy-box-title">详情卖点与跨境提醒</h3>
                          <button
                            type="button"
                            className="inline-link-btn"
                            onClick={() => handleCopy(twPack.body, '台湾站详情正文')}
                          >
                            <Copy size={16} aria-hidden="true" />
                            仅复制正文
                          </button>
                        </div>
                        <pre className="copy-pre" lang="zh-Hant">
                          {twPack.body}
                        </pre>
                      </div>
                    </>
                  )
                )}
              </section>
            </div>
          ) : (
            <div className="workspace-split">
              <section className="panel-surface">
                <h2 className="section-heading">输入自己看中的新商品</h2>
                <p className="field-hint" style={{ marginBlockEnd: '1rem' }}>
                  输入框已留空，直接打字就能实时生成右侧小红书笔记草稿。
                </p>
                <div className="form-stack">
                  <div className="field-group">
                    <label htmlFor="custom-name">商品名称</label>
                    <input
                      id="custom-name"
                      name="customName"
                      type="text"
                      className="field-input"
                      placeholder="例如：免打孔厨房壁挂调味架"
                      value={customName}
                      onChange={(e) => setCustomName(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="custom-highlight">它最实用的一两个特点</label>
                    <textarea
                      id="custom-highlight"
                      name="customHighlight"
                      className="field-textarea"
                      placeholder="例如：不用打孔不伤瓷砖，常用调料瓶一字排开更好拿"
                      value={customHighlight}
                      onChange={(e) => setCustomHighlight(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="custom-caveat">使用提醒或适用边界（选填）</label>
                    <input
                      id="custom-caveat"
                      name="customCaveat"
                      type="text"
                      className="field-input"
                      placeholder="例如：只适配光滑瓷砖，刷漆墙别粘"
                      value={customCaveat}
                      onChange={(e) => setCustomCaveat(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="custom-price">打算卖多少钱（元，选填）</label>
                    <input
                      id="custom-price"
                      name="customPrice"
                      type="text"
                      inputMode="decimal"
                      className="field-input tabular"
                      placeholder="例如：29.9"
                      value={customPrice}
                      onChange={(e) => setCustomPrice(e.target.value)}
                    />
                  </div>
                </div>
              </section>

              <section className="panel-surface">
                <h2 className="section-heading">生成的小红书笔记（附违禁词体检）</h2>
                <p className="field-hint" style={{ marginBlockEnd: '0.9rem' }}>
                  可切换三种自然口吻，并在文本框里直接改字。
                </p>

                <div
                  className="segmented-control"
                  role="radiogroup"
                  aria-label="选择自定义商品笔记风格"
                >
                  {XHS_STYLES.map(([val, label]) => (
                    <label key={val} className="segmented-option">
                      <input
                        type="radio"
                        name="custom-xhs-style"
                        checked={xhsStyle === val}
                        onChange={() => setXhsStyle(val)}
                      />
                      <span>{label}</span>
                    </label>
                  ))}
                </div>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <span className="copy-box-title tabular">
                      当前字数：{editableDraft.length} 字
                    </span>
                    <div className="copy-action-row">
                      {isDraftModified && (
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => setEditableDraft(generatedXhs)}
                        >
                          <RotateCcw size={16} aria-hidden="true" />
                          恢复默认
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleCopy(editableDraft, '自定义商品笔记')}
                      >
                        <Copy size={17} aria-hidden="true" />
                        一键复制全文
                      </button>
                    </div>
                  </div>
                  <label htmlFor="custom-editable-draft" className="visually-hidden">
                    自定义商品小红书笔记
                  </label>
                  <textarea
                    id="custom-editable-draft"
                    className="field-textarea copy-draft-textarea"
                    value={editableDraft}
                    onChange={(e) => setEditableDraft(e.target.value)}
                  />
                  <div
                    role="status"
                    aria-live="polite"
                    className={`guard-banner ${
                      prohibitedMatches.length === 0 ? 'is-safe' : 'is-warn'
                    }`}
                  >
                    {prohibitedMatches.length === 0 ? (
                      <span>违禁词体检通过，未发现常见易扣分敏感词。</span>
                    ) : (
                      <span>
                        发现敏感词：
                        {prohibitedMatches.map((m) => `「${m.word}」${m.suggestion}`).join('；')}
                      </span>
                    )}
                  </div>
                </div>

                <p className="copy-seller-note">
                  配图小提醒：发布时顺手在窗边拍 3 张自然光实物图，补一张尺寸参照会更容易让人放心下单，也能减少买错退货。
                </p>
              </section>
            </div>
          )}
        </div>
      ) : (
        <div role="tabpanel" aria-labelledby="tab-service">
          <search className="cs-filter-toolbar" aria-label="筛选与搜索客服话术">
            <div className="cs-category-pills" role="group" aria-label="筛选客服场景分类">
              <button
                type="button"
                className="cs-pill"
                aria-pressed={serviceFilter === 'all'}
                onClick={() => setServiceFilter('all')}
              >
                全部（{categoryCounts.all}）
              </button>
              {SERVICE_CATEGORY_ORDER.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  className="cs-pill"
                  aria-pressed={serviceFilter === cat}
                  onClick={() => setServiceFilter(cat)}
                >
                  {SERVICE_CATEGORY_META[cat].label}（{categoryCounts[cat]}）
                </button>
              ))}
            </div>

            <div className="cs-search-row">
              <div className="search-input-wrap script-search-wrap">
                <Search size={18} className="search-icon" aria-hidden="true" />
                <label htmlFor="script-search" className="visually-hidden">
                  搜索客服回复场景或关键词
                </label>
                <input
                  id="script-search"
                  name="scriptQuery"
                  type="search"
                  className={`search-input${serviceQuery ? ' has-clear' : ''}`}
                  placeholder="搜场景或词，如 现货、EZ WAY、破损、refund"
                  value={serviceQuery}
                  onChange={(e) => setServiceQuery(e.target.value)}
                  autoCorrect="off"
                  autoCapitalize="none"
                  spellCheck={false}
                />
                {serviceQuery && (
                  <button
                    type="button"
                    className="keyword-clear-btn"
                    aria-label="清空搜索词"
                    onClick={() => setServiceQuery('')}
                  >
                    <X size={15} aria-hidden="true" />
                  </button>
                )}
              </div>
              <p className="cs-result-count tabular" role="status" aria-live="polite">
                共 {activeScripts.length} 条话术
              </p>
            </div>
          </search>

          {activeScripts.length === 0 ? (
            <div className="panel-surface empty-state-card">
              <p>没有找到符合「{serviceQuery.trim()}」的话术。</p>
              <button
                type="button"
                className="inline-link-btn"
                onClick={() => {
                  setServiceFilter('all');
                  setServiceQuery('');
                }}
              >
                清空筛选查看全部 {SERVICE_SCRIPTS.length} 条
              </button>
            </div>
          ) : (
            <ul className="lesson-list" role="list">
              {activeScripts.map((script) => {
                const isTw = script.category === 'shopee_tw';
                const isSea = script.category === 'shopee_sea';
                const glossaryItems = parseGlossary(script.zhGlossary);
                const copyText = isTw
                  ? (script.twText ?? script.zhText)
                  : isSea
                    ? (script.enText ?? script.zhText)
                    : script.zhText;
                const copyBtnLabel = isTw
                  ? '复制繁体回复'
                  : isSea
                    ? '复制英文回复'
                    : '一键复制';

                return (
                  <li key={script.id} className="lesson-item script-card">
                    <div className="copy-box-head">
                      <div className="script-title-group">
                        <span className="script-category-label">
                          {SERVICE_CATEGORY_META[script.category].badge}
                        </span>
                        <h2 className="lesson-title">{script.scene}</h2>
                      </div>
                      <button
                        type="button"
                        className="btn-primary"
                        aria-label={`${copyBtnLabel}：${script.scene}`}
                        onClick={() =>
                          handleCopy(
                            copyText,
                            `${script.scene}${isTw ? '（繁体）' : isSea ? '（英文）' : ''}`,
                          )
                        }
                      >
                        <Copy size={17} aria-hidden="true" />
                        {copyBtnLabel}
                      </button>
                    </div>

                    <div className="script-copy-surface">
                      <p
                        className="copy-pre"
                        lang={isTw ? 'zh-Hant' : isSea ? 'en' : 'zh-CN'}
                      >
                        {copyText}
                      </p>
                    </div>

                    {(isTw || isSea) && (
                      <div className="script-meaning-block">
                        <p className="script-zh-explain">
                          <strong>{isTw ? '简体说明：' : '中文意思：'}</strong>
                          {script.zhText}
                        </p>
                        {glossaryItems.length > 0 && (
                          <div className="script-glossary" aria-label="重点词拆解">
                            <span className="script-glossary-label">词意拆解</span>
                            <div className="script-glossary-chips">
                              {glossaryItems.map((item) => (
                                <span key={item} className="glossary-chip">
                                  {item}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
