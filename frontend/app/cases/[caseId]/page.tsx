'use client';

import { use } from 'react';
import { useRouter } from 'next/navigation';
import { useCase } from '@/features/cases/hooks/use-cases';
import { DocumentUpload } from '@/features/documents/components/document-upload';
import { DocumentList } from '@/features/documents/components/document-list';
import { QAInterface } from '@/features/qa/components/qa-interface';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ArrowLeft } from 'lucide-react';

interface CaseDetailPageProps {
  params: Promise<{ caseId: string }>;
}

export default function CaseDetailPage({ params }: CaseDetailPageProps) {
  const resolvedParams = use(params);
  const router = useRouter();
  const { data: caseData, isLoading, error } = useCase(resolvedParams.caseId);

  if (isLoading) {
    return (
      <main className="container mx-auto py-8 px-4">
        <p>Loading case...</p>
      </main>
    );
  }

  if (error || !caseData) {
    return (
      <main className="container mx-auto py-8 px-4">
        <p className="text-destructive">Failed to load case. Please try again.</p>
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
            onClick={() => router.push('/')}
          >
            <ArrowLeft className="h-4 w-4" />
          </Button>
          <div>
            <h1 className="text-3xl font-bold">{caseData.name}</h1>
            {caseData.description && (
              <p className="text-muted-foreground mt-1">{caseData.description}</p>
            )}
          </div>
        </div>

        <Card>
          <CardHeader>
            <CardTitle>Upload Documents</CardTitle>
            <CardDescription>
              Upload PDF, DOCX, or XLSX files for analysis. Documents will be automatically
              processed to extract text, generate summaries, and create searchable chunks.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <DocumentUpload caseId={resolvedParams.caseId} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Documents</CardTitle>
            <CardDescription>
              View and manage all documents in this case
            </CardDescription>
          </CardHeader>
          <CardContent>
            <DocumentList caseId={resolvedParams.caseId} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Q&A</CardTitle>
            <CardDescription>
              Ask questions and get AI-powered answers with citations from your case documents
            </CardDescription>
          </CardHeader>
          <CardContent>
            <QAInterface caseId={resolvedParams.caseId} />
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
