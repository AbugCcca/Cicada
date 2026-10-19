import type { Metadata } from 'next';
import './globals.css';
import './companions.css';
import './connections-board.css';
export const metadata: Metadata = { title: 'Cicada 蝉语 · 让知识成为表达', description: '留学生专业语言过渡学习助手。整理课程、积累双语表达、练习项目会议。' };
export default function RootLayout({ children }: Readonly<{children:React.ReactNode}>) { return <html lang="zh-CN"><body>{children}</body></html>; }
