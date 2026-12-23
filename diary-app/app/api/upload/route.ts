import { NextResponse } from 'next/server';
import { getServerSession } from 'next-auth';
import { getStorage } from '@/lib/firebase-admin';
import { randomUUID } from 'crypto';

export async function POST(request: Request) {
  const session = await getServerSession();
  if (!session) {
    return NextResponse.json({ error: 'Unauthorized' }, { status: 401 });
  }

  const formData = await request.formData();
  const file = formData.get('file') as File;

  if (!file) {
    return NextResponse.json({ error: 'ファイルがありません' }, { status: 400 });
  }

  const bucket = getStorage().bucket();
  const ext = file.name.split('.').pop() ?? 'jpg';
  const filename = `diary-images/${randomUUID()}.${ext}`;
  const fileRef = bucket.file(filename);

  const buffer = Buffer.from(await file.arrayBuffer());
  await fileRef.save(buffer, {
    metadata: { contentType: file.type },
  });

  await fileRef.makePublic();
  const publicUrl = `https://storage.googleapis.com/${bucket.name}/${filename}`;

  return NextResponse.json({ url: publicUrl });
}
