import { Badge } from '@/components/ui/badge';
import type { Document } from '@/types';

interface DocumentStatusProps {
  status: Document['processing_status'];
}

export function DocumentStatus({ status }: DocumentStatusProps) {
  const statusConfig = {
    PENDING: {
      variant: 'pending' as const,
      label: 'Pending',
    },
    PROCESSING: {
      variant: 'warning' as const,
      label: 'Processing',
    },
    COMPLETED: {
      variant: 'success' as const,
      label: 'Completed',
    },
    ERROR: {
      variant: 'destructive' as const,
      label: 'Error',
    },
  };

  const config = statusConfig[status];

  return <Badge variant={config.variant}>{config.label}</Badge>;
}
