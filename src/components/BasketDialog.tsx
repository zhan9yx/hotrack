import { useEffect, useRef } from 'react';
import { Calculator, Copy, FileText, Trash2, X } from 'lucide-react';
import type { BasketItem, BasketStatus } from '../types';
import { BASKET_STATUS_LABELS, CATEGORY_LABELS, copyToClipboard } from '../utils/helpers';
import { CustomSelect } from './CustomSelect';

interface BasketDialogProps {
  open: boolean;
  items: BasketItem[];
  onClose: () => void;
  onUpdateItem: (productId: string, patch: Partial<BasketItem>) => void;
  onRemoveItem: (productId: string) => void;
  onOpenCalculator: (item: BasketItem) => void;
  onOpenCopywriting: (productId: string) => void;
  onNotify: (msg: string) => void;
}

const STATUS_OPTIONS = (Object.keys(BASKET_STATUS_LABELS) as BasketStatus[]).map((st) => ({
  value: st,
  label: BASKET_STATUS_LABELS[st],
}));

export function BasketDialog({
  open,
  items,
  onClose,
  onUpdateItem,
  onRemoveItem,
  onOpenCalculator,
  onOpenCopywriting,
  onNotify,
}: BasketDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const handleClose = () => {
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

  const handleExportSummary = async () => {
    if (items.length === 0) return;
    const lines = [
      '【好货风向标 · 选品篮清单】',
      ...items.map(
        (it, idx) =>
          `${idx + 1}. ${it.productName}（进度：${BASKET_STATUS_LABELS[it.status]}）\n   进价 ¥${it.costPrice}，打算卖 ¥${it.sellPrice}，约 ${it.weightGrams} 克${it.note ? `\n   备注：${it.note}` : ''}`,
      ),
    ];
    const ok = await copyToClipboard(lines.join('\n'));
    onNotify(ok ? '已复制整份选品清单，可直接粘贴到微信或备忘录' : '复制失败，请稍后重试');
  };

  return (
    <dialog
      ref={dialogRef}
      className="app-dialog drawer-dialog"
      aria-labelledby="basket-dialog-title"
      {...({ closedby: 'any' } as Record<string, string>)}
    >
      <div className="dialog-header">
        <h1 id="basket-dialog-title" className="dialog-title">
          我的选品篮（{items.length}）
        </h1>
        <button
          type="button"
          className="utility-btn"
          onClick={() => dialogRef.current?.close()}
          aria-label="关闭我的选品篮"
          autoFocus
        >
          <X size={18} aria-hidden="true" />
          关闭
        </button>
      </div>

      <div className="dialog-body">
        {items.length === 0 ? (
          <div>
            <p>您还没有收藏商品。</p>
            <p className="field-hint" style={{ marginBlockStart: '0.5rem' }}>
              在“今日选品”中收藏感兴趣的商品后，可在这里记录厂家报价、跟踪上架进度，或一键导出清单用于微信沟通与备忘。
            </p>
          </div>
        ) : (
          <>
            <button type="button" className="btn-primary" onClick={handleExportSummary}>
              <Copy size={18} aria-hidden="true" />
              复制选品清单（便于微信沟通 / 备忘）
            </button>

            <ul className="sourcing-links-list" role="list">
              {items.map((item) => (
                <li key={item.productId} className="basket-item-row">
                  <div className="basket-item-head">
                    {item.image && (
                      <img src={item.image} alt="" className="basket-thumb" width={64} height={48} />
                    )}
                    <div>
                      <h2 className="card-title">{item.productName}</h2>
                      <p className="field-hint tabular">
                        {CATEGORY_LABELS[item.category]} · 进价 ¥{item.costPrice} · 售价 ¥
                        {item.sellPrice}
                      </p>
                    </div>
                  </div>

                  <CustomSelect
                    label="当前进度"
                    value={item.status}
                    options={STATUS_OPTIONS}
                    onChange={(nextStatus) => onUpdateItem(item.productId, { status: nextStatus })}
                  />

                  <div className="field-group">
                    <label htmlFor={`note-${item.productId}`}>我的小笔记（例如厂家报价）</label>
                    <input
                      id={`note-${item.productId}`}
                      type="text"
                      className="field-input"
                      placeholder="比如：1688 义乌张老板报价 6.5 元包代发"
                      value={item.note}
                      onChange={(e) => onUpdateItem(item.productId, { note: e.target.value })}
                    />
                  </div>

                  <div className="sourcing-links-actions">
                    <button
                      type="button"
                      className="inline-link-btn"
                      onClick={() => {
                        dialogRef.current?.close();
                        onOpenCalculator(item);
                      }}
                    >
                      <Calculator size={16} aria-hidden="true" />
                      去算利润
                    </button>
                    <button
                      type="button"
                      className="inline-link-btn"
                      onClick={() => {
                        dialogRef.current?.close();
                        onOpenCopywriting(item.productId);
                      }}
                    >
                      <FileText size={16} aria-hidden="true" />
                      去写文案
                    </button>
                    <button
                      type="button"
                      className="inline-link-btn"
                      onClick={() => onRemoveItem(item.productId)}
                      aria-label={`移出 ${item.productName}`}
                    >
                      <Trash2 size={16} aria-hidden="true" />
                      移出
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </dialog>
  );
}
