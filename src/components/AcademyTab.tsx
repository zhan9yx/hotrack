import { useMemo, useState } from 'react';
import { Copy, ExternalLink, Search, Volume2, VolumeX } from 'lucide-react';
import {
  CREATOR_READING_TIPS,
  CURATED_RESOURCES,
  DAILY_CHECKLIST_ITEMS,
  DEFAULT_MICRO_LESSONS,
  GLOSSARY_TERMS,
  SCAM_ALERTS,
  SHOPEE_LESSONS,
  XHS_LESSONS,
} from '../data/academyData';
import { useLocalStorage } from '../hooks/useLocalStorage';
import type { AcademyResource, AcademyResourceCategory, DailyMicroLesson, LessonStep } from '../types';
import { canSpeakChinese, copyToClipboard, speakChinese, stopSpeaking } from '../utils/helpers';

type AcademySubTab = 'daily' | 'xhs' | 'shopee' | 'glossary' | 'safety';
type ResourceFilter = 'all' | AcademyResourceCategory;

const RESOURCE_FILTER_OPTIONS: Array<{ value: ResourceFilter; label: string }> = [
  { value: 'all', label: '全部' },
  { value: 'official', label: '官方通道' },
  { value: 'creator', label: '实战博主与博客' },
  { value: 'media', label: '跨境媒体与研报' },
  { value: 'tool', label: '免费数据工具' },
];

function extractSearchTerm(res: AcademyResource): string {
  const hintMatch = res.searchHint?.match(/「([^」]+)」/);
  if (hintMatch?.[1]) return hintMatch[1];
  return res.name.split('（')[0].replace(/[《》]/g, '').trim();
}

function getCopyActionMeta(res: AcademyResource): { label: string; toastPrefix: string } {
  if (res.type.includes('小宇宙') || res.type.includes('播客')) {
    return { label: '复制名称去小宇宙搜', toastPrefix: '打开小宇宙 App 粘贴搜索' };
  }
  if (res.searchHint?.includes('小程序')) {
    return {
      label: res.url ? '复制小程序名' : '复制名称去微信搜',
      toastPrefix: '打开微信点搜索粘贴即可打开',
    };
  }
  if (res.type.includes('公众号') || res.type.includes('官方号')) {
    return {
      label: res.url ? '复制公众号名' : '复制名称去微信搜',
      toastPrefix: '打开微信点搜索粘贴即可关注',
    };
  }
  return { label: '复制名称去搜索', toastPrefix: '粘贴即可搜索查找' };
}

interface AcademyTabProps {
  dailyMicroLessons?: DailyMicroLesson[];
  onNotify: (msg: string) => void;
}

