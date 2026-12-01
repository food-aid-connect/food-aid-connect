import { test, expect } from '@playwright/test'

test('the home page opens', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Food-aid Connect' })).toBeVisible()
})