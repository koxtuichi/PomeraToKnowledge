'use client';
import { useState, useRef } from 'react';
import { useSession } from 'next-auth/react';
import { useRouter } from 'next/navigation';

interface PreviewImage {
  file: File;
  preview: string;
  uploading: boolean;
  url?: string;
}

export default function WritePage() {
  const { data: session, status } = useSession();
  const router = useRouter();
  const [title, setTitle] = useState('');
  const [content, setContent] = useState('');
  const [date, setDate] = useState(new Date().toISOString().slice(0, 10));
  const [images, setImages] = useState<PreviewImage[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (status === 'loading') {
    return (
      <div className="loading">
        <div className="spinner" />
      </div>
    );
  }

  if (!session) {
    router.push('/auth/signin');
    return null;
  }

  const addFiles = async (files: FileList | File[]) => {
    const arr = Array.from(files).filter((f) => f.type.startsWith('image/'));
    const newItems: PreviewImage[] = arr.map((file) => ({
      file,
      preview: URL.createObjectURL(file),
      uploading: true,
    }));
    setImages((prev) => [...prev, ...newItems]);

    for (let i = 0; i < arr.length; i++) {
      const formData = new FormData();
      formData.append('file', arr[i]);
      try {
        const res = await fetch('/api/upload', { method: 'POST', body: formData });
        const { url } = await res.json();
        setImages((prev) =>
          prev.map((img) =>
            img.file === arr[i] ? { ...img, uploading: false, url } : img
          )
        );
      } catch {
        setImages((prev) => prev.filter((img) => img.file !== arr[i]));
      }
    }
  };

  const removeImage = (index: number) => {
    setImages((prev) => {
      const next = [...prev];
      URL.revokeObjectURL(next[index].preview);
      next.splice(index, 1);
      return next;
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!content.trim() || !date) return;
    setSubmitting(true);

    const imageUrls = images.filter((i) => i.url).map((i) => i.url!);

    const res = await fetch('/api/diaries', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: title || date,
        content,
        date,
        imageUrls,
        authorLabel: 'めぐ',
      }),
    });

    setSubmitting(false);
    if (res.ok) {
      const { id } = await res.json();
      router.push(`/diary/${id}`);
    }
  };

  return (
    <>
      <div className="container">
        <div className="write-card">
          <h1>✏️ 日記を書く</h1>
          <form onSubmit={handleSubmit}>
            <div className="form-group">
              <label className="form-label" htmlFor="diary-date">日付</label>
              <input
                id="diary-date"
                type="date"
                className="form-input"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="diary-title">タイトル</label>
              <input
                id="diary-title"
                type="text"
                className="form-input"
                placeholder="今日のタイトル（省略可）"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="diary-content">本文</label>
              <textarea
                id="diary-content"
                className="form-textarea"
                placeholder="今日はどんな一日でしたか？"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label className="form-label">写真</label>
              <div
                className={`upload-area${dragOver ? ' drag-over' : ''}`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOver(false);
                  addFiles(e.dataTransfer.files);
                }}
              >
                📷 写真をドラッグ＆ドロップ、またはタップして選択
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/*"
                  multiple
                  style={{ display: 'none' }}
                  onChange={(e) => e.target.files && addFiles(e.target.files)}
                />
              </div>

              {images.length > 0 && (
                <div className="upload-previews">
                  {images.map((img, i) => (
                    <div key={i} className="upload-preview">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={img.preview} alt={`preview ${i}`} />
                      {img.uploading && (
                        <div style={{
                          position: 'absolute',
                          inset: 0,
                          background: 'rgba(255,255,255,0.6)',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          borderRadius: 8,
                        }}>
                          <div className="spinner" style={{ width: 20, height: 20, borderWidth: 2 }} />
                        </div>
                      )}
                      <button
                        type="button"
                        className="upload-preview-remove"
                        onClick={() => removeImage(i)}
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => router.push('/')}
              >
                キャンセル
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={submitting || !content.trim()}
              >
                {submitting ? '送信中…' : '投稿する'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>
  );
}
