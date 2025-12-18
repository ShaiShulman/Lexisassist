'use client';

import { useEffect, useRef, useState } from 'react';
import { useQAHistory, useAskQuestion } from '../hooks/use-qa';
import { QuestionInput } from './question-input';
import { AnswerDisplay } from './answer-display';
import { MessageSquare, User, Loader2 } from 'lucide-react';
import { formatRelativeTime } from '@/utils/format';

interface QAInterfaceProps {
  caseId: string;
}

export function QAInterface({ caseId }: QAInterfaceProps) {
  const { data, isLoading } = useQAHistory(caseId);
  const { mutate: askQuestion, isPending } = useAskQuestion(caseId);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const [maxDocuments, setMaxDocuments] = useState(100); // Default to 100 documents

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [data?.queries]);

  const handleAskQuestion = (question: string) => {
    askQuestion({ question, maxDocuments });
  };

  // Reverse sort so oldest is at bottom (newest at top)
  const queries = data?.queries ? [...data.queries].reverse() : [];

  return (
    <div className="space-y-4">
      {queries.length === 0 && !isLoading ? (
        <div className="flex flex-col items-center justify-center p-12 text-center border-2 border-dashed rounded-lg">
          <MessageSquare className="h-12 w-12 text-muted-foreground mb-4" />
          <h3 className="text-lg font-semibold mb-2">No questions yet</h3>
          <p className="text-muted-foreground mb-4">
            Ask a question to get AI-powered answers from your case documents
          </p>
        </div>
      ) : (
        <div className="space-y-6 max-h-[600px] overflow-y-auto p-4 border rounded-lg">
          {queries.map((qa) => (
            <div key={qa.query_id} className="space-y-4">
              {/* Question */}
              <div className="flex items-start gap-3 justify-end">
                <div className="flex-1 max-w-[80%]">
                  <div className="bg-primary text-primary-foreground rounded-lg p-4">
                    <p className="whitespace-pre-wrap">{qa.question}</p>
                  </div>
                  <div className="flex items-center gap-2 mt-1 justify-end">
                    <User className="h-3 w-3 text-muted-foreground" />
                    <span className="text-xs text-muted-foreground">
                      {formatRelativeTime(qa.created_at)}
                    </span>
                  </div>
                </div>
              </div>

              {/* Answer */}
              <div className="bg-muted/50 rounded-lg p-4">
                <AnswerDisplay answer={qa} caseId={caseId} />
              </div>
            </div>
          ))}

          {isPending && (
            <div className="flex items-center gap-2 text-muted-foreground p-4">
              <Loader2 className="h-5 w-5 animate-spin" />
              <span>Generating answer...</span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      )}

      <div className="flex items-center gap-4 p-4 border rounded-lg bg-muted/30">
        <label htmlFor="max-docs" className="text-sm font-medium whitespace-nowrap">
          Documents to search:
        </label>
        <input
          id="max-docs"
          type="number"
          min="1"
          max="1000"
          value={maxDocuments}
          onChange={(e) => setMaxDocuments(parseInt(e.target.value) || 100)}
          className="w-24 px-3 py-1 border rounded-md text-sm"
        />
        <span className="text-sm text-muted-foreground">
          (1-1000 documents)
        </span>
      </div>

      <QuestionInput onSubmit={handleAskQuestion} isLoading={isPending} />
    </div>
  );
}
