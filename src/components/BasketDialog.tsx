import { useEffect, useRef } from 'react';
import { Calculator, Copy, Download, FileText, Trash2, Upload, X } from 'lucide-react';
import type { BasketItem, BasketStatus } from '../types';
import { BASKET_STATUS_LABELS, CATEGORY_LABELS, copyToClipboard } from '../utils/helpers';
import { CustomSelect } from './CustomSelect';

interface BackupPayload {
  basket: BasketItem[];
  doneLessons: string[];
  dailyCheck: Record<string, string[]>;
}

interface BasketDialogProps {
  open: boolean;
  items: BasketItem[];
  onClose: () => void;
  onUpdateItem: (productId: string, patch: Partial<BasketItem>) => void;
  onRemoveItem: (productId: string) => void;
  onOpenCalculator: (item: BasketItem) => void;
  onOpenCopywriting: (productId: string) => void;
  onRestoreBackup: (payload: BackupPayload) => void;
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
  onRestoreBackup,
  onNotify,
}: BasketDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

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
      '【好货风向标 · 选品与代发清单】',
      ...items.map((it, idx) => {
        const statusLabel = BASKET_STATUS_LABELS[it.status] ?? it.status;
        const extras = [
          it.mainSupplier?.trim() ? `\n   主供厂：${it.mainSupplier.trim()}` : '',
          it.backupSupplier?.trim() ? `\n   备用厂：${it.backupSupplier.trim()}` : '',
          it.note ? `\n   备注：${it.note}` : '',
        ].join('');
        return `${idx + 1}. ${it.productName}（进度：${statusLabel}）\n   进价 ¥${it.costPrice}，打算卖 ¥${it.sellPrice}，约 ${it.weightGrams} 克${extras}`;
      }),
    ];
    const ok = await copyToClipboard(lines.join('\n'));
    onNotify(ok ? '已复制整份选品与代发清单，可直接粘贴到微信或备忘录' : '复制失败，请稍后重试');
  };

  const readJsonArray = <T,>(key: string, fallback: T): T => {
    try {
      const raw = window.localStorage.getItem(key);
      return raw ? (JSON.parse(raw) as T) : fallback;
    } catch {
      return fallback;
    }
  };

  const handleDownloadBackup = () => {
    const doneLessons = readJsonArray<string[]>('hotrack_done_lessons_v1', []);
    const dailyCheck = readJsonArray<Record<string, string[]>>('hotrack_daily_check_v1', {});
    const backup = {
      app: 'hotrack',
      version: 2,
      exportedAt: new Date().toISOString(),
      data: {
        hotrack_basket_v1: items,
        hotrack_done_lessons_v1: Array.isArray(doneLessons) ? doneLessons : [],
        hotrack_daily_check_v1:
          dailyCheck && typeof dailyCheck === 'object' && !Array.isArray(dailyCheck)
            ? dailyCheck
            : {},
      },
    };
    const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `好货风向标-备份-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    onNotify('已导出本地备份文件，可存到微信或网盘以便换机恢复');
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text) as Record<string, unknown>;
      const source =
        parsed && typeof parsed.data === 'object' && parsed.data !== null
          ? (parsed.data as Record<string, unknown>)
          : parsed;

      const rawBasket = source.hotrack_basket_v1;
      const rawLessons = source.hotrack_done_lessons_v1;
      const rawDaily = source.hotrack_daily_check_v1;

      if (!Array.isArray(rawBasket) && !Array.isArray(rawLessons) && typeof rawDaily !== 'object') {
        throw new Error('invalid');
      }

      const validBasket: BasketItem[] = Array.isArray(rawBasket)
        ? rawBasket
            .filter(
              (x): x is BasketItem =>
                Boolean(x) &&
                typeof x === 'object' &&
                typeof (x as BasketItem).productId === 'string' &&
                typeof (x as BasketItem).productName === 'string',
            )
            .map((x) => ({
              ...x,
              note: typeof x.note === 'string' ? x.note : '',
              mainSupplier: typeof x.mainSupplier === 'string' ? x.mainSupplier : undefined,
              backupSupplier: typeof x.backupSupplier === 'string' ? x.backupSupplier : undefined,
            }))
        : items;

      const validLessons: string[] = Array.isArray(rawLessons)
        ? rawLessons.filter((x): x is string => typeof x === 'string')
        : readJsonArray<string[]>('hotrack_done_lessons_v1', []);

      const validDaily: Record<string, string[]> =
        rawDaily && typeof rawDaily === 'object' && !Array.isArray(rawDaily)
          ? Object.fromEntries(
              Object.entries(rawDaily as Record<string, unknown>).map(([k, v]) => [
                k,
                Array.isArray(v) ? v.filter((s): s is string => typeof s === 'string') : [],
              ]),
            )
          : readJsonArray<Record<string, string[]>>('hotrack_daily_check_v1', {});

      onRestoreBackup({
        basket: validBasket,
        doneLessons: validLessons,
        dailyCheck: validDaily,
      });
    } catch {
      onNotify('备份文件格式无法识别，请选择由“导出备份”生成的备份文件');
    }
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
          选品与代发清单（{items.length}）
        </h1>
        <button
          type="button"
          className="utility-btn"
          onClick={() => dialogRef.current?.close()}
          aria-label="关闭选品与代发清单"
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
              <Copy size={17} aria-hidden="true" />
              <span>复制清单（微信沟通 / 备忘）</span>
            </button>

            <ul className="sourcing-links-list" role="list">
              {items.map((item) => {
                const hasSupplierMemo = Boolean(
                  item.mainSupplier?.trim() || item.backupSupplier?.trim(),
                );
                return (
                  <li key={item.productId} className="basket-item-row">
                    <div className="basket-item-head">
                      {item.image && (
                        <img
                          src={item.image}
                          alt=""
                          className="basket-thumb"
                          width={64}
                          height={48}
                        />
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
                      onChange={(nextStatus) =>
                        onUpdateItem(item.productId, { status: nextStatus })
                      }
                    />

                    <div className="field-group">
                      <label htmlFor={`note-${item.productId}`}>我的小笔记（例如样品体感或定价）</label>
                      <input
                        id={`note-${item.productId}`}
                        type="text"
                        className="field-input"
                        placeholder="例如：无痕发货，毛重约 115g"
                        value={item.note}
                        onChange={(e) => onUpdateItem(item.productId, { note: e.target.value })}
                      />
                    </div>

                    <details className="basket-supplier-details">
                      <summary className="basket-supplier-summary">
                        <span>主备厂与货源备忘</span>
                        {hasSupplierMemo ? (
                          <span className="basket-supplier-tag">
                            <span className="basket-supplier-dot" aria-hidden="true" />
                            已填
                          </span>
                        ) : null}
                      </summary>
                      <div className="basket-supplier-fields">
                        <div className="field-group">
                          <label htmlFor={`main-sup-${item.productId}`}>主供厂备忘</label>
                          <input
                            id={`main-sup-${item.productId}`}
                            type="text"
                            className="field-input"
                            placeholder="例如：义乌张厂 ¥4.5 包寄货代 24h发"
                            value={item.mainSupplier ?? ''}
                            onChange={(e) =>
                              onUpdateItem(item.productId, { mainSupplier: e.target.value })
                            }
                          />
                        </div>
                        <div className="field-group">
                          <label htmlFor={`bak-sup-${item.productId}`}>备用厂备忘</label>
                          <input
                            id={`bak-sup-${item.productId}`}
                            type="text"
                            className="field-input"
                            placeholder="主厂缺货时立刻切换的备选厂"
                            value={item.backupSupplier ?? ''}
                            onChange={(e) =>
                              onUpdateItem(item.productId, { backupSupplier: e.target.value })
                            }
                          />
                        </div>
                      </div>
                    </details>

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
                );
              })}
            </ul>
          </>
        )}

        <div className="basket-backup-footer">
          <div className="basket-backup-actions">
            <button type="button" className="inline-link-btn" onClick={handleDownloadBackup}>
              <Download size={15} strokeWidth={2} aria-hidden="true" />
              导出备份
            </button>
            <button
              type="button"
              className="inline-link-btn"
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={15} strokeWidth={2} aria-hidden="true" />
              导入恢复
            </button>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              className="visually-hidden"
              onChange={handleImportFile}
              aria-label="选择要导入恢复的备份文件"
            />
          </div>
          <p className="field-hint">
            收藏、笔记与学习进度仅保存在本设备浏览器中，他人访问互不影响。
          </p>
        </div>
      </div>
    </dialog>
  );
}
