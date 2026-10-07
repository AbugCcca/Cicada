/** Actual browser acceptance test against a running Cicada demo. */
import { createRequire } from 'node:module';
import { existsSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import assert from 'node:assert/strict';

const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium, expect } = require('@playwright/test');
const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const executablePath = process.env.CICADA_BROWSER_EXECUTABLE || (existsSync(chrome) ? chrome : undefined);
const base = process.env.CICADA_TEST_WEB || 'http://127.0.0.1:3000';
const output = mkdtempSync(join(tmpdir(), 'cicada-browser-'));
const browser = await chromium.launch({ headless: true, executablePath });
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
const page = await context.newPage();
const errors = [];
let demoLogins = 0;
page.on('pageerror', error => errors.push(error.message));
page.on('request', request => {
  if (/\/api\/auth\/(local|demo)$/.test(request.url())) demoLogins += 1;
});

if (process.env.CICADA_BROWSER_API) {
  await page.route('**/api/**', async route => {
    const original = new URL(route.request().url());
    await route.continue({ url: process.env.CICADA_BROWSER_API + original.pathname + original.search });
  });
}
try {
  await page.goto(base);
  await page.getByTestId('load-example').waitFor({ timeout: 60000 });
  assert.equal(await page.getByTestId('course-open').count(), 0);
  await expect(page.locator('.mode-status')).toContainText('演示 AI');
  await page.getByTestId('load-example').click();
  await page.getByRole('button',{name:/我的课程/}).click();
  await page.getByTestId('course-open').first().waitFor({ timeout: 60000 });
  assert.equal(demoLogins, 1, 'A fresh browser must create exactly one demo identity.');
  await page.screenshot({ path: join(output, '01-workspace.png') });
  await page.getByTestId('course-open').first().click();
  await page.locator('.knowledge-card').waitFor();
  await page.getByRole('button',{name:'下一个知识点'}).click();
  await page.getByTestId('source-page-2').first().waitFor();
  await page.getByTestId('source-page-2').first().click();
  const originalPage = page.getByTestId('pdf-page-image');
  await expect(originalPage).toHaveAttribute('alt', /第 2 页/);
  await expect.poll(() => originalPage.evaluate(img => img.complete && img.naturalWidth > 100)).toBe(true);
  await expect(page.getByTitle('新窗口打开原文')).toHaveAttribute('href', /#page=2/);
  await page.getByRole('button', { name: '下一页', exact: true }).click();
  await expect(originalPage).toHaveAttribute('alt', /第 3 页/);
  await page.getByTestId('source-page-2').first().click();
  await expect(originalPage).toHaveAttribute('alt', /第 2 页/);
  await expect.poll(() => originalPage.evaluate(img => img.complete && img.naturalWidth > 100)).toBe(true);
  await page.screenshot({ path: join(output, '02-reader.png') });

  await page.getByRole('button', { name: '双语语料库', exact: true }).click();
  await page.getByLabel('语料知识点').fill('sampling bias and survey progress');
  await page.getByTestId('phrase-generate').click();
  await expect(page.getByRole('status')).toContainText('已生成并保存');
  await page.getByTestId('phrase-edit').first().click();
  const edited = 'I have drafted the survey, and I will check sampling bias next.';
  await page.getByLabel('编辑英语表达').fill(edited);
  await page.getByTestId('phrase-save').click();
  await expect(page.getByRole('status')).toContainText('修改已保存');
  await page.getByRole('button', { name: '收藏语料', exact: true }).first().click();
  await expect(page.getByRole('button', { name: '取消收藏', exact: true }).first()).toBeVisible();
  await page.reload();
  await expect(page.locator('.phrase-card h3').filter({ hasText: edited })).toBeVisible();
  await page.locator('.phrase-card').filter({ hasText: edited }).getByRole('button', { name: '用于会议' }).click();
  await page.getByLabel('项目目标',{exact:true}).waitFor();
  await page.getByLabel('项目目标', { exact: true }).fill('Design a campus cafe survey.');
  await page.getByLabel('我负责的部分', { exact: true }).fill('Survey design and recruitment');
  await page.getByLabel('当前进度', { exact: true }).fill('I have drafted five questions.');
  await page.getByLabel('本次会议任务', { exact: true }).fill('Discuss sampling bias and next steps.');
  await page.getByTestId('prepare-next').click();
  await page.getByLabel('AI 组员 1 项目职责', { exact: true }).fill('Data analysis');
  await page.getByLabel('AI 组员 2 项目职责', { exact: true }).fill('Presentation');
  await page.getByTestId('prepare-next').click();
  await page.getByTestId('meeting-start').click();
  await page.getByTestId('meeting-input').waitFor();
  await page.getByTestId('meeting-input').fill('I have drafted five survey questions. We need to check sampling bias.');
  await page.getByTestId('meeting-send').click();
  await expect(page.locator('.current-speaker strong')).toHaveText('Leo');
  const pending = await page.locator('.current-speech>.english').textContent();
  await page.getByTestId('meeting-rephrase').click();
  await expect(page.locator('.current-speaker strong')).toHaveText('Leo');
  await expect(page.locator('.current-speech>.english')).not.toHaveText(pending);
  await page.getByTestId('meeting-input').fill('I will recruit students at different times and compare our sample with the student population.');
  await page.getByTestId('meeting-send').click();
  await expect(page.locator('.current-speaker strong')).toHaveText('Maya');
  await page.getByRole('button', { name: '暂停', exact: true }).click();
  await expect(page.getByTestId('meeting-input')).toBeDisabled();
  await page.getByRole('button', { name: '恢复', exact: true }).click();
  await expect(page.getByTestId('meeting-input')).toBeEnabled();
  await page.reload();
  await expect(page.locator('.current-speaker strong')).toHaveText('Maya');
  await page.getByTestId('conversation-history').click();
  await expect(page.locator('.conversation-scroll')).toContainText('I will recruit students at different times');
  await page.getByRole('button',{name:'关闭对话记录'}).click();
  await page.screenshot({ path: join(output, '03-meeting.png') });
  await page.getByTestId('meeting-end').click();
  await expect(page.locator('.report-content')).toBeVisible();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: /导出 Markdown/ }).click();
  const artifact = await download;
  assert.match(artifact.suggestedFilename(), /\.md$/);
  await page.reload();
  await expect(page.locator('.report-content')).toBeVisible();
  await page.screenshot({ path: join(output, '04-report.png') });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/#workspace`);
  await page.getByTestId('choose-companion').waitFor();
  await expect(page.locator('.sidebar')).toBeHidden();
  await page.getByRole('button', { name: '打开导航', exact: true }).click();
  await expect(page.locator('.sidebar')).toBeVisible();
  await page.getByRole('button', { name: '双语语料库', exact: true }).click();
  await expect(page.locator('.sidebar')).toBeHidden();
  await page.goto(`${base}/#workspace`);
  await page.getByTestId('choose-companion').waitFor();
  await page.screenshot({ path: join(output, '05-mobile.png') });
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), 'Mobile page overflows horizontally.');
  for (const view of ['reader', 'phrases', 'prepare', 'meeting', 'archive', 'profile']) {
    await page.goto(`${base}/#${view}`);
    await page.locator('.app-shell').waitFor();
    await page.locator('.loading').first().waitFor({ state: 'hidden' }).catch(() => {});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), `Mobile ${view} overflows horizontally.`);
  }
  assert.deepEqual(errors, [], 'Uncaught browser errors');
  console.log(JSON.stringify({ result: 'passed', screenshots: output, checks: ['PDF citation page 2', 'course phrases generated', 'edit/favorite survives refresh', 'alternating two roles', 'clarification', 'pause/resume', 'meeting survives refresh', 'saved report after refresh', 'Markdown download', 'mobile width', 'no uncaught browser errors'] }));
} catch (error) {
  await page.screenshot({ path: join(output, 'failure.png'), fullPage: true }).catch(() => {});
  console.error(JSON.stringify({ result: 'failed', screenshots: output, error: error.message }));
  throw error;
} finally {
  await browser.close();
}
