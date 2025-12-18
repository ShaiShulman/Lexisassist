'use client';

import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { CitationCard } from './citation-card';
import { formatRelativeTime } from '@/utils/format';
import { Copy, Bot } from 'lucide-react';
import type { Answer } from '@/types';

interface AnswerDisplayProps {
  answer: Answer;
  caseId: string;
}

export function AnswerDisplay({ answer, caseId }: AnswerDisplayProps) {
  const copyAnswer = () => {
    navigator.clipboard.writeText(answer.answer);
  };

  return (
    <div className="space-y-4">
      <div className="flex items-start gap-3">
        <div className="p-2 rounded-full bg-primary/10 flex-shrink-0">
          <Bot className="h-5 w-5 text-primary" />
        </div>
        <div className="flex-1 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Badge variant="outline">{answer.model}</Badge>
              {answer.tokens_used && (
                <Badge variant="secondary" className="text-xs">
                  {answer.tokens_used.toLocaleString()} tokens
                </Badge>
              )}
              <span className="text-xs text-muted-foreground">
                {formatRelativeTime(answer.created_at)}
              </span>
            </div>
            <Button variant="ghost" size="sm" onClick={copyAnswer}>
              <Copy className="h-3 w-3 mr-1" />
              Copy
            </Button>
          </div>

          <div className="prose prose-sm max-w-none dark:prose-invert">
            <p className="whitespace-pre-wrap leading-relaxed">{answer.answer}</p>
          </div>

          {answer.citations && answer.citations.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-sm font-medium text-muted-foreground">
                Citations ({answer.citations.length})
              </h4>
              <div className="grid gap-2">
                {answer.citations.map((citation) => (
                  <CitationCard
                    key={citation.id}
                    citation={citation}
                    caseId={caseId}
                  />
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