export function AcademyTab({ dailyMicroLessons, onNotify }: AcademyTabProps) {
  const [subTab, setSubTab] = useState<AcademySubTab>('daily');
  const [resourceFilter, setResourceFilter] = useState<ResourceFilter>('all');
  const [completedIds, setCompletedIds] = useLocalStorage<string[]>('hotrack_done_lessons_v1', []);
  const todayKey = new Date().toISOString().slice(0, 10);
  const [dailyDone, setDailyDone] = useLocalStorage<Record<string, string[]>>(
    'hotrack_daily_check_v1',
    {},
  );
  const [glossaryQuery, setGlossaryQuery] = useState('');
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [showAllMicro, setShowAllMicro] = useState(false);

  const microLessons = useMemo(() => {
    const incoming = dailyMicroLessons ?? [];
    const seenIds = new Set<string>();
    const seenTitles = new Set<string>();
    const merged: DailyMicroLesson[] = [];
    for (const lesson of [...incoming, ...DEFAULT_MICRO_LESSONS]) {
      const idKey = lesson.id.trim();
      const titleKey = lesson.title.trim();
      if (seenIds.has(idKey) || seenTitles.has(titleKey)) continue;
      seenIds.add(idKey);
      seenTitles.add(titleKey);
      merged.push(lesson);
    }
    return merged;
  }, [dailyMicroLessons]);
  const visibleMicroLessons = showAllMicro ? microLessons : microLessons.slice(0, 1);

  const completedSet = useMemo(() => new Set(completedIds), [completedIds]);
  const todayCheckedSet = useMemo(() => new Set(dailyDone[todayKey] ?? []), [dailyDone, todayKey]);

  const resourceCounts = useMemo(() => {
    const counts: Record<ResourceFilter, number> = {
      all: CURATED_RESOURCES.length,
      official: 0,
      creator: 0,
      media: 0,
      tool: 0,
    };
    for (const r of CURATED_RESOURCES) {
      counts[r.category] += 1;
    }
    return counts;
  }, []);

  const filteredResources = useMemo(() => {
    if (resourceFilter === 'all') return CURATED_RESOURCES;
    return CURATED_RESOURCES.filter((r) => r.category === resourceFilter);
  }, [resourceFilter]);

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

  const handleSpeakText = (id: string, text: string) => {
    if (speakingId === id) {
      stopSpeaking();
      setSpeakingId(null);
      return;
    }
    if (speakChinese(text, () => setSpeakingId(null))) {
      setSpeakingId(id);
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

  const handleCopyResourceName = async (res: AcademyResource) => {
    const cleanName = extractSearchTerm(res);
    const meta = getCopyActionMeta(res);
    const ok = await copyToClipboard(cleanName);
    onNotify(ok ? `已复制“${cleanName}”，${meta.toastPrefix}` : '复制失败，请手动搜索');
  };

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
            <label htmlFor={`progress-${subTab}`} style={{ display: 'block', fontWeight: 600 }}>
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
                        预计 {step.duration} · {checked ? '已完成' : '做完后在这里打勾'}
                      </span>
                    </span>
                  </label>

                  {canSpeakChinese() && (
                    <button
                      type="button"
                      className="utility-btn"
                      onClick={() =>
                        handleSpeakText(
                          step.id,
                          `${step.title}。为什么要做：${step.why}。具体做法：${step.actions.join(' ')}。防坑提醒：${step.tip}`,
                        )
                      }
                      aria-pressed={isSpeaking}
                    >
                      {isSpeaking ? (
                        <VolumeX size={17} aria-hidden="true" />
                      ) : (
                        <Volume2 size={17} aria-hidden="true" />
                      )}
                      {isSpeaking ? '停止' : '读给我听'}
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
                  <strong>防坑小贴士：</strong>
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
            开店学堂
          </h1>
          <p className="page-subtitle">
            精选官方免费渠道、3 分钟实操微课与分步开店清单，从零跑通小红书与虾皮运营全流程。
          </p>
        </div>
        <div className="masthead-meta">
          <strong>学习记录自动保存</strong>
          <span>严选官方通道、实战博主与免费工具，均无需付费购课</span>
        </div>
      </section>

      <div className="sub-tablist" role="tablist" aria-label="开店学堂内容切换">
        <button
          type="button"
          role="tab"
          id="ac-tab-daily"
          className="sub-tab"
          aria-selected={subTab === 'daily'}
          onClick={() => setSubTab('daily')}
        >
          每日微课与免费资源
        </button>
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
          大白话词典（{GLOSSARY_TERMS.length} 词）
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

      {subTab === 'daily' && (
        <div role="tabpanel" aria-labelledby="ac-tab-daily">
          <section style={{ marginBlockEnd: '2.5rem' }}>
            <div className="progress-summary" style={{ marginBlockEnd: '1rem' }}>
              <div>
                <h2 className="section-heading">今日 3 分钟实操微课</h2>
                <p className="field-hint">
                  紧跟最新平台政策与当季节奏持续更新，每天花两三分钟掌握一件马上用得上的技巧。
                </p>
              </div>
              {microLessons.length > 1 && (
                <button
                  type="button"
                  className="utility-btn"
                  aria-expanded={showAllMicro}
                  onClick={() => setShowAllMicro((prev) => !prev)}
                >
                  {showAllMicro ? '仅看今日推荐' : `查看全部 ${microLessons.length} 篇微课`}
                </button>
              )}
            </div>
            <ul className="lesson-list" role="list">
              {visibleMicroLessons.map((lesson) => {
                const isSpeaking = speakingId === lesson.id;
                return (
                  <li key={lesson.id} className="lesson-item">
                    <div className="lesson-head">
                      <div>
                        <p className="resource-meta">
                          {lesson.stage} · 约 {lesson.readTime}
                        </p>
                        <h3 className="lesson-title">{lesson.title}</h3>
                      </div>
                      {canSpeakChinese() && (
                        <button
                          type="button"
                          className="utility-btn"
                          onClick={() =>
                            handleSpeakText(
                              lesson.id,
                              `${lesson.title}。${lesson.points.join(' ')}。今天的小行动：${lesson.todayAction}`,
                            )
                          }
                          aria-pressed={isSpeaking}
                        >
                          {isSpeaking ? (
                            <VolumeX size={17} aria-hidden="true" />
                          ) : (
                            <Volume2 size={17} aria-hidden="true" />
                          )}
                          {isSpeaking ? '停止' : '听微课'}
                        </button>
                      )}
                    </div>
                    <ol className="lesson-steps-ol">
                      {lesson.points.map((pt) => (
                        <li key={pt}>{pt}</li>
                      ))}
                    </ol>
                    <p className="glossary-tip">今天可以做的小事：{lesson.todayAction}</p>
                  </li>
                );
              })}
            </ul>
          </section>

          <section>
            <h2 className="section-heading">严选免费学习渠道与工具</h2>
            <p className="section-desc">
              汇集官方免费课堂、实战博主与播客、跨境媒体研报及免费数据工具，共 {CURATED_RESOURCES.length} 个可靠入口；不收任何收费卖课或代运营推广。
            </p>

            <div className="filter-bar">
              <div className="cs-category-pills" role="group" aria-label="按学习渠道类型筛选">
                {RESOURCE_FILTER_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    className="cs-pill tabular"
                    aria-pressed={resourceFilter === opt.value}
                    onClick={() => setResourceFilter(opt.value)}
                  >
                    {opt.label} ({resourceCounts[opt.value]})
                  </button>
                ))}
              </div>
            </div>

            <ul className="glossary-grid" role="list">
              {filteredResources.map((res) => {
                const copyMeta = getCopyActionMeta(res);
                const showCopyBtn = !res.url || Boolean(res.searchHint);
                return (
                  <li key={res.id} className="glossary-card resource-card">
                    <div className="resource-meta-row">
                      <p className="resource-meta">
                        {res.platform} · {res.type}
                      </p>
                      {res.badge && <span className="resource-badge">{res.badge}</span>}
                    </div>
                    <h3 className="glossary-term">{res.name}</h3>
                    <p className="briefing-text">{res.whyGood}</p>
                    <p className="field-hint">
                      <strong>怎么找：</strong>
                      {res.url ? res.howToFind : res.searchHint || res.howToFind}
                    </p>
                    {res.url && res.searchHint && (
                      <p className="field-hint">{res.searchHint}</p>
                    )}
                    <p className="glossary-tip">关注后先看：{res.firstWatch}</p>
                    {res.freeNote && <p className="resource-free-note">{res.freeNote}</p>}
                    <div className="sourcing-links-actions" style={{ marginBlockStart: 'auto', paddingBlockStart: '0.35rem' }}>
                      {res.url && (
                        <a
                          className="inline-link-btn is-primary-subtle"
                          href={res.url}
                          target="_blank"
                          rel="noopener noreferrer"
                        >
                          前往官网
                          <ExternalLink size={15} aria-hidden="true" />
                        </a>
                      )}
                      {showCopyBtn && (
                        <button
                          type="button"
                          className="inline-link-btn"
                          onClick={() => handleCopyResourceName(res)}
                        >
                          <Copy size={15} aria-hidden="true" />
                          {copyMeta.label}
                        </button>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>

            <details className="reading-safety-details">
              <summary className="reading-safety-summary">
                看博主与媒体时的 4 条避坑原则
              </summary>
              <ul className="reading-safety-list" role="list">
                {CREATOR_READING_TIPS.map((tip) => (
                  <li key={tip.title} className="reading-safety-item">
                    <strong>{tip.title}</strong>
                    <p>{tip.detail}</p>
                  </li>
                ))}
              </ul>
            </details>
          </section>
        </div>
      )}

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
            '不用懂英语、不用自己寄国际快递，中文后台加国内货代贴单就能轻松出单。',
          )}
        </div>
      )}

      {subTab === 'glossary' && (
        <div role="tabpanel" aria-labelledby="ac-tab-glossary">
          <div className="filter-bar">
            <div>
              <h2 className="section-heading">电商大白话小词典</h2>
              <p className="field-hint">常见电商术语的通俗解释与实战用法，随用随查。</p>
            </div>
            <div className="search-input-wrap" style={{ maxInlineSize: '280px' }}>
              <Search size={18} className="search-icon" aria-hidden="true" />
              <label htmlFor="glossary-search" className="visually-hidden">
                搜索电商名词
              </label>
              <input
                id="glossary-search"
                type="search"
                className="search-input"
                placeholder="查名词，如 藏价、SKU、运费宝"
                value={glossaryQuery}
                onChange={(e) => setGlossaryQuery(e.target.value)}
              />
            </div>
          </div>

          <ul className="glossary-grid" role="list">
            {filteredGlossary.map((item) => (
              <li key={item.term} className="glossary-card">
                <h3 className="glossary-term">{item.term}</h3>
                <p className="briefing-text">{item.plainExplain}</p>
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
              每天坚持做完这 4 件小事就够了，细水长流比熬夜折腾更稳当。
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
            <h2 className="section-heading">合规与防诈守则（6 条常见风险）</h2>
            <p className="section-desc">
              核心原则：所有平台费用均在官方后台结算，凡要求脱离平台转账、诱导点击外部链接或索要验证码的，一律先通过官方后台或 96110 核实。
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
                  <p className="glossary-tip">正确做法：{scam.safeAction}</p>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
