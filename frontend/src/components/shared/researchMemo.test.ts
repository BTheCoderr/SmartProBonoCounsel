import { describe, expect, it } from 'vitest';
import { buildResearchMemo } from './researchMemo';
import type { DeepResearchResult } from '../../api/types';

describe('research memo', () => {
  it('keeps review warnings and archived evidence instead of certifying validity', () => {
    const result = {
      question: 'Synthetic test question', answer: 'Synthetic answer [P1]',
      key_findings: [{ text: 'Uncited claim', refs: [] }],
      open_questions: ['Check current law'],
      sub_questions: [], model: 'test', notice: 'Review required',
      verification: { quotes_verified: 0, quotes_unverified: 1, invalid_refs_stripped: 1, case_references_removed: [], citations_checked: 0 },
      scope: { steps_failed: 1, coverage_note: 'Partial coverage only' },
      sources: [{ ref: 'P1', title: 'Historical test', type: 'archived_case',
        excerpt_source: 'historical_opinion', snippet: 'Synthetic excerpt',
        archive_metadata: { corpus: 'test', case_id: '1', opinion_id: '0',
          opinion_type: 'dissent', source_locator: 'Test source', precedential_status: 'unverified' } }],
    } as unknown as DeepResearchResult;
    const memo = buildResearchMemo(result);
    for (const text of ['AI-assisted draft', 'Unverified quotations: 1', '[No cited source]',
      'Check current law', 'Partial coverage only', 'Opinion type: dissent',
      'Current precedential status: unverified.', 'Treatment not checked.', 'Failed research steps: 1']) {
      expect(memo).toContain(text);
    }
  });
});
