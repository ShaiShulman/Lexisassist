'use client';

import dynamic from 'next/dynamic';

// Dynamically import the PDFCanvasViewer with no SSR
export const PDFViewer = dynamic(
  () => import('./pdf-canvas-viewer').then((mod) => ({ default: mod.PDFCanvasViewer })),
  {
    ssr: false,
    loading: () => (
      <div className="flex items-center justify-center h-full p-8">
        <p className="text-gray-500">Loading PDF viewer...</p>
      </div>
    ),
  }
);
