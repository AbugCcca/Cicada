/** Missing configuration and retriable UI errors; never calls an external model. */
import {createRequire} from 'node:module';
import {existsSync} from 'node:fs';
import assert from 'node:assert/strict';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));const {chromium,expect}=require('@playwright/test');
const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';const browser=await chromium.launch({headless:true,executablePath:process.env.CICADA_BROWSER_EXECUTABLE||(existsSync(chrome)?chrome:undefined)});
const page=await browser.newPage({viewport:{width:1440,height:900}});let starts=0;const errors=[];
page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(r.method()==='POST'&&new URL(r.url()).pathname==='/api/meetings')starts++;});
const api=process.env.CICADA_BROWSER_API;
if(api)await page.route('**/api/**',route=>{const u=new URL(route.request().url());return route.continue({url:api+u.pathname+u.search});});
try{
 await page.goto(process.env.CICADA_TEST_WEB||'http://127.0.0.1:3000');await page.getByTestId('choose-companion').waitFor({timeout:60000});await expect(page.locator('.mode-status')).toContainText('真实 AI');
 let failed=false;await page.route('**/api/profile',route=>{if(route.request().method()==='PATCH'&&!failed){failed=true;return route.fulfill({status:503,contentType:'application/json',body:JSON.stringify({detail:'测试专用：个人设置暂时无法保存，请重试。'})});}return route.fallback();});
 await page.getByTestId('choose-companion').click();await page.getByTestId('companion-choice-star').click();await expect(page.locator('.notice.error[role="alert"]')).toContainText('无法保存');await expect(page.locator('.companion-experience')).toHaveAttribute('data-companion','leaf');await page.getByTestId('companion-choice-star').click();await expect(page.getByRole('dialog',{name:'选一位学习伙伴'})).toBeHidden();await expect(page.locator('.companion-experience')).toHaveAttribute('data-companion','star');
 await page.getByRole('button',{name:'新建课程',exact:true}).click();await page.getByLabel('课程名称',{exact:true}).fill('Concept practice');await page.getByRole('button',{name:'创建课程',exact:true}).click();await expect(page.locator('.home-course-dock')).toContainText('Concept practice');
 await page.getByTestId('task-retell').click();await page.getByLabel('想复述的概念').fill('inertia');await page.getByRole('button',{name:'开始说给桃桃听'}).click();await expect(page.locator('.notice.error[role="alert"]')).toContainText('模型');await expect(page.locator('.notice.error[role="alert"]').getByRole('link',{name:'服务状态'})).toBeVisible();assert.equal(starts,1);
 await page.locator('.notice.error[role="alert"]').getByRole('button',{name:'重试',exact:true}).click();await expect(page.getByRole('button',{name:'开始说给桃桃听'})).toBeEnabled();assert.equal(starts,2,'One retry must create exactly one request, not submit the form twice.');await expect(page.getByRole('dialog',{name:'说给伙伴听'})).toBeVisible();await page.getByRole('button',{name:'关闭说给伙伴听'}).click();
 assert.equal(await page.getByTestId('meeting-input').count(),0);await page.reload();await expect(page.locator('.companion-experience')).toHaveAttribute('data-companion','star');await expect(page.locator('.home-course-dock')).toContainText('Concept practice');assert.equal(await page.locator('.home-resume').count(),0);assert.deepEqual(errors,[]);
 console.log(JSON.stringify({result:'passed',provider:'unconfigured real mode; no external calls',checks:['profile save failure stays visible and selection unchanged','selection retry persisted','real-mode missing model error','service configuration link','one request per retry','failed start saves no meeting','existing course preserved','no uncaught errors']}));
}finally{await browser.close();}
