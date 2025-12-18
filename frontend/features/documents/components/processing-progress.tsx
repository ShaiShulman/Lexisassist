import { CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react';
import type { Document } from '@/types';
import { cn } from '@/utils/cn';

interface ProcessingProgressProps {
  status: Document['processing_status'];
  errorMessage?: string | null;
}

interface ProcessingStep {
  id: string;
  label: string;
  completedStates: Document['processing_status'][];
}

const processingSteps: ProcessingStep[] = [
  {
    id: 'uploaded',
    label: 'Uploaded',
    completedStates: ['PENDING', 'PROCESSING', 'COMPLETED'],
  },
  {
    id: 'extracting',
    label: 'Extracting text',
    completedStates: ['PROCESSING', 'COMPLETED'],
  },
  {
    id: 'summarizing',
    label: 'Generating summary',
    completedStates: ['PROCESSING', 'COMPLETED'],
  },
  {
    id: 'chunking',
    label: 'Creating chunks',
    completedStates: ['PROCESSING', 'COMPLETED'],
  },
  {
    id: 'embedding',
    label: 'Generating embeddings',
    completedStates: ['COMPLETED'],
  },
];

export function ProcessingProgress({ status, errorMessage }: ProcessingProgressProps) {
  const isCompleted = status === 'COMPLETED';
  const isError = status === 'ERROR';
  const isProcessing = status === 'PROCESSING';

  return (
    <div className="space-y-4">
      <div className="space-y-3">
        {processingSteps.map((step, index) => {
          const isStepCompleted = step.completedStates.includes(status);
          const isCurrentStep = isProcessing && index === 1; // Simplified: assume processing if not completed

          return (
            <div key={step.id} className="flex items-center gap-3">
              {isError ? (
                <XCircle className="h-5 w-5 text-destructive flex-shrink-0" />
              ) : isStepCompleted ? (
                <CheckCircle2 className="h-5 w-5 text-green-600 flex-shrink-0" />
              ) : isCurrentStep ? (
                <Loader2 className="h-5 w-5 text-primary animate-spin flex-shrink-0" />
              ) : (
                <Circle className="h-5 w-5 text-muted-foreground flex-shrink-0" />
              )}
              <span
                className={cn(
                  'text-sm',
                  isStepCompleted
                    ? 'text-foreground font-medium'
                    : isCurrentStep
                    ? 'text-primary font-medium'
                    : 'text-muted-foreground'
                )}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>

      {isCompleted && (
        <div className="flex items-center gap-2 p-3 bg-green-50 dark:bg-green-950 rounded-md border border-green-200 dark:border-green-800">
          <CheckCircle2 className="h-4 w-4 text-green-600" />
          <p className="text-sm text-green-900 dark:text-green-100">
            Processing completed successfully
          </p>
        </div>
      )}

      {isError && errorMessage && (
        <div className="flex items-start gap-2 p-3 bg-destructive/10 rounded-md border border-destructive/30">
          <XCircle className="h-4 w-4 text-destructive mt-0.5 flex-shrink-0" />
          <p className="text-sm text-destructive">{errorMessage}</p>
        </div>
      )}
    </div>
  );
}
