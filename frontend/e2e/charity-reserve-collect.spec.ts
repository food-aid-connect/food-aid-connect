import { test, expect } from '@playwright/test'

test('a charity logs in, reserves a batch and collects it', async ({ page }) => {
  // 1. Log in as a demo charity
  await page.goto('/login')
  await page.getByLabel('Email').fill('charity.community@example.org')
  await page.getByLabel('Password').fill('demo123')
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('button', { name: 'Log out' })).toBeVisible()

  // 2. Reserve a batch
  await page.getByRole('link', { name: 'Available batches' }).click()
  const batch = page.getByRole('listitem').filter({ hasText: 'Fresh sourdough bread' })
  await batch.getByRole('button', { name: 'Reserve' }).click()
  await expect(batch).toHaveCount(0)

  // 3. Collect it
  await page.getByRole('link', { name: 'My reservations' }).click()
  await expect(batch).toContainText('Status: Reserved')
  await batch.getByRole('button', { name: 'Collect' }).click()
  await expect(batch).toContainText('Status: Collected')
})