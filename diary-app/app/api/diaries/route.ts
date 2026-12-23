import { NextResponse } from 'next/server';
import { getServerSession } from 'next-auth';
import { getFirestore } from '@/lib/firebase-admin';
import type { Diary } from '@/lib/types';

export async function GET() {
  const session = await getServerSession();
  if (!session) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const db = getFirestore();
  const snapshot = await db
    .collection('diaries')
    .orderBy('date', 'desc')
    .orderBy('createdAt', 'desc')
    .limit(100)
    .get();

  const diaries: Diary[] = snapshot.docs.map((doc) => ({
    id: doc.id,
    ...(doc.data() as Omit<Diary, 'id'>),
  }));

  return NextResponse.json(diaries);
}

export async function POST(request: Request) {
  const session = await getServerSession();
  if (!session) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const body = await request.json();
  const { title, content, date, imageUrls, authorLabel } = body;

  if (!content || !date) {
    return NextResponse.json({ error: '本文と日付は必須です' }, { status: 400 });
  }

  const db = getFirestore();
  const doc = await db.collection('diaries').add({
    author: 'wife',
    authorLabel: authorLabel || 'めぐ',
    title: title || date,
    body: content,
    date,
    imageUrls: imageUrls || [],
    source: 'web',
    createdAt: new Date().toISOString(),
  });

  return NextResponse.json({ id: doc.id, status: 'ok' });
}
