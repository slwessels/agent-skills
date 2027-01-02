import { test, expect } from '@playwright/test';

// Made-up tests for the example shop. Each tag names a capability, requirement or journey step.
test.describe('Buyer journey', () => {
  test('browses the catalogue', { tag: ['@journey:buyer.browse', '@req:REQ-CAT-1'] }, async ({ page }) => {
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Catalogue' })).toBeVisible();
  });

  test('checks the basket', { tag: ['@journey:buyer.basket', '@req:REQ-ORD-1'] }, async ({ page }) => {
    await page.goto('/basket');
    await expect(page.getByText('Total')).toBeVisible();
  });

  test('pays and gets a confirmation @journey:buyer.pay @journey:buyer.confirm @req:REQ-ORD-2', async ({ page }) => {
    await page.goto('/pay');
    await page.getByRole('button', { name: 'Pay' }).click();
    await expect(page.getByText(/order number/i)).toBeVisible();
  });
});
