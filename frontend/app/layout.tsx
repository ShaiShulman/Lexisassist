import type { Metadata } from 'next'
import { Inter } from 'next/font/google'
import { QueryProvider } from '@/services/query-provider'
import './globals.css'

const inter = Inter({ subsets: ['latin'] })

export const metadata: Metadata = {
  title: 'LexisAssist2 - Litigation Document AI',
  description: 'AI-powered litigation document analysis and Q&A',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className={inter.className}>
        <QueryProvider>
          {children}
        </QueryProvider>
      </body>
    </html>
  )
}
