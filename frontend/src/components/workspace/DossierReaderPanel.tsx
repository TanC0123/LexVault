import { FileText } from 'lucide-react';
import { Badge, Card, CardHeader, CardTitle, Select } from '@/components/ui/primitives';
import { cn, docCategoryLabel } from '@/lib/utils';
import type { DocumentChunkView, DocumentSummary } from '@/types/api';

interface DossierReaderPanelProps {
  documents: DocumentSummary[];
  selectedDocId: string;
  onSelectDoc: (docId: string) => void;
  chunks: DocumentChunkView[];
  highlightAnchor: { anchor: string; nonce: number } | null;
}

export function DossierReaderPanel({
  documents,
  selectedDocId,
  onSelectDoc,
  chunks,
  highlightAnchor,
}: DossierReaderPanelProps) {
  const activeDoc = documents.find((d) => d.docId === selectedDocId) || null;

  return (
    <Card className="xl:col-span-5 flex flex-col overflow-hidden h-[700px]">
      <CardHeader className="flex-col items-stretch gap-3 bg-[#F9FBFD]">
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <FileText className="h-4.5 w-4.5 text-[#5469D4]" />
            卷宗原文阅读器
          </CardTitle>
          <Badge variant="outline">{documents.length} 份卷宗</Badge>
        </div>

        {documents.length > 0 && (
          <Select
            value={selectedDocId}
            onChange={(e) => onSelectDoc(e.target.value)}
            className="h-9 text-xs"
          >
            {documents.map((doc) => (
              <option key={doc.docId} value={doc.docId}>
                [{docCategoryLabel(doc.docCategory)}] {doc.title} (v{doc.currentVersionNo} ·{' '}
                {doc.latestIndexStatus})
              </option>
            ))}
          </Select>
        )}

        {activeDoc && (
          <div className="flex items-center justify-between gap-2 text-[11px] font-data text-[#697386]">
            <span className="truncate">
              SHA-256：{activeDoc.latestSha256Hash.slice(0, 16)}…
            </span>
            <Badge
              variant={
                activeDoc.latestIndexStatus === 'INDEXED'
                  ? 'jade'
                  : activeDoc.latestIndexStatus === 'FAILED'
                    ? 'crimson'
                    : 'amber'
              }
            >
              v{activeDoc.currentVersionNo} · {activeDoc.latestIndexStatus}
            </Badge>
          </div>
        )}
      </CardHeader>

      <div className="flex-1 overflow-y-auto p-5 space-y-3.5 lex-scroll bg-white">
        {chunks.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-2.5 text-center text-sm text-[#697386] px-6">
            <FileText className="h-8 w-8 text-[#CBD5E1]" />
            <p className="font-medium text-[#425466]">当前文书尚无已向量化段落</p>
            <p className="text-xs leading-relaxed">
              上传新文书后系统会自动触发 Outbox 异步切片入库并在此展示原文锚点。
            </p>
          </div>
        ) : (
          chunks.map((chunk) => {
            const anchor = `P${chunk.pageNo}-S${chunk.paraIndex}`;
            const isHighlighted = highlightAnchor?.anchor === anchor;
            const meta = chunk.metadata || {};
            return (
              <div
                key={`${chunk.chunkId}-${isHighlighted ? highlightAnchor?.nonce : 'idle'}`}
                data-chunk-anchor={anchor}
                className={cn(
                  'rounded-xl border border-[#E3E8EE] bg-[#FCFDFF] p-4 transition-all',
                  isHighlighted && 'citation-highlight-active',
                )}
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="rounded-md bg-[#EEF2FF] px-2 py-0.5 font-data text-[11px] font-semibold text-[#3B4FB8]">
                    卷宗 P.{chunk.pageNo} §{chunk.paraIndex}
                  </span>
                  <div className="flex items-center gap-1.5">
                    {typeof meta.clause === 'string' && (
                      <Badge variant="brass">条款 {meta.clause}</Badge>
                    )}
                    {typeof meta.risk === 'string' && (
                      <Badge variant="crimson">{meta.risk}</Badge>
                    )}
                    {typeof meta.classification === 'string' && (
                      <Badge variant="crimson">{meta.classification}</Badge>
                    )}
                  </div>
                </div>
                <p className="text-[13.5px] leading-[1.8] text-[#1E293B] whitespace-pre-wrap">
                  {chunk.rawContent}
                </p>
              </div>
            );
          })
        )}
      </div>
    </Card>
  );
}
