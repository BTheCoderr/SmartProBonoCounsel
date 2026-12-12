import type { DeepResearchResult } from '../../api/types';

/** Plain-text attorney-review draft from the existing result; no additional AI call. */
export function buildResearchMemo(result: DeepResearchResult): string {
  const lines: string[] = [
    'SMARTPROBONO COUNSEL — RESEARCH MEMORANDUM',
    'AI-assisted draft — attorney review required. Not a determination of current law.',
    '',
    'QUESTION PRESENTED', result.question, '',
    'RESEARCH SUMMARY (AI-generated)', result.answer || 'No answer produced.', '',
    'KEY FINDINGS',
    ...result.key_findings.map(f => '- ' + f.text + (f.refs.length ? ' [' + f.refs.join(', ') + ']' : ' [No cited source]')),
    '', 'UNRESOLVED QUESTIONS',
    ...(result.open_questions.length ? result.open_questions.map(q => '- ' + q) : ['None recorded; independent review is still required.']),
    '', 'VERIFICATION AND LIMITATIONS',
    'Located quotations: ' + result.verification.quotes_verified,
    'Unverified quotations: ' + result.verification.quotes_unverified,
    'Invalid references removed: ' + result.verification.invalid_refs_stripped,
    'Unsupported case references removed: ' + result.verification.case_references_removed.length,
    'Failed research steps: ' + result.scope.steps_failed,
    'Coverage: ' + result.scope.coverage_note,
    'Matching a quotation does not establish that a legal conclusion is correct.',
    '', 'SOURCE RECORD',
  ];
  for (const s of result.sources) {
    lines.push('', '[' + s.ref + '] ' + s.title, 'Type: ' + s.type + ' / ' + s.excerpt_source);
    if (s.citation) lines.push('Citation: ' + s.citation);
    if (s.court || s.date_filed) lines.push('Court/date: ' + [s.court, s.date_filed].filter(Boolean).join(' / '));
    if (s.url) lines.push('Source locator: ' + s.url);
    if (s.text_sha256) lines.push('Stored text SHA-256: ' + s.text_sha256);
    if (s.fetched_at) lines.push('Last observed: ' + s.fetched_at);
    if (s.excerpt_source === 'stored_statute') lines.push('Archived statutory text; current legal effect not verified.');
    if (s.archive_metadata) lines.push(
      'Historical corpus: ' + s.archive_metadata.corpus,
      'Case/opinion ID: ' + s.archive_metadata.case_id + ' / ' + s.archive_metadata.opinion_id,
      'Opinion type: ' + s.archive_metadata.opinion_type,
      'Archive locator: ' + s.archive_metadata.source_locator,
      'Current precedential status: unverified.',
      'Retrieval: ' + (s.archive_metadata.retrieval_mode || 'unspecified'));
    if (s.authority_metadata) lines.push('Court system/level: ' + s.authority_metadata.court_system + ' / ' + s.authority_metadata.court_level,
      'Authority: ' + s.authority_metadata.notice);
    lines.push('Source excerpt (may be partial): ' + s.snippet);
    if (s.treatment) {
      const t = s.treatment;
      lines.push('Treatment scan: ' + t.status + ' / ' + (t.warning_level || 'unknown'),
        'Current legal validity: undetermined. Review citing opinions.',
        'Citing opinions analyzed: ' + (t.citing_cases_analyzed ?? 'unknown') + ' / reported count: ' + (t.total_citing_cases ?? 'unknown'));
      for (const note of t.notes || []) lines.push('Scan note: ' + note);
      for (const p of t.flagged_passages || []) {
        lines.push('Flagged citing opinion: ' + p.case_name + ' (' + p.treatment + ' language)',
          'Citing excerpt: ' + (p.snippet || 'Unavailable'));
        if (p.url) lines.push('Citing source locator: ' + p.url);
      }
    } else if (s.type === 'case_law' || s.type === 'archived_case') lines.push('Treatment not checked.');
  }
  if (!result.sources.length) lines.push('No cited sources.');
  lines.push('', 'RESEARCH TRACE');
  for (const step of result.sub_questions) {
    lines.push(step.id + ': ' + step.question + ' — ' + step.status);
    for (const call of step.tool_calls) lines.push('  ' + call.tool + ': ' + call.query + ' (' + call.passages + ' passages)' + (call.error ? ' — Error: ' + call.error : ''));
  }
  lines.push('', 'Model: ' + result.model, result.notice, 'END OF RESEARCH DRAFT');
  return lines.join('\n');
}

export function downloadResearchMemo(result: DeepResearchResult): void {
  const url = URL.createObjectURL(new Blob([buildResearchMemo(result)], { type: 'text/plain;charset=utf-8' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = 'counsel-research-memo.txt';
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
