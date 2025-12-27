"use client"

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from 'lucide-react'

interface BoundingBox {
  x0: number
  y0: number
  x1: number
  y1: number
  pageWidth: number
  pageHeight: number
}

interface PDFViewerProps {
  documentId: string
  highlightedParagraph?: {
    pageNumber: number
    bbox?: BoundingBox
  }
}

export function PDFViewer({ documentId, highlightedParagraph }: PDFViewerProps) {
  const [pageNumber, setPageNumber] = useState<number>(1)
  const [scale, setScale] = useState<number>(1.0)

  // Navigate to highlighted paragraph if provided
  useEffect(() => {
    if (highlightedParagraph?.pageNumber !== undefined) {
      setPageNumber(highlightedParagraph.pageNumber + 1) // Page numbers are 1-indexed in display
    }
  }, [highlightedParagraph?.pageNumber])

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
  const pdfUrl = `${apiUrl}/documents/${documentId}/pdf#page=${pageNumber}&zoom=${scale * 100}`

  function previousPage() {
    setPageNumber((prev) => Math.max(1, prev - 1))
  }

  function nextPage() {
    setPageNumber((prev) => prev + 1)
  }

  function zoomIn() {
    setScale((prev) => Math.min(2.0, prev + 0.1))
  }

  function zoomOut() {
    setScale((prev) => Math.max(0.5, prev - 0.1))
  }

  return (
    <div className="flex flex-col h-full">
      {/* PDF Document */}
      <div className="flex-1 overflow-hidden bg-gray-100 relative">
        <object
          data={pdfUrl}
          type="application/pdf"
          className="w-full h-full"
        >
          <div className="p-4 text-center">
            <p className="mb-2">Unable to display PDF in browser.</p>
            <a
              href={pdfUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary underline"
            >
              Open PDF in new tab
            </a>
          </div>
        </object>

        {/* Highlight overlay - positioned absolute over the PDF */}
        {highlightedParagraph?.bbox && pageNumber === (highlightedParagraph.pageNumber + 1) && (
          <div className="absolute inset-0 pointer-events-none">
            <div className="relative w-full h-full">
              <HighlightOverlay
                bbox={highlightedParagraph.bbox}
                scale={scale}
              />
            </div>
          </div>
        )}
      </div>

      {/* Page Navigation */}
      <div className="border-t bg-white p-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Button
            onClick={previousPage}
            disabled={pageNumber <= 1}
            variant="outline"
            size="sm"
          >
            <ChevronLeft className="h-4 w-4 mr-1" />
            Previous
          </Button>
          <Button
            onClick={nextPage}
            variant="outline"
            size="sm"
          >
            Next
            <ChevronRight className="h-4 w-4 ml-1" />
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-600">Page {pageNumber}</span>
        </div>

        <div className="flex items-center gap-2">
          <Button
            onClick={zoomOut}
            variant="outline"
            size="sm"
          >
            <ZoomOut className="h-4 w-4" />
          </Button>
          <span className="text-sm text-gray-600 min-w-16 text-center">
            {Math.round(scale * 100)}%
          </span>
          <Button
            onClick={zoomIn}
            variant="outline"
            size="sm"
          >
            <ZoomIn className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  )
}

interface HighlightOverlayProps {
  bbox: BoundingBox
  scale: number
}

function HighlightOverlay({ bbox, scale }: HighlightOverlayProps) {
  // Calculate position based on PDF coordinates and current scale
  // This is approximate positioning over the iframe
  const baseWidth = 800 // Approximate base width
  const scaledWidth = baseWidth * scale

  const scaleX = scaledWidth / bbox.pageWidth
  const scaleY = scaleX // Maintain aspect ratio

  const left = bbox.x0 * scaleX
  const top = (bbox.pageHeight - bbox.y1) * scaleY // Flip Y axis
  const width = (bbox.x1 - bbox.x0) * scaleX
  const height = (bbox.y1 - bbox.y0) * scaleY

  return (
    <div
      style={{
        position: 'absolute',
        left: `${left}px`,
        top: `${top}px`,
        width: `${width}px`,
        height: `${height}px`,
        backgroundColor: 'rgba(255, 255, 0, 0.3)',
        border: '2px solid rgba(255, 200, 0, 0.8)',
        pointerEvents: 'none',
        zIndex: 10,
      }}
    />
  )
}
