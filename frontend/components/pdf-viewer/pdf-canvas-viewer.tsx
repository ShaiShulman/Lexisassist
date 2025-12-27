"use client"

import { useState, useEffect, useRef, useMemo } from 'react'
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

interface PDFCanvasViewerProps {
  documentId: string
  highlightedParagraph?: {
    pageNumber: number
    bbox?: BoundingBox
  }
}

export function PDFCanvasViewer({ documentId, highlightedParagraph }: PDFCanvasViewerProps) {
  const [pageNumber, setPageNumber] = useState<number>(1)
  const [numPages, setNumPages] = useState<number>(0)
  const [scale, setScale] = useState<number>(1.5)
  const [pdfDoc, setPdfDoc] = useState<any>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [canvasRendered, setCanvasRendered] = useState(false)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const containerRef = useRef<HTMLDivElement>(null)

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'
  const pdfUrl = `${apiUrl}/documents/${documentId}/pdf`

  // Debug: Log props on mount and when they change
  useEffect(() => {
    console.log('PDFCanvasViewer props:', {
      documentId,
      highlightedParagraph,
      hasBbox: !!highlightedParagraph?.bbox
    })
  }, [documentId, highlightedParagraph])

  // Navigate to highlighted paragraph if provided
  useEffect(() => {
    if (highlightedParagraph?.pageNumber !== undefined) {
      setPageNumber(highlightedParagraph.pageNumber + 1) // Page numbers are 1-indexed
    }
  }, [highlightedParagraph?.pageNumber])

  // Load PDF.js library from CDN
  useEffect(() => {
    if (typeof window === 'undefined') return

    // Check if already loaded
    if ((window as any).pdfjsLib) {
      return
    }

    // Load PDF.js from CDN
    const script = document.createElement('script')
    script.src = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js'
    script.async = true
    document.body.appendChild(script)

    return () => {
      // Cleanup
      if (script.parentNode) {
        script.parentNode.removeChild(script)
      }
    }
  }, [])

  // Load PDF document once library is ready
  useEffect(() => {
    if (typeof window === 'undefined') return

    let mounted = true
    let checkInterval: NodeJS.Timeout

    async function loadPDF() {
      const pdfjsLib = (window as any).pdfjsLib
      if (!pdfjsLib) {
        // Wait for library to load
        checkInterval = setInterval(() => {
          if ((window as any).pdfjsLib && mounted) {
            clearInterval(checkInterval)
            loadPDF()
          }
        }, 100)
        return
      }

      try {
        // Set worker
        pdfjsLib.GlobalWorkerOptions.workerSrc = 'https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js'

        // Load PDF document
        const loadingTask = pdfjsLib.getDocument(pdfUrl)
        const pdf = await loadingTask.promise

        if (mounted) {
          setPdfDoc(pdf)
          setNumPages(pdf.numPages)
          setIsLoading(false)
        }
      } catch (error) {
        console.error('Error loading PDF:', error)
        if (mounted) {
          setIsLoading(false)
        }
      }
    }

    loadPDF()

    return () => {
      mounted = false
      if (checkInterval) {
        clearInterval(checkInterval)
      }
    }
  }, [pdfUrl])

  // Render current page
  useEffect(() => {
    if (!pdfDoc || !canvasRef.current) return

    async function renderPage() {
      try {
        setCanvasRendered(false)
        const page = await pdfDoc.getPage(pageNumber)
        const canvas = canvasRef.current!
        const context = canvas.getContext('2d')!

        const viewport = page.getViewport({ scale })

        canvas.height = viewport.height
        canvas.width = viewport.width

        const renderContext = {
          canvasContext: context,
          viewport: viewport
        }

        await page.render(renderContext).promise
        setCanvasRendered(true)

        // Debug logging
        if (highlightedParagraph?.bbox) {
          console.log('Highlight data:', {
            pageNumber,
            highlightPage: highlightedParagraph.pageNumber + 1,
            bbox: highlightedParagraph.bbox,
            canvasWidth: canvas.width,
            canvasHeight: canvas.height
          })
        }
      } catch (error) {
        console.error('Error rendering page:', error)
      }
    }

    renderPage()
  }, [pdfDoc, pageNumber, scale, highlightedParagraph])

  function previousPage() {
    setPageNumber((prev) => Math.max(1, prev - 1))
  }

  function nextPage() {
    setPageNumber((prev) => Math.min(numPages, prev + 1))
  }

  function zoomIn() {
    setScale((prev) => Math.min(3.0, prev + 0.2))
  }

  function zoomOut() {
    setScale((prev) => Math.max(0.5, prev - 0.2))
  }

  // Calculate highlight box position - memoize to avoid double calculation
  const highlightStyle = useMemo(() => {
    console.log('=== HIGHLIGHT CALCULATION START ===')
    console.log('canvasRendered:', canvasRendered)
    console.log('highlightedParagraph:', highlightedParagraph)
    console.log('pageNumber:', pageNumber)

    if (!canvasRendered) {
      console.log('❌ Skipping highlight: Canvas not rendered yet')
      return null
    }

    if (!highlightedParagraph?.bbox) {
      console.log('❌ Skipping highlight: No bbox data')
      return null
    }

    if (pageNumber !== highlightedParagraph.pageNumber + 1) {
      console.log('❌ Page mismatch:', pageNumber, 'vs', highlightedParagraph.pageNumber + 1)
      return null
    }

    const bbox = highlightedParagraph.bbox
    const canvas = canvasRef.current

    console.log('Canvas element:', canvas)
    console.log('Canvas dimensions:', { width: canvas?.width, height: canvas?.height })

    if (!canvas || canvas.width === 0 || canvas.height === 0) {
      console.log('❌ Canvas not ready')
      return null
    }

    // Calculate scaling from PDF coordinates to canvas pixels
    const scaleX = (canvas.width / bbox.pageWidth)
    const scaleY = (canvas.height / bbox.pageHeight)

    // PyMuPDF dict format bbox is already in top-left coordinate system
    // y0 = top edge, y1 = bottom edge (no transformation needed)
    const left = bbox.x0 * scaleX
    const top = bbox.y0 * scaleY
    const width = (bbox.x1 - bbox.x0) * scaleX
    const height = (bbox.y1 - bbox.y0) * scaleY

    console.log('✅ Rendering highlight:', {
      left,
      top,
      width,
      height,
      scaleX,
      scaleY,
      bbox,
      canvasWidth: canvas.width,
      canvasHeight: canvas.height,
      calculations: {
        'pageHeight - y0': bbox.pageHeight - bbox.y0,
        '(pageHeight - y0) * scaleY': (bbox.pageHeight - bbox.y0) * scaleY,
        'pageHeight - y1': bbox.pageHeight - bbox.y1,
        '(pageHeight - y1) * scaleY': (bbox.pageHeight - bbox.y1) * scaleY,
        'y1 - y0 (height in PDF)': bbox.y1 - bbox.y0
      }
    })
    console.log('Current formula: top = (pageHeight - y0) * scaleY')
    console.log('Alternative formula would give: top =', (bbox.pageHeight - bbox.y1) * scaleY)

    return {
      position: 'absolute' as const,
      left: `${left}px`,
      top: `${top}px`,
      width: `${width}px`,
      height: `${height}px`,
      backgroundColor: 'rgba(255, 255, 0, 0.3)',
      border: '2px solid rgba(255, 200, 0, 0.8)',
      pointerEvents: 'none' as const,
      zIndex: 10
    }
  }, [canvasRendered, highlightedParagraph, pageNumber])

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-full">
        <p className="text-gray-500">Loading PDF...</p>
      </div>
    )
  }

  return (
    <div className="flex flex-col h-full bg-gray-100">
      {/* PDF Canvas */}
      <div ref={containerRef} className="flex-1 overflow-auto relative">
        <div className="relative inline-block">
          <canvas ref={canvasRef} className="shadow-lg" />
          {highlightStyle && <div style={highlightStyle} />}
        </div>
      </div>

      {/* Controls */}
      <div className="border-t bg-white p-3 flex items-center justify-between flex-shrink-0">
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
            disabled={pageNumber >= numPages}
            variant="outline"
            size="sm"
          >
            Next
            <ChevronRight className="h-4 w-4 ml-1" />
          </Button>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-600">
            Page {pageNumber} of {numPages}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Button onClick={zoomOut} variant="outline" size="sm">
            <ZoomOut className="h-4 w-4" />
          </Button>
          <span className="text-sm text-gray-600 min-w-16 text-center">
            {Math.round(scale * 100)}%
          </span>
          <Button onClick={zoomIn} variant="outline" size="sm">
            <ZoomIn className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  )
}
