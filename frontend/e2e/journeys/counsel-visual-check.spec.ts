import { test, expect } from '@playwright/test';
import { freshUser, registerUser, signInThroughUi } from './helpers';

test('capture the actual Counsel research workspace', async ({ page, request }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  const user = freshUser();
  await registerUser(request, user);
  await page.goto('/');
  await signInThroughUi(page, user);
  await page.goto('/research');
  await expect(page.getByRole('heading', { name: 'Matter Strategy' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('01-matter-strategy.png'), animations: 'disabled' });
  await page.getByRole('button', { name: /Start a research brief/ }).click();
  await expect(page.getByRole('heading', { name: 'Research desk' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Deep research' })).toBeVisible();
  await page.getByRole('textbox', { name: 'Research question' }).fill('Rhode Island expungement of criminal convictions');
  await page.screenshot({ path: testInfo.outputPath('02-deep-research.png'), animations: 'disabled' });
  await page.getByRole('button', { name: 'Close deep research' }).click();
  await expect(page.getByRole('heading', { name: 'Matter Strategy' })).toBeVisible();
  await page.getByRole('button', { name: /Research library/ }).click();
  await expect(page.getByText('Past runs', { exact: true })).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByRole('region', { name: 'Deep research' })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('03-mobile-research.png'), animations: 'disabled' });
});
