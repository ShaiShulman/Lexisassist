'use client';

import { use } from 'react';
import { useCase } from '@/features/cases/hooks/use-cases';
import { CaseHeader } from '@/features/cases/components/case-header';
import { DocumentUpload } from '@/features/documents/components/document-upload';
import { DocumentList } from '@/features/documents/components/document-list';
import { QAInterface } from '@/features/qa/components/qa-interface';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

interface CaseDetailPageProps {
  params: Promise<{ caseId: string }>;
}

export default function CaseDetailPage({ params }: CaseDetailPageProps) {
  const resolvedParams = use(params);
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
        <CaseHeader caseName={caseData.name} caseDescription={caseData.description} />

        <Tabs defaultValue="qa" className="w-full">
          <TabsList className="grid w-full max-w-md grid-cols-2">
            <TabsTrigger value="qa">Q&A</TabsTrigger>
            <TabsTrigger value="documents">Documents</TabsTrigger>
          </TabsList>

          <TabsContent value="qa" className="mt-6">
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
          </TabsContent>

          <TabsContent value="documents" className="mt-6 space-y-6">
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
          </TabsContent>
        </Tabs>
      </div>
    </main>
  );
}
