'use client';
import Link from 'next/link';
import { useSession, signOut } from 'next-auth/react';
import Image from 'next/image';

export default function NavBar() {
  const { data: session, status } = useSession();

  // ログインしていない場合 or 読み込み中はナビゲーション非表示
  if (status === 'loading' || !session) return null;

  return (
    <nav className="nav">
      <div className="nav-inner">
        <Link href="/" className="nav-logo">
          ふたりの<span>日記</span>
        </Link>
        <div className="nav-actions">
          <Link href="/write" className="btn btn-primary">
            ✏️ 書く
          </Link>
          {session.user?.image && (
            <Image
              src={session.user.image}
              alt={session.user.name ?? ''}
              width={36}
              height={36}
              className="nav-avatar"
            />
          )}
          <button
            className="btn btn-ghost"
            onClick={() => signOut({ callbackUrl: '/auth/signin' })}
          >
            ログアウト
          </button>
        </div>
      </div>
    </nav>
  );
}
