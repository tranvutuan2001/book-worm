'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { getDocument, GlobalWorkerOptions } from 'pdfjs-dist';
import type { PDFDocumentProxy, PDFDocumentLoadingTask } from 'pdfjs-dist';
import { Citation } from '@/lib/schemas';
import { getPDFUrl } from '@/lib/api';

if (typeof window !== 'undefined') {
  GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).href;
}

interface PDFViewerProps {
  documentName: string | null;
  highlightCitation?: Citation | null;
  targetPage?: number | null;
  selectionId?: number;
}

interface TextPosition {
  left: number;
  top: number;
  width: number;
  height: number;
}

interface PageProps {
  pageNumber: number;
  pdf: PDFDocumentProxy;
  highlightCitation?: Citation | null;
  isTargetPage: boolean;
  selectionId?: number;
}

const FALLBACK_ASCENT = 0.8;

/**
 * Convert the cited text into a list of on-page boxes, one per text item
 * that overlaps the cited passage.
 *
 * pdf.js reports each text item's position in PDF user space: origin at the
 * page's bottom-left, y increasing upward, units in points. The page transform
 * below converts that to the CSS coordinate system, where the origin is the
 * page's top-left and y increases downward.
 */
function computeTextPositions(
  textItems: Array<{ str: string; transform: number[]; width: number; height: number }>,
  rawDims: { pageWidth: number; pageHeight: number; pageX: number; pageY: number },
  citationText: string
): TextPosition[] {
  const { pageWidth, pageHeight, pageX, pageY } = rawDims;

  // Build the page text as one string, tracking which item each character came
  // from, so a match can be mapped back to the items it covers.
  const itemSpans: Array<{ start: number; end: number; index: number }> = [];

  let pageText = '';
  for (let i = 0; i < textItems.length; i++) {
    const str = textItems[i].str;
    if (str.length === 0) continue;

    const start = pageText.length;
    pageText += str;
    const end = pageText.length;

    itemSpans.push({ start, end, index: i });
    pageText += ' ';
  }

  const normalizedCitation = citationText.replace(/\s+/g, ' ').trim();
  if (normalizedCitation.length === 0) return [];

  const matchStart = pageText
    .toLowerCase()
    .indexOf(normalizedCitation.toLowerCase());
  if (matchStart === -1) return [];
  const matchEnd = matchStart + normalizedCitation.length;

  // The cited text can cover several text items, so collect every item that
  // overlaps the matched range.
  const matchedIndices = new Set<number>();
  for (const span of itemSpans) {
    if (span.end <= matchStart || span.start >= matchEnd) continue;
    matchedIndices.add(span.index);
  }

  const positions: TextPosition[] = [];

  for (const [i, item] of textItems.entries()) {
    if (!matchedIndices.has(i)) continue;

    const [a, b, c, d, e, f] = item.transform;

    // Compose the page transform with the item's transform, matching pdf.js.
    // pageTransform = [1, 0, 0, -1, -pageX, pageY + pageHeight]
    const tx = [
      a,
      -b,
      c,
      -d,
      e - pageX,
      pageY + pageHeight - f,
    ];

    const fontHeight = Math.hypot(tx[2], tx[3]);
    const left = tx[4];
    const top = tx[5] - fontHeight * FALLBACK_ASCENT;

    positions.push({
      left: (100 * left) / pageWidth,
      top: (100 * top) / pageHeight,
      width: (100 * item.width) / pageWidth,
      height: (100 * (item.height || fontHeight)) / pageHeight,
    });
  }

  return positions;
}

function PDFPage({ pageNumber, pdf, highlightCitation, isTargetPage, selectionId }: PageProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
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

        if (highlightCitation && isTargetPage) {
          const textContent = await page.getTextContent();
          // The viewBox is the page's visible region in points. The raw dimensions
          // derived from it are what pdf.js's own TextLayer divides by, so the
          // highlight boxes line up with the rendered text at any scale.
          const [vx0, vy0, vx1, vy1] = viewport.viewBox;
          const positions = computeTextPositions(
            textContent.items as Array<{ str: string; transform: number[]; width: number; height: number }>,
            {
              pageWidth: vx1 - vx0,
              pageHeight: vy1 - vy0,
              pageX: vx0,
              pageY: vy0,
            },
            highlightCitation.text
          );
          if (!cancelled) {
            setTextPositions(positions);
          }
        } else {
          if (!cancelled) {
            setTextPositions([]);
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to render page');
        }
      }
    };

    // Only render the page when it comes into view, so a long document opens quickly.
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting) {
          renderPage();
        }
      },
      { threshold: 0 }
    );

    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => {
      cancelled = true;
      observer.disconnect();
    };
  }, [pdf, pageNumber, highlightCitation, isTargetPage, selectionId]);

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
    <div className="relative" ref={containerRef}>
      <canvas
        ref={canvasRef}
        className="w-full h-auto"
        aria-label={`Page ${pageNumber}`}
      />
      {textPositions.length > 0 && (
        <div className="absolute inset-0 pointer-events-none">
          {textPositions.map((pos, index) => (
            <div
              key={index}
              className="absolute bg-purple-300/50"
              style={{
                left: `${pos.left}%`,
                top: `${pos.top}%`,
                width: `${pos.width}%`,
                height: `${pos.height}%`,
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default function PDFViewer({ documentName, highlightCitation, targetPage, selectionId }: PDFViewerProps) {
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(0);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const pageRefs = useRef<Record<number, HTMLDivElement | null>>({});
  const loadingTaskRef = useRef<PDFDocumentLoadingTask | null>(null);

  useEffect(() => {
    if (!documentName) {
      if (loadingTaskRef.current) {
        loadingTaskRef.current.destroy();
        loadingTaskRef.current = null;
      }
      setPdf(null);
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);

    const loadPDF = async () => {
      try {
        const url = getPDFUrl(documentName);
        const loadingTask = getDocument({ url });

        // Destroy the old loading task before setting the new one.
        if (loadingTaskRef.current) {
          loadingTaskRef.current.destroy();
        }

        loadingTaskRef.current = loadingTask;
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

    return () => {
      if (loadingTaskRef.current) {
        loadingTaskRef.current.destroy();
        loadingTaskRef.current = null;
      }
    };
  }, [documentName]);

  useEffect(() => {
    if (!targetPage || !scrollContainerRef.current) return;

    const pageElement = pageRefs.current[targetPage];
    if (pageElement) {
      pageElement.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, [targetPage, selectionId]);

  const handleScroll = useCallback(() => {
    if (!scrollContainerRef.current || !pdf) return;

    const container = scrollContainerRef.current;
    const scrollTop = container.scrollTop;

    let closestPage = 1;
    let closestDistance = Infinity;

    for (let i = 1; i <= totalPages; i++) {
      const pageElement = pageRefs.current[i];
      if (!pageElement) continue;

      const rect = pageElement.getBoundingClientRect();
      const pageMiddle = rect.top + rect.height / 2;
      const scrollMiddle = scrollTop + container.clientHeight / 2;
      const distance = Math.abs(pageMiddle - scrollMiddle);

      if (distance < closestDistance) {
        closestDistance = distance;
        closestPage = i;
      }
    }

    setCurrentPage(closestPage);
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
                highlightCitation={highlightCitation}
                isTargetPage={targetPage === pageNum}
                selectionId={selectionId}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}