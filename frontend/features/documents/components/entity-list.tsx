'use client';

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import type { DocumentEntity, ParagraphEntity } from '@/types';

interface EntityListProps {
  entities: DocumentEntity[] | ParagraphEntity[];
  title?: string;
  description?: string;
}

export function EntityList({ entities, title = 'Named Entities', description }: EntityListProps) {
  // Group entities by type
  const persons = entities.filter((e) => e.entity_type === 'PERSON');
  const orgs = entities.filter((e) => e.entity_type === 'ORG');

  // Sort by frequency descending
  const sortedPersons = [...persons].sort((a, b) => b.frequency - a.frequency);
  const sortedOrgs = [...orgs].sort((a, b) => b.frequency - a.frequency);

  if (entities.length === 0) {
    return null;
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
      </CardHeader>
      <CardContent>
        <Tabs defaultValue="persons" className="w-full">
          <TabsList className="grid w-full grid-cols-2">
            <TabsTrigger value="persons">People ({persons.length})</TabsTrigger>
            <TabsTrigger value="orgs">Organizations ({orgs.length})</TabsTrigger>
          </TabsList>

          <TabsContent value="persons" className="mt-4">
            {sortedPersons.length > 0 ? (
              <EntityTable entities={sortedPersons} />
            ) : (
              <p className="text-sm text-muted-foreground text-center py-4">
                No people mentioned
              </p>
            )}
          </TabsContent>

          <TabsContent value="orgs" className="mt-4">
            {sortedOrgs.length > 0 ? (
              <EntityTable entities={sortedOrgs} />
            ) : (
              <p className="text-sm text-muted-foreground text-center py-4">
                No organizations mentioned
              </p>
            )}
          </TabsContent>
        </Tabs>
      </CardContent>
    </Card>
  );
}

interface EntityTableProps {
  entities: Array<{ entity_text: string; frequency: number }>;
}

function EntityTable({ entities }: EntityTableProps) {
  return (
    <div className="border rounded-lg">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead className="text-right">Mentions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {entities.map((entity, index) => (
            <TableRow key={index}>
              <TableCell className="font-medium">{entity.entity_text}</TableCell>
              <TableCell className="text-right">
                <Badge variant="secondary">{entity.frequency}</Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
