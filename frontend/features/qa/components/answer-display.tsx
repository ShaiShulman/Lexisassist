'use client';

import { useMemo } from 'react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { CitationCard } from './citation-card';
import { formatRelativeTime } from '@/utils/format';
import { Copy, Bot } from 'lucide-react';
import type { Answer, Citation } from '@/types';

interface AnswerDisplayProps {
  answer: Answer;
  caseId: string;
  onCitationClick?: (citation: Citation) => void;
}

interface ParsedSegment {
  type: 'text' | 'citation';
  content: string;
  citationNumber?: number;
  citation?: Citation;
}

export function AnswerDisplay({ answer, caseId, onCitationClick }: AnswerDisplayProps) {
  const copyAnswer = () => {
    navigator.clipboard.writeText(answer.answer);
  };

  // Parse answer text and replace citation markers with numbered tags
  const parsedAnswer = useMemo(() => {
    const segments: ParsedSegment[] = [];
    let currentIndex = 0;
    let citationCounter = 1;

    // Pattern to match citations like [Doc abc12345, ¶5] (8-char hex doc ID)
    const citationPattern = /\[Doc ([a-f0-9]+), ¶(\d+)\]/g;

    let match;
    while ((match = citationPattern.exec(answer.answer)) !== null) {
      // Add text before citation
      if (match.index > currentIndex) {
        segments.push({
          type: 'text',
          content: answer.answer.slice(currentIndex, match.index)
        });
      }

      // Find matching citation from citations array
      // Backend uses first 8 chars of document UUID
      const docIdShort = match[1].trim();
      const paragraphIndex = parseInt(match[2]);

      const matchingCitation = answer.citations.find(
        c => c.document_id.startsWith(docIdShort) && c.paragraph_index === paragraphIndex
      );

      // Add citation tag
      segments.push({
        type: 'citation',
        content: match[0],
        citationNumber: citationCounter,
        citation: matchingCitation
      });

      citationCounter++;
      currentIndex = match.index + match[0].length;
    }

    // Add remaining text
    if (currentIndex < answer.answer.length) {
      segments.push({
        type: 'text',
        content: answer.answer.slice(currentIndex)
      });
    }

    return segments;
  }, [answer.answer, answer.citations]);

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
            <div className="whitespace-pre-wrap leading-relaxed">
              {parsedAnswer.map((segment, idx) => {
                if (segment.type === 'text') {
                  return <span key={idx}>{segment.content}</span>;
                } else {
                  return (
                    <sup
                      key={idx}
                      className={`text-primary font-semibold mx-0.5 ${
                        onCitationClick && segment.citation ? 'cursor-pointer hover:underline' : ''
                      }`}
                      onClick={() => {
                        if (onCitationClick && segment.citation) {
                          onCitationClick(segment.citation);
                        }
                      }}
                    >
                      [{segment.citationNumber}]
                    </sup>
                  );
                }
              })}
            </div>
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
