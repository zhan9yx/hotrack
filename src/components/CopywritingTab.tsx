import { useEffect, useMemo, useState } from 'react';
import { Copy, Search } from 'lucide-react';
import { SERVICE_SCRIPTS } from '../data/academyData';
import type { TrendProduct } from '../types';
import { checkProhibitedWords, copyToClipboard } from '../utils/helpers';
import { CustomSelect } from './CustomSelect';

interface CopywritingTabProps {
  products: TrendProduct[];
  initialProductId: string | null;
  onNotify: (msg: string) => void;
}

type CopySubTab = 'listing' | 'service';
type XhsStyle = 'warm' | 'contrast' | 'gift';
type ShopeeLang = 'en' | 'tw';

function buildXhsDraft(product: TrendProduct, style: XhsStyle): string {
  const { title, points, hashtags } = product.xhsTemplate;
  if (style === 'contrast') {
    return `${title}

以前家里没用这个之前，总觉得又乱又不顺手，试过好几种办法都不踏实。
最近换上了这款${product.name}，真实用下来太省心了：
1. ${points[0] ?? '拍照展示使用前后对比，一眼就能看出差别'}
2. ${points[1] ?? '近景拍细节与厚实用料，摸着扎实'}
3. ${points[2] ?? '日常顺手拿取，全家人用着都方便'}

算下来才 ¥${product.suggestedPrice} 左右，实在又耐用，需要的朋友点左下角链接直接看！

${hashtags.join(' ')}`;
  }

  if (style === 'gift') {
    return `年底不到 ¥${Math.ceil(product.suggestedPrice)} 的体面实用好礼！${product.name}

快过年了，走亲访友、送同事邻居带份小伴手礼，太贵有负担，选这种家里天天用得上的实用小物最讨喜：
1. ${points[0] ?? '窗边自然光实拍，看着干净又喜庆'}
2. ${points[1] ?? '做工细节清晰展示，拿得出手'}
3. ${points[2] ?? '不挑人也不占地，收到马上就能用'}

${hashtags.join(' ')}`;
  }

  return `${title}

今天在家整理东西，顺手把最近一直在用的${product.name}拍出来分享给大家：
1. ${points[0] ?? '自然光实拍使用场景'}
2. ${points[1] ?? '近距离展示细节和手感'}
3. ${points[2] ?? '分享为什么觉得家里值得备一个'}

价格很实在（约 ¥${product.suggestedPrice}），有问题在评论区问我，看到都会认真回复！

${hashtags.join(' ')}`;
}

function toFriendlyTaiwanCopy(product: TrendProduct): { title: string; body: string } {
  const title =
    product.shopeeTemplate.titleTw ||
    `【台灣現貨感・實用精選】${product.name} 居家好物 ${product.subCategory} 輕巧耐用`;
  const bullets = product.shopeeTemplate.bullets
    .map((b, idx) => `${idx + 1}. ${b.zh}`)
    .join('\n');
  return {
    title,
    body: `【商品亮點】\n${bullets}\n\n【貼心提醒】\n• 下單後 1 到 2 個工作天內安排寄出至官方中轉倉，約 5 到 10 天送達。\n• 收到商品若有疑問請先聊聊聯絡我們，我們一定第一時間為您處理好！`,
  };
}

