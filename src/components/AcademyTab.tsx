import { useMemo, useState } from 'react';
import { Search, Volume2, VolumeX } from 'lucide-react';
import {
  DAILY_CHECKLIST_ITEMS,
  GLOSSARY_TERMS,
  SCAM_ALERTS,
  SHOPEE_LESSONS,
  XHS_LESSONS,
} from '../data/academyData';
import { useLocalStorage } from '../hooks/useLocalStorage';
import type { LessonStep } from '../types';
import { canSpeakChinese, speakChinese, stopSpeaking } from '../utils/helpers';

type AcademySubTab = 'xhs' | 'shopee' | 'glossary' | 'safety';

export function AcademyTab() {
  const [subTab, setSubTab] = useState<AcademySubTab>('xhs');
  const [completedIds, setCompletedIds] = useLocalStorage<string[]>('hotrack_done_lessons_v1', []);
  const todayKey = new Date().toISOString().slice(0, 10);
  const [dailyDone, setDailyDone] = useLocalStorage<Record<string, string[]>>(
    'hotrack_daily_check_v1',
    {},
  );
  const [glossaryQuery, setGlossaryQuery] = useState('');
  const [speakingId, setSpeakingId] = useState<string | null>(null);

  const completedSet = useMemo(() => new Set(completedIds), [completedIds]);
  const todayCheckedSet = useMemo(() => new Set(dailyDone[todayKey] ?? []), [dailyDone, todayKey]);

  const toggleLesson = (id: string) => {
    setCompletedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id],
    );
  };

  const toggleDailyItem = (id: string) => {
    setDailyDone((prev) => {
      const current = prev[todayKey] ?? [];
      const next = current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id];
      return { ...prev, [todayKey]: next };
    });
  };

  const handleSpeakLesson = (step: LessonStep) => {
    if (speakingId === step.id) {
      stopSpeaking();
      setSpeakingId(null);
      return;
    }
    const text = `${step.title}。为什么要做这一步：${step.why}。具体做法：${step.actions.join(' ')}。防坑提醒：${step.tip}`;
    if (speakChinese(text, () => setSpeakingId(null))) {
      setSpeakingId(step.id);
    }
  };

  const filteredGlossary = useMemo(() => {
    const q = glossaryQuery.trim().toLowerCase();
    if (!q) return GLOSSARY_TERMS;
    return GLOSSARY_TERMS.filter(
      (g) =>
        g.term.toLowerCase().includes(q) ||
        g.plainExplain.toLowerCase().includes(q) ||
        g.howToUse.toLowerCase().includes(q),
    );
  }, [glossaryQuery]);

  const renderLessons = (lessons: LessonStep[], heading: string, intro: string) => {
    const doneCount = lessons.filter((l) => completedSet.has(l.id)).length;
    return (
      <div>
        <div className="progress-summary">
          <div>
            <h2 className="section-heading">{heading}</h2>
            <p className="field-hint">{intro}</p>
          </div>
          <div className="tabular">
            <label htmlFor={`progress-${subTab}`} style={{ display: 'block', fontWeight: 700 }}>
              已完成 {doneCount} / {lessons.length} 步
            </label>
            <progress
              id={`progress-${subTab}`}
              className="progress-meter"
              max={lessons.length}
              value={doneCount}
            />
          </div>
        </div>

        <ol className="lesson-list">
          {lessons.map((step, index) => {
            const checked = completedSet.has(step.id);
            const isSpeaking = speakingId === step.id;
            return (
              <li key={step.id} className={`lesson-item ${checked ? 'is-done' : ''}`}>
                <div className="lesson-head">
                  <label className="lesson-check-label">
                    <input
                      type="checkbox"
                      className="lesson-check-input"
                      checked={checked}
                      onChange={() => toggleLesson(step.id)}
                    />
                    <span>
                      <span className="lesson-title">
                        第 {index + 1} 步：{step.title}
                      </span>
                      <br />
                      <span className="lesson-duration">
                        预计耗时约 {step.duration} · {checked ? '您已完成这一步' : '做完后可在这里打勾'}
                      </span>
                    </span>
                  </label>

                  {canSpeakChinese() && (
                    <button
                      type="button"
                      className="utility-btn"
                      onClick={() => handleSpeakLesson(step)}
                      aria-pressed={isSpeaking}
                    >
                      {isSpeaking ? (
                        <VolumeX size={17} aria-hidden="true" />
                      ) : (
                        <Volume2 size={17} aria-hidden="true" />
                      )}
                      {isSpeaking ? '停止朗读' : '读给我听'}
                    </button>
                  )}
                </div>

                <p>
                  <strong>为什么要做：</strong>
                  {step.why}
                </p>

                <ol className="lesson-steps-ol">
                  {step.actions.map((act) => (
                    <li key={act}>{act}</li>
                  ))}
                </ol>

                <p className="lesson-tip">
                  <strong>新手防坑小贴士：</strong>
                  {step.tip}
                </p>
              </li>
            );
          })}
        </ol>
      </div>
    );
  };

  return (
    <div>
      <section className="page-masthead">
        <div>
          <h1 id="main-heading" tabIndex={-1} className="page-title">
            爸妈开店学堂
          </h1>
          <p className="page-subtitle">
            不用死记硬背电脑操作，跟着下面的大白话步骤一天学一点、做完打个勾，安全稳妥赚到第一笔网店收入。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>学习进度自动保存</strong>
          <span>下次打开浏览器依然保留您的打勾记录</span>
        </div>
      </section>

      <div className="sub-tablist" role="tablist" aria-label="开店学堂内容切换">
        <button
          type="button"
          role="tab"
          id="ac-tab-xhs"
          className="sub-tab"
          aria-selected={subTab === 'xhs'}
          onClick={() => setSubTab('xhs')}
        >
          小红书 7 步开店
        </button>
        <button
          type="button"
          role="tab"
          id="ac-tab-shopee"
          className="sub-tab"
          aria-selected={subTab === 'shopee'}
          onClick={() => setSubTab('shopee')}
        >
          虾皮跨境 7 步实操
        </button>
        <button
          type="button"
          role="tab"
          id="ac-tab-glossary"
          className="sub-tab"
          aria-selected={subTab === 'glossary'}
          onClick={() => setSubTab('glossary')}
        >
          大白话名词词典（18 词）
        </button>
        <button
          type="button"
          role="tab"
          id="ac-tab-safety"
          className="sub-tab"
          aria-selected={subTab === 'safety'}
          onClick={() => setSubTab('safety')}
        >
          防骗红线与每日打卡
        </button>
      </div>

      {subTab === 'xhs' && (
        <div role="tabpanel" aria-labelledby="ac-tab-xhs">
          {renderLessons(
            XHS_LESSONS,
            '小红书个人店 0 基础通关清单',
            '不用办营业执照，用手机就能慢慢弄好，一天做两步也完全来得及。',
          )}
        </div>
      )}

      {subTab === 'shopee' && (
        <div role="tabpanel" aria-labelledby="ac-tab-shopee">
          {renderLessons(
            SHOPEE_LESSONS,
            '虾皮（Shopee）跨境店 0 基础实操清单',
            '不用懂英语、不用自己寄国际快递，中文管理后台加国内货代贴单就能轻松出单。',
          )}
        </div>
      )}

      {subTab === 'glossary' && (
        <div role="tabpanel" aria-labelledby="ac-tab-glossary">
          <div className="filter-bar">
            <div>
              <h2 className="section-heading">电商大白话小词典</h2>
              <p className="field-hint">遇到看不懂的电商词，随时在这里查一查，全部用买菜开小卖部的话讲明白。</p>
            </div>
            <div className="search-input-wrap">
              <Search size={18} className="search-icon" aria-hidden="true" />
              <label htmlFor="glossary-search" className="visually-hidden">
                搜索电商名词
              </label>
              <input
                id="glossary-search"
                type="search"
                className="search-input"
                placeholder="查名词，例如 SKU、代发、货代"
                value={glossaryQuery}
                onChange={(e) => setGlossaryQuery(e.target.value)}
              />
            </div>
          </div>

          <ul className="glossary-grid" role="list">
            {filteredGlossary.map((item) => (
              <li key={item.term} className="glossary-card">
                <h3 className="glossary-term">{item.term}</h3>
                <p>{item.plainExplain}</p>
                <p className="glossary-tip">实战建议：{item.howToUse}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {subTab === 'safety' && (
        <div role="tabpanel" aria-labelledby="ac-tab-safety">
          <section style={{ marginBlockEnd: '2.25rem' }}>
            <h2 className="section-heading">今日 15 分钟开店打卡（{todayKey}）</h2>
            <p className="section-desc">
              每天坚持做完下面 4 件小事就够了，细水长流比熬夜折腾更长久。
            </p>
            <ul className="lesson-list" role="list">
              {DAILY_CHECKLIST_ITEMS.map((item) => {
                const checked = todayCheckedSet.has(item.id);
                return (
                  <li key={item.id} className={`lesson-item ${checked ? 'is-done' : ''}`}>
                    <label className="lesson-check-label">
                      <input
                        type="checkbox"
                        className="lesson-check-input"
                        checked={checked}
                        onChange={() => toggleDailyItem(item.id)}
                      />
                      <span>
                        <strong className="lesson-title">{item.title}</strong>
                        <br />
                        <span className="field-hint">{item.detail}</span>
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </section>

          <section>
            <h2 className="section-heading">新手开店防骗 6 条铁律（一定先看！）</h2>
            <p className="section-desc">
              牢记一句顺口溜：凡是让提前交大钱、让加私人微信点链接、让转私人银行卡的，统统先停下来问孩子！
            </p>
            <ul className="scam-list" role="list">
              {SCAM_ALERTS.map((scam) => (
                <li key={scam.id} className="scam-card">
                  <h3 className="scam-title">{scam.title}</h3>
                  <p>
                    <strong>骗子常用话术：</strong>
                    {scam.trick}
                  </p>
                  <p>
                    <strong>一眼识破方法：</strong>
                    {scam.spotIt}
                  </p>
                  <p style={{ color: 'var(--jade)', fontWeight: 700 }}>
                    正确做法：{scam.safeAction}
                  </p>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
