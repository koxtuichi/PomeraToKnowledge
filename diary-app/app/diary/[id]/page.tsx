'use client';
import { useEffect, useState } from 'react';
import { useSession } from 'next-auth/react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { use } from 'react';
import type { Diary } from '@/lib/types';

function formatDate(dateStr: string) {
  const d = new Date(dateStr);
  return d.toLocaleDateString('ja-JP', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    weekday: 'long',
  });
}

export default function DiaryDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: session, status } = useSession();
  const router = useRouter();
  const [diary, setDiary] = useState<Diary | null>(null);
  const [loading, setLoading] = useState(true);
  const [lightbox, setLightbox] = useState<string | null>(null);

  useEffect(() => {
    if (status === 'unauthenticated') {
      router.push('/auth/signin');
      return;
    }
    if (status === 'authenticated') {
      fetch(`/api/diaries/${id}`)
        .then((r) => r.json())
        .then((data) => {
          setDiary(data);
          setLoading(false);
        })
        .catch(() => setLoading(false));
    }
  }, [status, id, router]);

  if (loading || status === 'loading') {
    return (
      <div className="loading">
        <div className="spinner" />
      </div>
    );
  }

  if (!session || !diary) return null;

  return (
    <>
      {lightbox && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(0,0,0,0.85)',
            zIndex: 300,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            cursor: 'zoom-out',
          }}
          onClick={() => setLightbox(null)}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={lightbox}
            alt=""
            style={{ maxWidth: '90vw', maxHeight: '90vh', borderRadius: 8 }}
          />
        </div>
      )}

      <div className="diary-detail">
        <div style={{ marginBottom: '1rem' }}>
          <Link href="/" className="btn btn-ghost" style={{ display: 'inline-flex' }}>
            ← 一覧へ
          </Link>
        </div>

        <div className="diary-detail-header">
          <div className="diary-detail-meta">
            <span className={`author-badge ${diary.author}`}>{diary.authorLabel}</span>
            <span className="diary-card-date">{formatDate(diary.date)}</span>
          </div>
          <h1 className="diary-detail-title">{diary.title}</h1>
        </div>

        <hr className="diary-separator" />

        <div className="diary-body">{diary.body}</div>

        {diary.imageUrls && diary.imageUrls.length > 0 && (
          <div className="diary-images">
            {diary.imageUrls.map((url, i) => (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                key={i}
                src={url}
                alt={`画像 ${i + 1}`}
                className="diary-image"
                onClick={() => setLightbox(url)}
              />
            ))}
          </div>
        )}
      </div>
    </>
  );
}
