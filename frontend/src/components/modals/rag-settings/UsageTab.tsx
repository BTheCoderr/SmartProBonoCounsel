import { useCallback, useEffect, useState } from 'react';
import { api } from '../../../api';
import { useAuthStore } from '../../../stores/authStore';
import s from './UsageTab.module.css';

type Allowance = { limit: number | null; used: number | null; remaining: number | null };
type Usage = {
  resets_at: string;
  daily: Record<'workspace' | 'research' | 'upload', Allowance>;
  max_file_bytes: number | null;
  original_storage_limit_bytes: number | null;
  active_background_jobs_limit: number | null;
};

const mb = (bytes: number | null) => bytes === null ? 'Not set' : `${bytes / 1048576} MiB`;

export function UsageTab({ styles }: { styles: Record<string, string> }) {
  const userId = useAuthStore(st => st.user?.id);
  const [snapshot, setSnapshot] = useState<{ owner: string; data: Usage } | null>(null);
  const [error, setError] = useState(false);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const refresh = useCallback(() => setAttempt(value => value + 1), []);

  useEffect(() => {
    if (!userId) return;
    let active = true;
    const controller = new AbortController();
    setLoading(true);
    setError(false);
    setSnapshot(null);
    api.request('/usage/allowances', { signal: controller.signal })
      .then((data: Usage) => { if (active) setSnapshot({ owner: userId, data }); })
      .catch(() => { if (active) setError(true); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [userId, attempt]);

  const data = snapshot?.owner === userId ? snapshot?.data : undefined;
  const labels = { workspace: 'Workspace requests', research: 'Research admissions', upload: 'Document uploads and imports' };

  return (
    <div className={styles.tabPanel}>
      <div className={s.heading}>
        <div>
          <h3>Usage & allowances</h3>
          <p>Daily limits protect access for everyone. They apply across browsers and devices.</p>
        </div>
        <button type="button" onClick={refresh} disabled={loading}>Refresh</button>
      </div>
      {loading ? <p role="status">Checking your allowances…</p> : error || !data ? (
        <p role="status">Your allowances are unavailable. Try refreshing.</p>
      ) : (
        <>
          <div className={s.cards}>
            {(Object.keys(labels) as (keyof typeof labels)[]).map(key => {
              const value = data.daily[key];
              return (
                <section className={s.card} key={key}>
                  <h4>{labels[key]}</h4>
                  <strong>{value.limit === null ? 'No daily limit set' : `${value.remaining} of ${value.limit} remaining`}</strong>
                  {value.limit !== null && (
                    <progress aria-label={labels[key]} value={Math.min(value.used ?? 0, value.limit)} max={value.limit} />
                  )}
                </section>
              );
            })}
          </div>
          <p className={s.note}>Daily allowances reset at midnight UTC ({new Date(data.resets_at).toLocaleString()} local time). Failed work may consume an admission.</p>
          <dl className={s.details}>
            <div><dt>Maximum original file size</dt><dd>{mb(data.max_file_bytes)}</dd></div>
            <div><dt>Original document storage limit</dt><dd>{mb(data.original_storage_limit_bytes)}</dd></div>
            <div><dt>Active background jobs</dt><dd>{data.active_background_jobs_limit ?? 'Not set'}</dd></div>
          </dl>
          <p className={s.note}>These are infrastructure allowances, not AI token or spending limits. Provider limits and instance-wide limits may apply separately.</p>
        </>
      )}
    </div>
  );
}
