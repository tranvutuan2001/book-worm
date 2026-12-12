'use client';

import { useState, useMemo, useEffect } from 'react';

interface PDFViewerProps {
  documentName: string | null;
}

export default function PDFViewer({ documentName }: PDFViewerProps) {
  const [currentPage, setCurrentPage] = useState(1);

  // Derive PDF URL from documentName
  const pdfUrl = useMemo(() => {
    if (!documentName) return null;
    return `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/documents/${encodeURIComponent(documentName)}/file`;
  }, [documentName]);

  // Keep the URL hash in sync with the visible page
  useEffect(() => {
    if (currentPage > 0) {
      window.location.hash = `page=${currentPage}`;
    }
  }, [currentPage]);

  // Listen for hash changes to jump to a page
  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash;
      const pageMatch = hash.match(/^#page=(\d+)$/);
      if (pageMatch) {
        setCurrentPage(Math.max(1, parseInt(pageMatch[1], 10)));
      }
    };

    window.addEventListener('hashchange', handleHashChange);
    handleHashChange(); // Handle initial hash

    return () => window.removeEventListener('hashchange', handleHashChange);
  }, []);

  const goToPage = (page: number) => {
    setCurrentPage(Math.max(1, page));
  };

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

  return (
    <div className="flex flex-col h-full bg-gray-100">
      {/* PDF toolbar */}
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

        <div className="flex items-center gap-2">
          <button
            onClick={() => goToPage(currentPage - 1)}
            disabled={currentPage === 1}
            className="p-1 rounded hover:bg-gray-100 disabled:opacity-50 disabled:cursor-not-allowed"
            aria-label="Previous page"
          >
            <svg
              className="w-5 h-5 text-gray-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M15 19l-7-7 7-7"
              />
            </svg>
          </button>
          <span className="text-sm text-gray-600">Page {currentPage}</span>
          <button
            onClick={() => goToPage(currentPage + 1)}
            className="p-1 rounded hover:bg-gray-100"
            aria-label="Next page"
          >
            <svg
              className="w-5 h-5 text-gray-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M9 5l7 7-7 7"
              />
            </svg>
          </button>
        </div>
      </div>

      {/* PDF viewer area */}
      <div className="flex-1 overflow-hidden relative">
        {pdfUrl && (
          <object
            data={`${pdfUrl}#page=${currentPage}`}
            type="application/pdf"
            className="w-full h-full"
            aria-label={`PDF viewer for ${documentName}`}
          >
            {/* Fallback for browsers that don't support PDF embedding */}
            <div className="flex flex-col items-center justify-center h-full p-8">
              <p className="text-gray-600 mb-4">
                Your browser does not support embedded PDFs.
              </p>
              <a
                href={pdfUrl}
                download
                className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors"
              >
                Download PDF
              </a>
            </div>
          </object>
        )}
      </div>
    </div>
  );
}