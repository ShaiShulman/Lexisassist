'use client';

import { useRouter } from 'next/navigation';
import { Button } from '@/components/ui/button';
import { ArrowLeft } from 'lucide-react';

interface CaseHeaderProps {
  caseName: string;
  caseDescription?: string;
}

export function CaseHeader({ caseName, caseDescription }: CaseHeaderProps) {
  const router = useRouter();

  return (
    <div className="flex items-center gap-4 pb-6 border-b">
      <Button
        variant="ghost"
        size="icon"
        onClick={() => router.push('/')}
      >
        <ArrowLeft className="h-4 w-4" />
      </Button>
      <div>
        <h1 className="text-3xl font-bold">{caseName}</h1>
        {caseDescription && (
          <p className="text-muted-foreground mt-1">{caseDescription}</p>
        )}
      </div>
    </div>
  );
}
