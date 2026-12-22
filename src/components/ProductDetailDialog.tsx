import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Bookmark,
  BookmarkCheck,
  Calculator,
  Copy,
  ExternalLink,
  FileText,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import type { TrendProduct } from '../types';
import {
  CATEGORY_LABELS,
  PLATFORM_LABELS,
  STAGE_LABELS,
  canSpeakChinese,
  copyToClipboard,
  get1688SearchUrl,
  getXiaohongshuSearchUrl,
  getYiwugoSearchUrl,
  isSafeHttpUrl,
  speakChinese,
  stopSpeaking,
} from '../utils/helpers';

interface ProductDetailDialogProps {
  product: TrendProduct | null;
  isSaved: boolean;
  onClose: () => void;
  onToggleBasket: (product: TrendProduct) => void;
  onJumpToCalculator: (product: TrendProduct) => void;
  onJumpToCopywriting: (product: TrendProduct) => void;
  onNotify: (message: string) => void;
}

export function ProductDetailDialog({
  product,
  isSaved,
  onClose,
  onToggleBasket,
  onJumpToCalculator,
  onJumpToCopywriting,
  onNotify,
}: ProductDetailDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [speaking, setSpeaking] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (product) {
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [product]);

  // Modern Web Guidance light-dismiss fallback for browsers without closedby="any"
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const handleClose = () => {
      stopSpeaking();
      setSpeaking(false);
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', handleClose);

    if ('closedBy' in HTMLDialogElement.prototype) {
      return () => dialog.removeEventListener('close', handleClose);
    }

    let pressedOutside = false;
    const isOutside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    const onDown = (e: PointerEvent) => {
      pressedOutside = isOutside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && isOutside(e) && dialog.open) {
        dialog.close();
      }
    };

    dialog.addEventListener('pointerdown', onDown);
    dialog.addEventListener('pointerup', onUp);
    return () => {
      dialog.removeEventListener('close', handleClose);
      dialog.removeEventListener('pointerdown', onDown);
      dialog.removeEventListener('pointerup', onUp);
    };
  }, [onClose]);

  const handleCopyKeyword = async (kw: string) => {
    const ok = await copyToClipboard(kw);
    onNotify(ok ? `已复制找货词“${kw}”，打开 1688 粘贴即可搜索` : '复制失败，请手动选中复制');
  };

  const handleSpeak = () => {
    if (!product) return;
    if (speaking) {
      stopSpeaking();
      setSpeaking(false);
      return;
    }
    const script = `${product.name}。综合推荐${product.selectionScore ?? product.heatScore}分。${product.reason}。1688参考进价${product.costMin}到${product.costMax}元，建议卖${product.suggestedPrice}元。验货要点：${product.inspectionTip}。避坑提醒：${product.pitfallTip}`;
    if (speakChinese(script, () => setSpeaking(false))) {
      setSpeaking(true);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog"
      aria-labelledby="detail-dialog-title"
      {...({ closedby: 'any' } as Record<string, string>)}
    >
      {product && (
        <>
          <div className="dialog-header">
            <h1 id="detail-dialog-title" className="dialog-title">
              {product.name}
            </h1>
            <div className="header-actions">
              {canSpeakChinese() && (
                <button
                  type="button"
                  className="utility-btn"
                  onClick={handleSpeak}
                  aria-pressed={speaking}
                >
                  {speaking ? <VolumeX size={18} aria-hidden="true" /> : <Volume2 size={18} aria-hidden="true" />}
                  {speaking ? '停读' : '朗读'}
                </button>
              )}
              <button
                type="button"
                className="utility-btn"
                onClick={() => dialogRef.current?.close()}
                aria-label="关闭商品详情"
                autoFocus
              >
                <X size={18} aria-hidden="true" />
                关闭
              </button>
            </div>
          </div>

          <div className="dialog-body">
            <div className="detail-hero-grid">
              <div className="detail-photo-col">
                <img
                  src={product.image}
                  alt={product.name}
                  className="detail-photo"
                  width={800}
                  height={800}
                />
                {isSafeHttpUrl(product.imageSourceUrl) && (
                  <a
                    href={product.imageSourceUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="photo-source-link"
                  >
                    参考图原货源
                    <ArrowUpRight size={13} strokeWidth={2.2} aria-hidden="true" />
                  </a>
                )}
              </div>
              <div>
                <p className="card-meta-line tabular" style={{ marginBlockEnd: '0.6rem' }}>
                  <strong>{CATEGORY_LABELS[product.category]}</strong>
                  {' · '}
                  {PLATFORM_LABELS[product.platform]}
                  {' · '}
                  推荐 {product.selectionScore ?? product.heatScore} 分（{STAGE_LABELS[product.trendStage]}）
                </p>
                <p>{product.reason}</p>
                {product.overseasBuzz && (
                  <p className="field-hint" style={{ marginBlockStart: '0.6rem' }}>
                    <strong>海外与社区风向：</strong>
                    {product.overseasBuzz}
                  </p>
                )}
                {(() => {
                  const validSources = (product.sourceLinks ?? []).filter((l) =>
                    isSafeHttpUrl(l.url),
                  );
                  if (validSources.length === 0) return null;
                  return (
                    <p className="source-links-row detail-sources">
                      <span className="source-links-prefix">信息来源：</span>
                      {validSources.map((link, idx) => (
                        <span key={`${link.url}-${idx}`} className="source-link-item">
                          {idx > 0 && (
                            <span className="source-link-dot" aria-hidden="true">
                              ·
                            </span>
                          )}
                          <a
                            href={link.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="source-inline-link"
                          >
                            {link.label}
                            <ArrowUpRight size={13} strokeWidth={2.2} aria-hidden="true" />
                          </a>
                        </span>
                      ))}
                    </p>
                  );
                })()}
              </div>
            </div>

            {product.selectionReasons && product.selectionReasons.length > 0 && (
              <section className="detail-selection-box" aria-labelledby="detail-selection-heading">
                <div className="detail-selection-head">
                  <h2 id="detail-selection-heading" className="detail-selection-title">
                    为什么推荐这款
                  </h2>
                  <div className="detail-selection-tags tabular">
                    <span className="detail-score-badge">
                      综合推荐 {product.selectionScore ?? product.heatScore} 分
                    </span>
                    {product.hitAngle && (
                      <span className="card-hit-angle">{product.hitAngle}</span>
                    )}
                  </div>
                </div>
                <ul className="detail-selection-list">
                  {product.selectionReasons.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
              </section>
            )}

            <dl className="detail-metrics tabular">
              <div>
                <dt>1688 参考进价</dt>
                <dd>
                  ¥{product.costMin}–{product.costMax}
                </dd>
              </div>
              <div>
                <dt>建议售价与毛利</dt>
                <dd className="profit-val">
                  ¥{product.suggestedPrice}（毛利约 {product.marginPercent}%）
                </dd>
              </div>
              <div>
                <dt>单件克重与代发</dt>
                <dd>
                  约 {product.weightGrams} 克 · {product.dropshipFriendly ? '支持一件代发' : '需先确认支持 1 件代发'}
                </dd>
              </div>
            </dl>

            <div>
              <h2 className="section-heading">去哪找货（点一下直达，或复制关键词）</h2>
              <ul className="sourcing-links-list" role="list">
                {product.sourcingKeywords.map((kw) => (
                  <li key={kw} className="sourcing-row">
                    <strong>{kw}</strong>
                    <div className="sourcing-links-actions">
                      <button
                        type="button"
                        className="inline-link-btn"
                        onClick={() => handleCopyKeyword(kw)}
                      >
                        <Copy size={16} aria-hidden="true" />
                        复制词
                      </button>
                      <a
                        className="inline-link-btn"
                        href={get1688SearchUrl(kw)}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        搜 1688
                        <ExternalLink size={15} aria-hidden="true" />
                      </a>
                      <a
                        className="inline-link-btn"
                        href={getYiwugoSearchUrl(kw)}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        搜义乌购
                        <ExternalLink size={15} aria-hidden="true" />
                      </a>
                      <a
                        className="inline-link-btn"
                        href={getXiaohongshuSearchUrl(kw)}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        看小红书同款
                        <ExternalLink size={15} aria-hidden="true" />
                      </a>
                    </div>
                  </li>
                ))}
              </ul>
              <p className="field-hint" style={{ marginBlockStart: '0.65rem' }}>
                <strong>挑货验货要点：</strong>
                {product.inspectionTip}
              </p>
            </div>

            <div className="lesson-tip">
              <strong>新手避坑提醒：</strong>
              {product.pitfallTip}
            </div>

            <div className="sourcing-links-actions">
              <button
                type="button"
                className="btn-primary"
                onClick={() => onToggleBasket(product)}
              >
                {isSaved ? <BookmarkCheck size={19} aria-hidden="true" /> : <Bookmark size={19} aria-hidden="true" />}
                {isSaved ? '已在选品篮（点此移出）' : '放进我的选品篮'}
              </button>
              <button
                type="button"
                className="btn-dark"
                onClick={() => {
                  dialogRef.current?.close();
                  onJumpToCalculator(product);
                }}
              >
                <Calculator size={18} aria-hidden="true" />
                去精准算利润
              </button>
              <button
                type="button"
                className="utility-btn"
                onClick={() => {
                  dialogRef.current?.close();
                  onJumpToCopywriting(product);
                }}
              >
                <FileText size={18} aria-hidden="true" />
                去复制小红书 / 虾皮文案
              </button>
            </div>
          </div>
        </>
      )}
    </dialog>
  );
}
