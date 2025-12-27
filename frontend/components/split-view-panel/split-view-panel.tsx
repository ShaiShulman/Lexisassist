'use client';

import { PDFViewer } from '@/components/pdf-viewer';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { X } from 'lucide-react';
import type { Citation } from '@/types';

interface SplitViewPanelProps {
  answer: React.ReactNode;
  citation: Citation | null;
  onClose: () => void;
}

export function SplitViewPanel({ answer, citation, onClose }: SplitViewPanelProps) {
  if (!citation) {
    return (
      <div className="w-full">
        {answer}
      </div>
    );
  }

  const hasBbox = citation.bbox_x0 !== null && citation.bbox_y0 !== null &&
                  citation.bbox_x1 !== null && citation.bbox_y1 !== null &&
                  citation.page_width !== null && citation.page_height !== null;

  console.log('=== SPLIT VIEW PANEL ===')
  console.log('Citation:', citation)
  console.log('hasBbox:', hasBbox)
  console.log('bbox data:', {
    x0: citation.bbox_x0,
    y0: citation.bbox_y0,
    x1: citation.bbox_x1,
    y1: citation.bbox_y1,
    pageWidth: citation.page_width,
    pageHeight: citation.page_height,
    pageNumber: citation.page_number
  })

  const highlightedParagraph = hasBbox ? {
    pageNumber: citation.page_number!,
    bbox: {
      x0: citation.bbox_x0!,
      y0: citation.bbox_y0!,
      x1: citation.bbox_x1!,
      y1: citation.bbox_y1!,
      pageWidth: citation.page_width!,
      pageHeight: citation.page_height!
    }
  } : undefined

  console.log('Passing to PDFViewer:', {
    documentId: citation.document_id,
    highlightedParagraph
  })

  return (
    <div className="flex gap-4 h-full">
      {/* Left side: Answer (30%) */}
      <div className="w-[30%] overflow-auto">
        {answer}
      </div>

      {/* Right side: PDF Preview (70%) */}
      <div className="w-[70%] flex flex-col">
        <Card className="h-full flex flex-col">
          <CardHeader className="flex-none pb-3">
            <div className="flex items-center justify-between">
              <div className="flex-1">
                <CardTitle className="text-base">{citation.document_filename}</CardTitle>
                <CardDescription className="text-sm">
                  Paragraph {citation.paragraph_index}
                  {citation.page_number !== null && ` • Page ${citation.page_number + 1}`}
                </CardDescription>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={onClose}
                className="flex-shrink-0"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>
          </CardHeader>

          {/* Top 30%: Paragraph text */}
          <CardContent className="h-[30%] flex-none overflow-auto border-b pb-4">
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {citation.paragraph_text}
            </p>
          </CardContent>

          {/* Bottom 70%: PDF viewer */}
          <CardContent className="h-[70%] flex-1 p-0 overflow-hidden">
            <PDFViewer
              documentId={citation.document_id}
              highlightedParagraph={highlightedParagraph}
            />
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
