'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist';
import type { PDFDocumentProxy } from 'pdfjs-dist';

// Set up the worker
if (typeof window !== 'undefined') {
  GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).href;
}

interface PDFViewerProps {
  documentName: string | null;
  highlightText?: string | null;
  targetPage?: number | null;
}

interface TextPosition {
  x: number;
  y: number;
  width: number;
  height: number;
}

interface PageProps {
  pageNumber: number;
  pdf: PDFDocumentProxy;
  highlightText?: string | null;
}

function PDFPage({ pageNumber, pdf, highlightText }: PageProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [rendered, setRendered] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [textPositions, setTextPositions] = useState<TextPosition[]>([]);

  useEffect(() => {
    let cancelled = false;

    const renderPage = async () => {
      if (!canvasRef.current) return;

      try {
        const page = await pdf.getPage(pageNumber);
        const viewport = page.getViewport({ scale: 1.5 });
        const canvas = canvasRef.current;

        canvas.height = viewport.height;
        canvas.width = viewport.width;

        const renderTask = page.render({
          canvas,
          viewport,
        });

        await renderTask.promise;

        if (!cancelled) {
          setRendered(true);
        }

        // Get text positions for highlighting
        if (highlightText) {
          const textContent = await page.getTextContent();
          const positions: TextPosition[] = [];

          // Split the highlight text into words for matching
          const highlightWords = highlightText.toLowerCase().split(/\s+/).filter(w => w.length > 2);

          for (const item of textContent.items) {
            if ('str' in item && item.str) {
              const itemText = item.str.toLowerCase();

              // Check if this text item contains any of the highlight words
              const hasMatch = highlightWords.some(word => itemText.includes(word));

              if (hasMatch) {
                // Store the position of this text
                const transform = item.transform;
                positions.push({
                  x: transform[4], // x position
                  y: transform[5], // y position
                  width: item.width || 0,
                  height: item.height || 20,
                });
              }
            }
          }

          if (!cancelled) {
            setTextPositions(positions);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to render page');
        }
      }
    };

    renderPage();

    return () => {
      cancelled = true;
    };
  }, [pdf, pageNumber, highlightText]);

  if (error) {
    return (
      <div className="flex items-center justify-center h-96 bg-gray-50">
        <p className="text-gray-600">Failed to render page {pageNumber}</p>
      </div>
    );
  }

  if (!rendered) {
    return (
      <div className="flex items-center justify-center h-96 bg-gray-50">
        <p className="text-gray-600">Loading page {pageNumber}...</p>
      </div>
    );
  }

  return (
    <div className="relative">
      <canvas
        ref={canvasRef}
        className="w-full h-auto"
        aria-label={`Page ${pageNumber}`}
      />
      {highlightText && textPositions.length > 0 && (
        <div className="absolute inset-0 pointer-events-none">
          {textPositions.map((pos, index) => (
            <div
              key={index}
              className="absolute bg-yellow-300/50"
              style={{
                left: `${pos.x}px`,
                top: `${pos.y}px`,
                width: `${pos.width}px`,
                height: `${pos.height}px`,
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default function PDFViewer({ documentName, highlightText, targetPage }: PDFViewerProps) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const pageRefs = useRef<Record<number, HTMLDivElement | null>>({});

  // Load the PDF
  useEffect(() => {
    if (!documentName) {
      setPdf(null);
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);

    const loadPDF = async () => {
      try {
        const url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/documents/${encodeURIComponent(documentName)}/file`;

        const loadingTask = getDocument({ url });
        const pdfDoc = await loadingTask.promise;

        setPdf(pdfDoc);
        setTotalPages(pdfDoc.numPages);
        setCurrentPage(1);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load PDF');
        setPdf(null);
      } finally {
        setLoading(false);
      }
    };

    loadPDF();
  }, [documentName]);

  // Scroll to target page when it changes
  useEffect(() => {
    if (!targetPage || !scrollContainerRef.current) return;

    const pageElement = pageRefs.current[targetPage];
    if (pageElement) {
      pageElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [targetPage]);

  // Track current page as user scrolls
  const handleScroll = useCallback(() => {
    if (!scrollContainerRef.current || !pdf) return;

    const container = scrollContainerRef.current;
    const scrollTop = container.scrollTop;
    const pageHeight = container.scrollHeight / totalPages;
    const page = Math.floor(scrollTop / pageHeight) + 1;

    setCurrentPage(Math.max(1, Math.min(page, totalPages)));
  }, [pdf, totalPages]);

  useEffect(() => {
    const container = scrollContainerRef.current;
    if (!container) return;

    container.addEventListener('scroll', handleScroll);
    return () => container.removeEventListener('scroll', handleScroll);
  }, [handleScroll]);

  if (!documentName) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-50">
        <div className="text-center p-8">
          <svg
            className="mx-auto h-16 w-16 text-gray-400 mb-4"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"
            />
          </svg>
          <p className="text-gray-600 text-lg">No document selected</p>
          <p className="text-gray-500 text-sm mt-2">
            Select a document from the sidebar to view it here
          </p>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-50">
        <div className="text-center p-8">
          <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-purple-600 mx-auto mb-4"></div>
          <p className="text-gray-600">Loading PDF...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-50">
        <div className="text-center p-8">
          <svg
            className="mx-auto h-16 w-16 text-red-400 mb-4"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
            />
          </svg>
          <p className="text-gray-600 text-lg">Couldn&apos;t load this PDF</p>
          <p className="text-gray-500 text-sm mt-2">{error}</p>
        </div>
      </div>
    );
  }

  if (!pdf) {
    return (
      <div className="flex items-center justify-center h-full bg-gray-50">
        <div className="text-center p-8">
          <p className="text-gray-600">No PDF loaded</p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full bg-gray-100">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 bg-white border-b border-gray-200">
        <div className="flex items-center gap-2">
          <svg
            className="w-5 h-5 text-purple-600"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"
            />
          </svg>
          <span className="text-sm font-medium text-gray-700 truncate max-w-xs">
            {documentName}
          </span>
        </div>

        <div className="text-sm text-gray-600">
          Page {currentPage} of {totalPages}
        </div>
      </div>

      {/* PDF viewer area */}
      <div
        ref={scrollContainerRef}
        className="flex-1 overflow-y-auto"
        onScroll={handleScroll}
      >
        <div className="p-4 space-y-4">
          {Array.from({ length: totalPages }, (_, i) => i + 1).map((pageNum) => (
            <div
              key={pageNum}
              ref={(el) => {
                pageRefs.current[pageNum] = el;
              }}
            >
              <PDFPage
                pageNumber={pageNum}
                pdf={pdf}
                highlightText={highlightText}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}