export function CopywritingTab({ products, initialProductId, onNotify }: CopywritingTabProps) {
  const [subTab, setSubTab] = useState<CopySubTab>('listing');
  const [selectedId, setSelectedId] = useState<string>(
    initialProductId ?? products[0]?.id ?? 'custom',
  );
  const [xhsStyle, setXhsStyle] = useState<XhsStyle>('warm');
  const [shopeeLang, setShopeeLang] = useState<ShopeeLang>('en');

  const [servicePlatform, setServicePlatform] = useState<'xiaohongshu' | 'shopee'>('xiaohongshu');
  const [serviceQuery, setServiceQuery] = useState('');

  // Editable Xiaohongshu draft with real-time prohibited-word guard
  const [customName, setCustomName] = useState('厨房抽拉式调味瓶收纳架');
  const [customHighlight, setCustomHighlight] = useState('免打孔一贴就稳，台面整洁省一半空间');
  const [customPrice, setCustomPrice] = useState('29.9');

  const selectedProduct = useMemo(
    () => products.find((p) => p.id === selectedId) ?? null,
    [products, selectedId],
  );

  const generatedXhs = useMemo(() => {
    if (selectedProduct) {
      return buildXhsDraft(selectedProduct, xhsStyle);
    }
    const name = customName.trim() || '这款居家小好物';
    const hl = customHighlight.trim() || '顺手又实用，全家日常都用得上';
    const price = customPrice.trim() || '29.9';
    return `家里换上这个${name}后，每天做家务省心一半！

以前总觉得这块地方乱糟糟的，找东西费劲。最近换了这个${name}，${hl}。
白天在窗边拍 3 张干净实物图，如实讲清大小和用途就行。
价格很实在（约 ¥${price}），需要的朋友点左下角链接直接看！

#居家好物 #实用小物 #居家收纳 #生活小窍门 #平价好物`;
  }, [selectedProduct, xhsStyle, customName, customHighlight, customPrice]);

  const [editableDraft, setEditableDraft] = useState<string>(generatedXhs);

  useEffect(() => {
    setEditableDraft(generatedXhs);
  }, [generatedXhs]);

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

  const activeScripts = useMemo(() => {
    const q = serviceQuery.trim().toLowerCase();
    return SERVICE_SCRIPTS.filter((s) => {
      if (s.platform !== servicePlatform) return false;
      if (!q) return true;
      return (
        s.scene.toLowerCase().includes(q) ||
        s.zhText.toLowerCase().includes(q) ||
        (s.enText && s.enText.toLowerCase().includes(q))
      );
    });
  }, [servicePlatform, serviceQuery]);

  const handleCopy = async (text: string, label: string) => {
    const ok = await copyToClipboard(text);
    onNotify(ok ? `已复制“${label}”，直接去小红书或虾皮后台粘贴即可` : '复制失败，请手动选中复制');
  };

  const twPack = selectedProduct ? toFriendlyTaiwanCopy(selectedProduct) : null;

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            一键写文案与客服话术
          </h1>
          <p className="page-subtitle">
            内置广告法违禁词自动体检，小红书可切 3 种口吻，虾皮支持台湾繁体与东南亚英文双语对照。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>防扣分、零英语</strong>
          <span>每一句外文旁都附大白话中文翻译</span>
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
          商品上架文案（小红书 + 虾皮双语）
        </button>
        <button
          type="button"
          role="tab"
          id="tab-service"
          className="sub-tab"
          aria-selected={subTab === 'service'}
          onClick={() => setSubTab('service')}
        >
          客服高频万能话术（10 条）
        </button>
      </div>

      {subTab === 'listing' ? (
        <div role="tabpanel" aria-labelledby="tab-listing">
          <div className="panel-surface" style={{ marginBlockEnd: '1.5rem' }}>
            <CustomSelect
              label="先挑一件您准备上架的商品"
              value={selectedId}
              options={productOptions}
              onChange={setSelectedId}
            />
          </div>

          {selectedProduct ? (
            <div className="workspace-split">
              <section className="panel-surface">
                <h2 className="section-heading">小红书图文笔记（可切换风格与微调）</h2>
                <p className="field-hint" style={{ marginBlockEnd: '0.9rem' }}>
                  挑一种您最顺口的表达风格，下面文字可以直接改字，系统会自动帮您检查有没有违禁词。
                </p>

                <div className="segmented-control" role="radiogroup" aria-label="选择小红书笔记风格">
                  {(
                    [
                      ['warm', '暖心居家实测'],
                      ['contrast', '前后痛点对比'],
                      ['gift', '平价送礼安利'],
                    ] as const
                  ).map(([val, label]) => (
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
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => handleCopy(editableDraft, '整篇小红书笔记')}
                    >
                      <Copy size={17} aria-hidden="true" />
                      一键复制整篇笔记
                    </button>
                  </div>
                  <label htmlFor="xhs-editable-draft" className="visually-hidden">
                    可微调的小红书笔记正文
                  </label>
                  <textarea
                    id="xhs-editable-draft"
                    className="field-textarea"
                    style={{ minBlockSize: '260px' }}
                    value={editableDraft}
                    onChange={(e) => setEditableDraft(e.target.value)}
                  />

                  <div
                    className={`guard-banner ${
                      prohibitedMatches.length === 0 ? 'is-safe' : 'is-warn'
                    }`}
                  >
                    {prohibitedMatches.length === 0 ? (
                      <span>违禁词体检通过：未发现“最、第一、根治”等易扣分敏感词，可以放心发布。</span>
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
                    <span>东南亚英文（附中文对照）</span>
                  </label>
                  <label className="segmented-option">
                    <input
                      type="radio"
                      name="shopee-lang"
                      checked={shopeeLang === 'tw'}
                      onChange={() => setShopeeLang('tw')}
                    />
                    <span>中国台湾站（地道繁体）</span>
                  </label>
                </div>

                {shopeeLang === 'en' ? (
                  <>
                    <div className="copy-box">
                      <div className="copy-box-head">
                        <h3 className="copy-box-title tabular">
                          海外标题（{selectedProduct.shopeeTemplate.titleEn.length} 字符）
                        </h3>
                        <button
                          type="button"
                          className="btn-dark"
                          onClick={() =>
                            handleCopy(selectedProduct.shopeeTemplate.titleEn, '虾皮英文标题')
                          }
                        >
                          <Copy size={17} aria-hidden="true" />
                          复制英文标题
                        </button>
                      </div>
                      <p className="bilingual-zh">
                        中文解释：{selectedProduct.shopeeTemplate.titleZhExplain}
                      </p>
                      <p className="bilingual-en" lang="en">
                        {selectedProduct.shopeeTemplate.titleEn}
                      </p>
                    </div>

                    <div className="copy-box">
                      <div className="copy-box-head">
                        <h3 className="copy-box-title">商品详情 3 条卖点</h3>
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
                          复制全部英文卖点
                        </button>
                      </div>
                      <ul className="bilingual-list" role="list">
                        {selectedProduct.shopeeTemplate.bullets.map((b, idx) => (
                          <li key={idx} className="bilingual-item">
                            <p className="bilingual-zh">中文：{b.zh}</p>
                            <p className="bilingual-en" lang="en">
                              {b.en}
                            </p>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </>
                ) : (
                  twPack && (
                    <>
                      <div className="copy-box">
                        <div className="copy-box-head">
                          <h3 className="copy-box-title">台湾站繁体标题</h3>
                          <button
                            type="button"
                            className="btn-dark"
                            onClick={() => handleCopy(twPack.title, '台湾站繁体标题')}
                          >
                            <Copy size={17} aria-hidden="true" />
                            复制繁体标题
                          </button>
                        </div>
                        <p className="copy-pre">{twPack.title}</p>
                      </div>

                      <div className="copy-box">
                        <div className="copy-box-head">
                          <h3 className="copy-box-title">台湾站详情卖点与发货说明</h3>
                          <button
                            type="button"
                            className="inline-link-btn"
                            onClick={() => handleCopy(twPack.body, '台湾站详情正文')}
                          >
                            <Copy size={16} aria-hidden="true" />
                            复制全部正文
                          </button>
                        </div>
                        <pre className="copy-pre">{twPack.body}</pre>
                      </div>
                    </>
                  )
                )}
              </section>
            </div>
          ) : (
            <div className="workspace-split">
              <section className="panel-surface">
                <h2 className="section-heading">输入您自己看中的新商品</h2>
                <div className="form-stack">
                  <div className="field-group">
                    <label htmlFor="custom-name">商品叫什么名字</label>
                    <input
                      id="custom-name"
                      type="text"
                      className="field-input"
                      value={customName}
                      onChange={(e) => setCustomName(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="custom-highlight">它最实用的一两个好处是什么</label>
                    <textarea
                      id="custom-highlight"
                      className="field-textarea"
                      value={customHighlight}
                      onChange={(e) => setCustomHighlight(e.target.value)}
                    />
                  </div>
                  <div className="field-group">
                    <label htmlFor="custom-price">打算卖多少钱（元）</label>
                    <input
                      id="custom-price"
                      type="text"
                      inputMode="decimal"
                      className="field-input tabular"
                      value={customPrice}
                      onChange={(e) => setCustomPrice(e.target.value)}
                    />
                  </div>
                </div>
              </section>

              <section className="panel-surface">
                <h2 className="section-heading">生成的大白话笔记（附违禁词体检）</h2>
                <div className="copy-box">
                  <div className="copy-box-head">
                    <span className="copy-box-title">可直接微调后复制</span>
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => handleCopy(editableDraft, '自定义商品笔记')}
                    >
                      <Copy size={17} aria-hidden="true" />
                      一键复制全文
                    </button>
                  </div>
                  <textarea
                    aria-label="自定义商品小红书笔记"
                    className="field-textarea"
                    style={{ minBlockSize: '230px' }}
                    value={editableDraft}
                    onChange={(e) => setEditableDraft(e.target.value)}
                  />
                  <div
                    className={`guard-banner ${
                      prohibitedMatches.length === 0 ? 'is-safe' : 'is-warn'
                    }`}
                  >
                    {prohibitedMatches.length === 0
                      ? '违禁词体检通过，未发现敏感词。'
                      : `发现敏感词：${prohibitedMatches.map((m) => `「${m.word}」${m.suggestion}`).join('；')}`}
                  </div>
                </div>
              </section>
            </div>
          )}
        </div>
      ) : (
        <div role="tabpanel" aria-labelledby="tab-service">
          <div className="filter-bar">
            <div className="segmented-control" role="radiogroup" aria-label="选择客服话术平台">
              <label className="segmented-option">
                <input
                  type="radio"
                  name="service-platform"
                  checked={servicePlatform === 'xiaohongshu'}
                  onChange={() => setServicePlatform('xiaohongshu')}
                />
                <span>小红书客服（5 条）</span>
              </label>
              <label className="segmented-option">
                <input
                  type="radio"
                  name="service-platform"
                  checked={servicePlatform === 'shopee'}
                  onChange={() => setServicePlatform('shopee')}
                />
                <span>虾皮双语客服（5 条）</span>
              </label>
            </div>

            <div className="search-input-wrap" style={{ maxInlineSize: '280px' }}>
              <Search size={18} className="search-icon" aria-hidden="true" />
              <label htmlFor="script-search" className="visually-hidden">
                搜索客服回复场景
              </label>
              <input
                id="script-search"
                type="search"
                className="search-input"
                placeholder="搜场景，如 发货、好评、破损"
                value={serviceQuery}
                onChange={(e) => setServiceQuery(e.target.value)}
              />
            </div>
          </div>

          <ul className="lesson-list" role="list">
            {activeScripts.map((script) => (
              <li key={script.id} className="lesson-item">
                <div className="copy-box-head">
                  <h2 className="lesson-title">{script.scene}</h2>
                  <div className="sourcing-links-actions">
                    {script.enText ? (
                      <>
                        <button
                          type="button"
                          className="btn-primary"
                          onClick={() => handleCopy(script.enText!, `${script.scene}（英文版）`)}
                        >
                          <Copy size={17} aria-hidden="true" />
                          复制英文版
                        </button>
                        {script.twText && (
                          <button
                            type="button"
                            className="inline-link-btn"
                            onClick={() => handleCopy(script.twText!, `${script.scene}（台湾繁体版）`)}
                          >
                            <Copy size={16} aria-hidden="true" />
                            复制台湾繁体
                          </button>
                        )}
                      </>
                    ) : (
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleCopy(script.zhText, script.scene)}
                      >
                        <Copy size={17} aria-hidden="true" />
                        一键复制
                      </button>
                    )}
                  </div>
                </div>

                <p style={{ marginBlockStart: '0.5rem' }}>
                  {script.enText ? <strong>中文意思（帮您核对）：</strong> : null}
                  {script.zhText}
                </p>

                {script.enText && (
                  <div className="copy-box">
                    <p className="bilingual-en" lang="en">
                      {script.enText}
                    </p>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
