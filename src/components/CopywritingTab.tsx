import { useMemo, useState } from 'react';
import { Copy } from 'lucide-react';
import { SERVICE_SCRIPTS } from '../data/academyData';
import type { TrendProduct } from '../types';
import { copyToClipboard } from '../utils/helpers';

interface CopywritingTabProps {
  products: TrendProduct[];
  initialProductId: string | null;
  onNotify: (msg: string) => void;
}

type CopySubTab = 'listing' | 'service';

export function CopywritingTab({ products, initialProductId, onNotify }: CopywritingTabProps) {
  const [subTab, setSubTab] = useState<CopySubTab>('listing');
  const [selectedId, setSelectedId] = useState<string>(
    initialProductId ?? products[0]?.id ?? 'custom',
  );
  const [servicePlatform, setServicePlatform] = useState<'xiaohongshu' | 'shopee'>('xiaohongshu');

  // Custom product draft builder for parents' own picks
  const [customName, setCustomName] = useState('厨房抽拉式调味瓶收纳架');
  const [customHighlight, setCustomHighlight] = useState('免打孔一贴就稳，台面整洁省一半空间');
  const [customPrice, setCustomPrice] = useState('29.9');

  const selectedProduct = useMemo(
    () => products.find((p) => p.id === selectedId) ?? null,
    [products, selectedId],
  );

  const customXhsBody = useMemo(() => {
    const name = customName.trim() || '这款居家小好物';
    const hl = customHighlight.trim() || '顺手又实用，家里老人小孩都夸好';
    const price = customPrice.trim() || '29.9';
    return `标题：家里换上这个${name}后，每天做家务省心一半！

正文思路：
1. 开场说痛点：以前总觉得家里这块地方乱糟糟的，找东西费劲，试过好多办法都不顺手。
2. 讲真实体验：最近入手了这个${name}，${hl}。拍几张白天的实物细节图最真实。
3. 实在收尾：才 ¥${price} 左右，不占地方也不贵，需要的姐妹点左下角小黄车就能直接看！

建议话题标签：#居家好物 #实用小物 #居家收纳 #生活小窍门 #平价好物`;
  }, [customName, customHighlight, customPrice]);

  const activeScripts = useMemo(
    () => SERVICE_SCRIPTS.filter((s) => s.platform === servicePlatform),
    [servicePlatform],
  );

  const handleCopy = async (text: string, label: string) => {
    const ok = await copyToClipboard(text);
    onNotify(ok ? `已复制“${label}”，直接去小红书或虾皮后台粘贴即可` : '复制失败，请手动选中复制');
  };

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            一键写文案与零英语客服话术
          </h1>
          <p className="page-subtitle">
            不会写种草笔记、看不懂虾皮英文都没关系。每一句外文旁边都附了大白话中文对照，您看懂意思再点复制。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>零英语操作保障</strong>
          <span>所有虾皮英文均逐句翻译核对</span>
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
            <div className="field-group">
              <label htmlFor="copy-product-select">先挑一件您准备上架的商品</label>
              <select
                id="copy-product-select"
                className="native-select"
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
                <option value="custom">自己输入一件新商品生成小红书文案</option>
              </select>
            </div>
          </div>

          {selectedProduct ? (
            <div className="workspace-split">
              <section className="panel-surface">
                <h2 className="section-heading">小红书图文笔记模板</h2>
                <p className="field-hint">
                  按下面的拍照小点用手机在窗边拍 3 张干净实拍图，文字直接复制微调一下就能发。
                </p>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <h3 className="copy-box-title">推荐标题</h3>
                    <button
                      type="button"
                      className="inline-link-btn"
                      onClick={() => handleCopy(selectedProduct.xhsTemplate.title, '小红书标题')}
                    >
                      <Copy size={16} aria-hidden="true" />
                      复制标题
                    </button>
                  </div>
                  <p className="copy-pre">{selectedProduct.xhsTemplate.title}</p>
                </div>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <h3 className="copy-box-title">拍照与正文卖点</h3>
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => {
                        const fullNote = `${selectedProduct.xhsTemplate.title}\n\n${selectedProduct.xhsTemplate.points
                          .map((pt, i) => `${i + 1}. ${pt}`)
                          .join('\n')}\n\n${selectedProduct.xhsTemplate.hashtags.join(' ')}`;
                        handleCopy(fullNote, '整篇小红书笔记');
                      }}
                    >
                      <Copy size={17} aria-hidden="true" />
                      一键复制整篇笔记
                    </button>
                  </div>
                  <ol className="lesson-steps-ol">
                    {selectedProduct.xhsTemplate.points.map((pt) => (
                      <li key={pt}>{pt}</li>
                    ))}
                  </ol>
                  <p style={{ marginBlockStart: '0.75rem', color: 'var(--jade)', fontWeight: 600 }}>
                    {selectedProduct.xhsTemplate.hashtags.join(' ')}
                  </p>
                </div>
              </section>

              <section className="panel-surface">
                <h2 className="section-heading">虾皮（Shopee）零英语双语上架包</h2>
                <p className="field-hint">
                  推荐站点：{selectedProduct.shopeeTemplate.targetMarkets.join('、')}
                </p>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <h3 className="copy-box-title">海外标题（附中文对照）</h3>
                    <button
                      type="button"
                      className="btn-pine"
                      onClick={() => handleCopy(selectedProduct.shopeeTemplate.titleEn, '虾皮英文标题')}
                    >
                      <Copy size={17} aria-hidden="true" />
                      复制英文标题
                    </button>
                  </div>
                  <p className="bilingual-zh">中文意思：{selectedProduct.shopeeTemplate.titleZhExplain}</p>
                  <p className="bilingual-en" lang="en">
                    {selectedProduct.shopeeTemplate.titleEn}
                  </p>
                </div>

                <div className="copy-box">
                  <div className="copy-box-head">
                    <h3 className="copy-box-title">商品详情 3 条核心卖点</h3>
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
                <h2 className="section-heading">为您生成的大白话笔记草稿</h2>
                <div className="copy-box">
                  <div className="copy-box-head">
                    <h3 className="copy-box-title">可直接复制到小红书</h3>
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => handleCopy(customXhsBody, '自定义商品笔记')}
                    >
                      <Copy size={17} aria-hidden="true" />
                      一键复制全文
                    </button>
                  </div>
                  <pre className="copy-pre">{customXhsBody}</pre>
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
                <span>小红书中文客服（5 条）</span>
              </label>
              <label className="segmented-option">
                <input
                  type="radio"
                  name="service-platform"
                  checked={servicePlatform === 'shopee'}
                  onChange={() => setServicePlatform('shopee')}
                />
                <span>虾皮双语客服（5 条 · 中英对照）</span>
              </label>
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
                          一键复制英文回复
                        </button>
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => handleCopy(script.zhText, `${script.scene}（中文版）`)}
                        >
                          <Copy size={16} aria-hidden="true" />
                          复制中文（台湾站用）
                        </button>
                      </>
                    ) : (
                      <button
                        type="button"
                        className="btn-primary"
                        onClick={() => handleCopy(script.zhText, script.scene)}
                      >
                        <Copy size={17} aria-hidden="true" />
                        一键复制这句话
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
