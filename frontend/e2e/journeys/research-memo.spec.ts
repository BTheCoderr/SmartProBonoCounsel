import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { freshUser, registerUser, signInThroughUi } from './helpers';

// A retry would register another account against the same rate-limited backend.
// Keep failures visible rather than masking them with a throttled retry.
test.describe.configure({ retries: 0 });

test('authenticated archive research produces an evidence-bearing memo', async ({ page, request }, testInfo) => {
  test.setTimeout(120_000);
  const user = freshUser('research-memo');
  await registerUser(request, user);
  await page.goto('/');
  await signInThroughUi(page, user);
  await page.goto('/research');
  await page.getByRole('button', { name: /Start a research brief/ }).click();
  const panel = page.getByRole('region', { name: 'Deep research' });
  await panel.getByRole('textbox', { name: 'Research question' }).fill('Synthetic archive orchid memo journey');
  await panel.getByRole('button', { name: 'Draft plan' }).click();
  await expect(panel.getByRole('textbox', { name: 'Sub-question 1' })).toHaveValue('Synthetic archive orchid memo journey', { timeout: 30_000 });
  const archive = panel.getByRole('checkbox', { name: /Historical RI opinions/ });
  await expect(archive).toBeEnabled();
  await archive.check();
  await expect(archive).toBeChecked();
  await panel.getByRole('button', { name: 'Run research' }).click();
  const result = page.getByRole('article', { name: 'Deep research answer' });
  await expect(result.getByText('The synthetic orchid agreement requires thirty days notice.').first()).toBeVisible({ timeout: 60_000 });
  await expect(result.getByText(/1 quote verified against the source text/)).toBeVisible();
  await expect(result.getByText(/Historical majority · current treatment unverified/)).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    result.getByRole('button', { name: 'Export research memo' }).click(),
  ]);
  expect(download.suggestedFilename()).toBe('counsel-research-memo.txt');
  const path = testInfo.outputPath(download.suggestedFilename());
  await download.saveAs(path);
  const memo = await readFile(path, 'utf8');
  for (const expected of ['SMARTPROBONO COUNSEL', 'Synthetic archive orchid memo journey',
    'The synthetic orchid agreement requires thirty days notice.', 'Located quotations: 1',
    'Current precedential status: unverified.', 'Opinion type: majority', 'Treatment not checked.',
    'RESEARCH TRACE']) expect(memo).toContain(expected);
  await page.screenshot({ path: testInfo.outputPath('research-memo-result.png'), animations: 'disabled' });
});
