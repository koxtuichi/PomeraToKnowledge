import { NextResponse } from 'next/server';
import { getServerSession } from 'next-auth';
import { getFirestore } from '@/lib/firebase-admin';
import type { Diary } from '@/lib/types';

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const session = await getServerSession();
  if (!session) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const { id } = await params;
  const db = getFirestore();
  const doc = await db.collection('diaries').doc(id).get();

  if (!doc.exists) {
    return NextResponse.json({ error: '見つかりません' }, { status: 404 });
  }

  const diary: Diary = { id: doc.id, ...(doc.data() as Omit<Diary, 'id'>) };
  return NextResponse.json(diary);
}
