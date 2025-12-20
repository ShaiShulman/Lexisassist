'use client';

import { useRouter } from 'next/navigation';
import { useDocuments, useDeleteDocument } from '../hooks/use-documents';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Button } from '@/components/ui/button';
import { DocumentStatus } from './document-status';
import { formatDate } from '@/utils/format';
import { FileText, Trash2, Eye } from 'lucide-react';

interface DocumentListProps {
  caseId: string;
}

export function DocumentList({ caseId }: DocumentListProps) {
  const router = useRouter();
  const { data, isLoading } = useDocuments(caseId);
  const deleteDocument = useDeleteDocument(caseId);

  const handleDelete = async (documentId: string, e: React.MouseEvent) => {
    e.stopPropagation();

    if (!confirm('Are you sure you want to delete this document?')) {
      return;
    }

    try {
      await deleteDocument.mutateAsync(documentId);
    } catch (error) {
      console.error('Failed to delete document:', error);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-8">
        <p className="text-muted-foreground">Loading documents...</p>
      </div>
    );
  }

  const documents = data?.documents || [];

  if (documents.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-8 text-center border-2 border-dashed rounded-lg">
        <FileText className="h-12 w-12 text-muted-foreground mb-4" />
        <h3 className="text-lg font-semibold mb-2">No documents yet</h3>
        <p className="text-muted-foreground">
          Upload documents to get started with analysis
        </p>
      </div>
    );
  }

  return (
    <div className="border rounded-lg">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Filename</TableHead>
            <TableHead>Type</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Summary Preview</TableHead>
            <TableHead>Uploaded</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {documents.map((doc) => (
            <TableRow
              key={doc.id}
              className="cursor-pointer"
              onClick={() => router.push(`/cases/${caseId}/documents/${doc.id}`)}
            >
              <TableCell className="font-medium">
                <div className="flex items-center gap-2">
                  <FileText className="h-4 w-4 text-muted-foreground" />
                  {doc.original_filename}
                </div>
              </TableCell>
              <TableCell>
                <span className="text-xs text-muted-foreground uppercase">
                  {doc.file_type}
                </span>
              </TableCell>
              <TableCell>
                <DocumentStatus
                  status={doc.processing_status}
                  processingStep={doc.processing_step}
                />
              </TableCell>
              <TableCell className="max-w-xs">
                {doc.summary ? (
                  <p className="text-sm text-muted-foreground truncate">
                    {doc.summary.description}
                  </p>
                ) : (
                  <span className="text-sm text-muted-foreground">
                    {doc.processing_status === 'ERROR'
                      ? doc.error_message || 'Processing failed'
                      : 'Processing...'}
                  </span>
                )}
              </TableCell>
              <TableCell>{formatDate(doc.created_at, 'PP')}</TableCell>
              <TableCell className="text-right">
                <div className="flex items-center justify-end gap-2">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={(e) => {
                      e.stopPropagation();
                      router.push(`/cases/${caseId}/documents/${doc.id}`);
                    }}
                  >
                    <Eye className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={(e) => handleDelete(doc.id, e)}
                  >
                    <Trash2 className="h-4 w-4 text-destructive" />
                  </Button>
                </div>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
