export interface Diary {
  id: string;
  author: 'husband' | 'wife';
  authorLabel: string;
  title: string;
  body: string;
  date: string;        // "YYYY-MM-DD"
  imageUrls: string[];
  source: string;
  createdAt: string;
}
