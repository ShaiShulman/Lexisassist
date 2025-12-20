'use client';

import { use } from 'react';
import { useRouter } from 'next/navigation';
import { useDocument } from '@/features/documents/hooks/use-documents';
import { DocumentStatus } from '@/features/documents/components/document-status';
import { ProcessingProgress } from '@/features/documents/components/processing-progress';
import { EntityList } from '@/features/documents/components/entity-list';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { ArrowLeft, FileText, Copy, Calendar } from 'lucide-react';
import { formatDate } from '@/utils/format';

interface DocumentDetailPageProps {
  params: Promise<{ caseId: string; documentId: string }>;
}

export default function DocumentDetailPage({ params }: DocumentDetailPageProps) {
  const resolvedParams = use(params);
  const router = useRouter();
  const { data: document, isLoading } = useDocument(resolvedParams.documentId);

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
  };

  if (isLoading) {
    return (
      <main className="container mx-auto py-8 px-4">
        <p>Loading document...</p>
      </main>
    );
  }

  if (!document) {
    return (
      <main className="container mx-auto py-8 px-4">
        <p className="text-destructive">Failed to load document. Please try again.</p>
      </main>
    );
  }

  return (
    <main className="container mx-auto py-8 px-4">
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => router.push(`/cases/${resolvedParams.caseId}`)}
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div className="flex-1">
            <div className="flex items-center gap-3">
              <FileText className="h-6 w-6 text-muted-foreground" />
              <h1 className="text-2xl font-bold">{document.original_filename}</h1>
            </div>
            <div className="flex items-center gap-3 mt-2">
              <DocumentStatus status={document.processing_status} />
              <Badge variant="outline">{document.file_type.toUpperCase()}</Badge>
              <span className="text-sm text-muted-foreground">
                Uploaded {formatDate(document.created_at, 'PPp')}
              </span>
            </div>
          </div>
        </div>

        {(document.processing_status === 'PENDING' ||
          document.processing_status === 'PROCESSING' ||
          document.processing_status === 'ERROR') && (
          <Card>
            <CardHeader>
              <CardTitle>Processing Status</CardTitle>
              <CardDescription>
                Track the progress of document processing
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ProcessingProgress
                status={document.processing_status}
                errorMessage={document.error_message}
              />
            </CardContent>
          </Card>
        )}

        {document.summary && (
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>{document.summary.title}</CardTitle>
                  <CardDescription className="flex items-center gap-2 mt-1">
                    {document.summary.document_date && (
                      <span className="flex items-center gap-1">
                        <Calendar className="h-3 w-3" />
                        {formatDate(document.summary.document_date, 'PP')}
                      </span>
                    )}
                    {document.summary.document_date && <span>•</span>}
                    <span>AI-generated using {document.summary.model}</span>
                  </CardDescription>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => copyToClipboard(document.summary!.summary)}
                >
                  <Copy className="h-4 w-4 mr-2" />
                  Copy Summary
                </Button>
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <h4 className="text-sm font-semibold mb-1">Description</h4>
                <p className="text-sm text-muted-foreground">
                  {document.summary.description}
                </p>
              </div>
              <div>
                <h4 className="text-sm font-semibold mb-1">Summary</h4>
                <div className="prose prose-sm max-w-none dark:prose-invert">
                  <p className="whitespace-pre-wrap text-sm">{document.summary.summary}</p>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        {document.entities && document.entities.length > 0 && (
          <EntityList
            entities={document.entities}
            title="Document Entities"
            description="People and organizations mentioned in this document"
          />
        )}

        {document.paragraphs && document.paragraphs.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle>Paragraphs ({document.paragraphs.length})</CardTitle>
              <CardDescription>
                Document chunks for semantic search and Q&A
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="space-y-4">
                {document.paragraphs.map((paragraph) => (
                  <div
                    key={paragraph.id}
                    id={`para-${paragraph.paragraph_index}`}
                    className="border rounded-lg p-4 space-y-3 scroll-mt-8"
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Badge variant="outline">¶ {paragraph.paragraph_index}</Badge>
                        {paragraph.page_number && (
                          <span className="text-xs text-muted-foreground">
                            Page {paragraph.page_number}
                          </span>
                        )}
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => copyToClipboard(paragraph.text)}
                      >
                        <Copy className="h-3 w-3 mr-1" />
                        Copy
                      </Button>
                    </div>
                    <p className="text-sm leading-relaxed whitespace-pre-wrap">
                      {paragraph.text}
                    </p>

                    {paragraph.entities && paragraph.entities.length > 0 && (
                      <div className="border-t pt-2">
                        <p className="text-xs font-semibold text-muted-foreground mb-1.5">
                          Entities in this paragraph:
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {paragraph.entities
                            .sort((a, b) => b.frequency - a.frequency)
                            .map((entity, idx) => (
                              <Badge
                                key={idx}
                                variant={entity.entity_type === 'PERSON' ? 'default' : 'secondary'}
                                className="text-xs"
                              >
                                {entity.entity_text} ({entity.frequency})
                              </Badge>
                            ))}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {document.processing_status === 'COMPLETED' &&
          (!document.paragraphs || document.paragraphs.length === 0) && (
            <Card>
              <CardContent className="py-8 text-center text-muted-foreground">
                No paragraphs available for this document
              </CardContent>
            </Card>
          )}
      </div>
    </main>
  );
}
