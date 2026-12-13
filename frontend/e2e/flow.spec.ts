import { test, expect } from '@playwright/test'
import { PASSWORD, signUp, uniqueEmail } from './helpers.ts'

test('register → create project → reload → archive → restore → sign out → sign in returns to page', async ({ page }) => {
  const email = uniqueEmail('flow')
  await page.goto('/app/overview')
  await expect(page).toHaveURL(/\/login\?next=/)
  await page.getByRole('link', { name: 'Create account' }).click()
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Create account' }).click()

  await expect(page).toHaveURL(/\/app\/overview/)
  await expect(page.getByTestId('overview-empty')).toBeVisible() // real data: new account has no projects
  await page.getByRole('button', { name: 'New project' }).first().click()
  await page.getByLabel('Title').fill('Thesis literature review')
  await page.getByLabel('Research question', { exact: true }).fill('Does graph propagation improve must-cite recall?')
  await page.getByRole('button', { name: 'Save' }).click()

  await expect(page).toHaveURL(/\/app\/projects\/[0-9a-f-]{36}$/)
  const projectUrl = page.url()
  await expect(page.getByRole('heading', { name: 'Thesis literature review' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Thesis literature review' })).toBeVisible()
  await expect(page.getByTestId('project-selector')).toContainText('Thesis literature review')

  await page.getByRole('button', { name: 'Archive' }).click()
  await page.getByRole('alertdialog').getByRole('button', { name: 'Archive' }).click()
  await expect(page.getByText('Archived', { exact: true })).toBeVisible()
  await page.goto('/app/projects')
  await expect(page.getByText('No active projects')).toBeVisible()
  await page.getByRole('tab', { name: 'Archived' }).click()
  await expect(page.getByTestId('project-list')).toContainText('Thesis literature review')
  await page.getByRole('button', { name: 'Restore' }).click()
  await expect(page.getByText('No archived projects')).toBeVisible()

  await page.getByTestId('user-menu').click()
  await page.getByTestId('sign-out').click()
  await expect(page).toHaveURL(/\/login/)
  await page.goto(projectUrl)
  await expect(page).toHaveURL(/\/login\?next=/)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(projectUrl)
  await expect(page.getByText('Active', { exact: true })).toBeVisible()
})

test('wrong password shows a generic error', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email').fill(uniqueEmail('nobody'))
  await page.getByLabel('Password').fill('wrong-password-1')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toHaveText('Email or password is incorrect.')
})

test("another user's project link shows not found", async ({ browser }) => {
  const a = await browser.newPage()
  await signUp(a)
  await a.goto('/app/projects')
  await a.getByTestId('new-project').click()
  await a.getByLabel('Title').fill('Private A')
  await a.getByRole('button', { name: 'Save' }).click()
  await expect(a).toHaveURL(/\/app\/projects\/[0-9a-f-]{36}$/)
  const url = a.url()

  const b = await browser.newPage()
  await signUp(b)
  await b.goto(url)
  await expect(b.getByText('Project not found')).toBeVisible()
  await expect(b.getByText('Private A')).toHaveCount(0)
})
