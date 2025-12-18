'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useCases, useCreateCase, useDeleteCase } from '../hooks/use-cases';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { CaseForm } from './case-form';
import { formatDate } from '@/utils/format';
import { Folder, Plus, Trash2 } from 'lucide-react';

export function CaseList() {
  const router = useRouter();
  const { data, isLoading, error } = useCases();
  const createCase = useCreateCase();
  const deleteCase = useDeleteCase();

  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);

  const handleCreateCase = async (formData: { name: string; description?: string }) => {
    try {
      const result = await createCase.mutateAsync(formData);
      setIsCreateDialogOpen(false);
      router.push(`/cases/${result.data.id}`);
    } catch (error) {
      console.error('Failed to create case:', error);
    }
  };

  const handleDeleteCase = async (id: string) => {
    if (!confirm('Are you sure you want to delete this case?')) {
      return;
    }

    try {
      await deleteCase.mutateAsync(id);
    } catch (error) {
      console.error('Failed to delete case:', error);
    }
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center p-12">
        <p className="text-muted-foreground">Loading cases...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center p-12">
        <p className="text-destructive">Error loading cases. Please try again.</p>
      </div>
    );
  }

  const cases = data?.cases || [];

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold">Cases</h2>
          <p className="text-muted-foreground">
            Manage your litigation cases and documents
          </p>
        </div>
        <Button onClick={() => setIsCreateDialogOpen(true)}>
          <Plus className="mr-2 h-4 w-4" />
          New Case
        </Button>
      </div>

      {cases.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-12 text-center border-2 border-dashed rounded-lg">
          <Folder className="h-12 w-12 text-muted-foreground mb-4" />
          <h3 className="text-lg font-semibold mb-2">No cases yet</h3>
          <p className="text-muted-foreground mb-4">
            Get started by creating your first case
          </p>
          <Button onClick={() => setIsCreateDialogOpen(true)}>
            <Plus className="mr-2 h-4 w-4" />
            Create Case
          </Button>
        </div>
      ) : (
        <div className="border rounded-lg">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Description</TableHead>
                <TableHead>Documents</TableHead>
                <TableHead>Created</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {cases.map((caseItem) => (
                <TableRow
                  key={caseItem.id}
                  className="cursor-pointer"
                  onClick={() => router.push(`/cases/${caseItem.id}`)}
                >
                  <TableCell className="font-medium">{caseItem.name}</TableCell>
                  <TableCell className="max-w-md truncate">
                    {caseItem.description || (
                      <span className="text-muted-foreground">No description</span>
                    )}
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary">{caseItem.document_count} docs</Badge>
                  </TableCell>
                  <TableCell>{formatDate(caseItem.created_at, 'PP')}</TableCell>
                  <TableCell className="text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteCase(caseItem.id);
                      }}
                    >
                      <Trash2 className="h-4 w-4 text-destructive" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Create New Case</DialogTitle>
            <DialogDescription>
              Create a new litigation case to organize your documents and research.
            </DialogDescription>
          </DialogHeader>
          <CaseForm
            onSubmit={handleCreateCase}
            isLoading={createCase.isPending}
            onCancel={() => setIsCreateDialogOpen(false)}
          />
        </DialogContent>
      </Dialog>
    </div>
  );
}
