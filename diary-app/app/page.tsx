'use client';
import { useSession } from 'next-auth/react';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { redirect } from 'next/navigation';
import type { Diary } from '@/lib/types';

function formatDate(dateStr: string) {
  const d = new Date(dateStr);
  return d.toLocaleDateString('ja-JP', { year: 'numeric', month: 'long', day: 'numeric' });
}

export default function HomePage() {
  const { data: session, status } = useSession();
  const [diaries, setDiaries] = useState<Diary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (status === 'unauthenticated') {
      redirect('/auth/signin');
    }
    if (status === 'authenticated') {
      fetch('/api/diaries')
        .then((r) => r.json())
        .then((data) => {
          setDiaries(Array.isArray(data) ? data : []);
          setLoading(false);
        })
        .catch(() => setLoading(false));
    }
  }, [status]);

  if (status === 'loading' || loading) {
    return (
      <div className="loading">
        <div className="spinner" />
      </div>
    );
  }

  if (!session) return null;

  return (
    <>
      <div className="container">
        <div className="hero">
          <h1 className="hero-title">📖 ふたりの日記</h1>
          <p className="hero-sub">
            {diaries.length > 0
              ? `${diaries.length} 件の思い出`
              : 'まだ日記がありません'}
          </p>
        </div>

        {diaries.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">✍️</div>
            <p>最初の日記を書いてみましょう</p>
          </div>
        ) : (
          <div className="diary-grid">
            {diaries.map((diary) => (
              <Link key={diary.id} href={`/diary/${diary.id}`} className="diary-card">
                {diary.imageUrls?.[0] ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={diary.imageUrls[0]}
                    alt={diary.title}
                    className="diary-card-thumb"
                  />
                ) : (
                  <div className="diary-card-thumb-placeholder">
                    {diary.author === 'husband' ? '🌿' : '🌸'}
                  </div>
                )}
                <div className="diary-card-body">
                  <div className="diary-card-meta">
                    <span className={`author-badge ${diary.author}`}>
                      {diary.authorLabel}
                    </span>
                    <span className="diary-card-date">{formatDate(diary.date)}</span>
                  </div>
                  <div className="diary-card-title">{diary.title}</div>
                  <div className="diary-card-excerpt">{diary.body}</div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
