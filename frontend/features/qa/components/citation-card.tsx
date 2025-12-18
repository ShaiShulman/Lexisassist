'use client';

import { useState } from 'react';
import { Card } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { FileText, ExternalLink } from 'lucide-react';
import { formatPercentage } from '@/utils/format';
import type { Citation } from '@/types';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { useRouter } from 'next/navigation';

interface CitationCardProps {
  citation: Citation;
  caseId: string;
}

export function CitationCard({ citation, caseId }: CitationCardProps) {
  const router = useRouter();
  const [showDialog, setShowDialog] = useState(false);

  const handleClick = () => {
    setShowDialog(true);
  };

  const viewInDocument = () => {
    router.push(
      `/cases/${caseId}/documents/${citation.document_id}#para-${citation.paragraph_index}`
    );
  };

  return (
    <>
      <Card
        className="p-3 cursor-pointer hover:bg-accent transition-colors"
        onClick={handleClick}
      >
      <div className="space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <FileText className="h-4 w-4 text-muted-foreground flex-shrink-0" />
            <span className="text-sm font-medium truncate">
              {citation.document_filename}
            </span>
          </div>
          <Badge variant="outline" className="flex-shrink-0">
            ¶{citation.paragraph_index}
          </Badge>
        </div>

        <p className="text-xs text-muted-foreground line-clamp-2">
          {citation.paragraph_text.substring(0, 150)}
          {citation.paragraph_text.length > 150 ? '...' : ''}
        </p>

        <div className="flex items-center justify-between">
          <span className="text-xs text-muted-foreground">
            Relevance: {formatPercentage(citation.similarity_score)}
          </span>
          <span className="text-xs text-primary">Click to view →</span>
        </div>
      </div>
    </Card>

    <Dialog open={showDialog} onOpenChange={setShowDialog}>
      <DialogContent className="max-w-3xl max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <FileText className="h-5 w-5" />
            {citation.document_filename}
          </DialogTitle>
          <DialogDescription>
            Paragraph {citation.paragraph_index} • Relevance: {formatPercentage(citation.similarity_score)}
          </DialogDescription>
        </DialogHeader>
        <div className="mt-4">
          <div className="prose prose-sm max-w-none dark:prose-invert">
            <p className="whitespace-pre-wrap leading-relaxed text-foreground">
              {citation.paragraph_text}
            </p>
          </div>
        </div>
        <div className="mt-6 flex justify-end">
          <Button variant="outline" onClick={viewInDocument}>
            <ExternalLink className="h-4 w-4 mr-2" />
            View in Document
          </Button>
        </div>
      </DialogContent>
    </Dialog>
    </>
  );
}
