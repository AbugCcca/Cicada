/** Companion-led UI acceptance. Test-only demo API; no live AI/voice claims. */
import {createRequire} from 'node:module';
import {existsSync,mkdtempSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));const {chromium,expect}=require('@playwright/test');
const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';const browser=await chromium.launch({headless:true,executablePath:process.env.CICADA_BROWSER_EXECUTABLE||(existsSync(chrome)?chrome:undefined)});
const context=await browser.newContext({viewport:{width:1440,height:900}});const page=await context.newPage();const out=mkdtempSync(join(tmpdir(),'cicada-companions-'));const errors=[];page.on('pageerror',e=>errors.push(e.message));
const base=process.env.CICADA_TEST_WEB||'http://127.0.0.1:3000';const api=process.env.CICADA_BROWSER_API;
if(api)await page.route('**/api/**',route=>{const url=new URL(route.request().url());return route.continue({url:api+url.pathname+url.search});});
const shot=async name=>{await page.screenshot({path:join(out,name+'.png'),fullPage:true});};
async function history(){await page.getByTestId('conversation-history').click();await expect(page.getByRole('dialog',{name:'对话记录'})).toBeVisible();}
async function closeHistory(){await page.getByRole('button',{name:'关闭对话记录'}).click();}
try{
 await page.goto(base);await page.getByTestId('choose-companion').waitFor({timeout:60000});
 assert.equal(await page.getByTestId('course-open').count(),0);
 await page.getByTestId('choose-companion').click();
 await page.getByTestId('companion-choice-gecko').click();await expect(page.locator('.companion-experience')).toHaveAttribute('data-companion','gecko');
 await page.reload();await expect(page.locator('.companion-experience')).toHaveAttribute('data-companion','gecko');
 await expect.poll(()=>page.locator('.home-pet-scene img').evaluate(i=>i.complete&&i.naturalWidth>100)).toBe(true);
 const transform=await page.locator('.home-pet-scene img').evaluate(i=>getComputedStyle(i).animationName);assert.match(transform,/buddy-float/);
 await page.getByRole('button',{name:'和小青打个招呼'}).click();await expect(page.locator('.home-pet-scene .companion-avatar')).toHaveClass(/is-waving/);
 await page.getByTestId('choose-companion').click();await page.getByRole('button',{name:'减少动效'}).click();await page.getByRole('button',{name:'关闭选一位学习伙伴'}).click();
 await expect(page.locator('.companion-experience')).toHaveClass(/motion-reduced/);
 assert.equal(await page.locator('.home-pet-scene img').evaluate(i=>getComputedStyle(i).animationName),'none');
 await page.reload();await expect(page.locator('.companion-experience')).toHaveClass(/motion-reduced/);
 await page.getByTestId('choose-companion').click();await page.getByRole('button',{name:'开启动效'}).click();await expect(page.locator('.companion-experience')).not.toHaveClass(/motion-reduced/);await page.getByTestId('companion-choice-leaf').click();await expect(page.getByRole('dialog',{name:'选一位学习伙伴'})).toBeHidden();
 await shot('01-partner-home');assert.ok(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+10),'Desktop home requires page scrolling.');
 await page.getByTestId('load-example').click();await expect(page.locator('.home-course-dock')).toContainText('Market');
 await page.getByTestId('task-reader').click();await page.locator('.knowledge-card').waitFor();await page.getByRole('button',{name:'下一个知识点'}).click();await page.getByTestId('source-page-2').first().click();await expect(page.getByTestId('pdf-page-image')).toHaveAttribute('alt',/第 2 页/);
 await expect.poll(()=>page.getByTestId('pdf-page-image').evaluate(i=>i.complete&&i.naturalWidth>100)).toBe(true);
 await shot('02-compact-reader');assert.ok(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+10),'Desktop reader should scroll inside its panes.');
 await page.getByRole('button',{name:'下一个知识点'}).click();await expect(page.locator('.knowledge-card')).toHaveCount(1);
 await page.getByRole('button',{name:'上一个知识点'}).click();
 await page.getByTestId('reader-ask-tab').click();await page.getByLabel('课程问题').fill('Why does correlation not establish causation?');await page.getByRole('button',{name:'提问',exact:true}).click();await expect(page.locator('.ask-answer')).toContainText(/causation/i);
 await page.locator('.ask-answer').getByTestId('source-page-3').click();await expect(page.getByTestId('pdf-page-image')).toHaveAttribute('alt',/第 3 页/);
 await page.getByRole('button',{name:'双语语料库',exact:true}).click();await page.getByLabel('语料知识点').fill('sampling bias');await page.getByTestId('phrase-generate').click();await page.locator('.phrase-card').first().waitFor();
 await expect(page.locator('.phrase-card')).toHaveCount(1);await page.getByRole('button',{name:'下一句',exact:true}).click();await page.getByRole('button',{name:'上一句',exact:true}).click();
 await page.getByTestId('phrase-edit').click();const expression='I have drafted the questions, and I will check sampling bias.';await page.getByLabel('编辑英语表达').fill(expression);await page.getByTestId('phrase-save').click();await page.getByRole('button',{name:'收藏语料',exact:true}).click();await page.reload();await expect(page.locator('.phrase-card')).toContainText(expression);await expect(page.getByRole('button',{name:'取消收藏',exact:true})).toBeVisible();await shot('03-expression-widget');
 await page.getByRole('button',{name:'用于会议'}).click();await page.getByLabel('项目目标',{exact:true}).fill('Design a campus cafe survey.');await page.getByLabel('我负责的部分',{exact:true}).fill('Survey design');await page.getByLabel('当前进度',{exact:true}).fill('Drafted five questions.');await page.getByLabel('本次会议任务',{exact:true}).fill('Discuss sampling bias.');
 await page.getByTestId('prepare-next').click();await page.getByLabel('AI 组员 1 项目职责',{exact:true}).fill('Data analysis');await page.getByLabel('AI 组员 2 项目职责',{exact:true}).fill('Presentation');await page.getByRole('button',{name:'组员 2 使用桃桃'}).click();await shot('04-role-wizard');await page.getByTestId('prepare-next').click();await page.getByTestId('meeting-start').click();await page.getByTestId('meeting-input').waitFor();
 await expect(page.locator('.dialogue-buddy')).toHaveCount(2);await expect(page.getByTestId('meeting-role-2').locator('[data-avatar]')).toHaveAttribute('data-avatar','star');
 // Only a synthetic UI event here: this is not a real TTS/playback verification.
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('cicada-audio',{detail:{voice_id:'test-only',speaker_id:'maya'}})));await expect(page.locator('.dialogue-buddies [data-state="speaking"]')).toHaveCount(1);await expect(page.getByTestId('meeting-role-1').locator('[data-avatar]')).toHaveAttribute('data-state','speaking');
 await page.evaluate(()=>window.dispatchEvent(new CustomEvent('cicada-audio',{detail:{voice_id:''}})));await expect(page.locator('.dialogue-buddies [data-state="speaking"]')).toHaveCount(0);
 await page.getByTestId('meeting-input').fill('I have drafted five questions. We need to check sampling bias.');await page.getByTestId('meeting-send').click();await expect(page.getByTestId('meeting-input')).toHaveValue('');await expect(page.locator('.current-speaker strong')).toHaveText('Leo');
 const first=await page.locator('.current-speech>.english').textContent();await page.getByTestId('meeting-rephrase').click();await expect(page.locator('.current-speech>.english')).not.toHaveText(first);await page.getByTestId('meeting-repeat').click();
 await page.getByRole('button',{name:'暂停',exact:true}).click();await expect(page.getByTestId('meeting-input')).toBeDisabled();await page.getByRole('button',{name:'恢复',exact:true}).click();await page.reload();await expect(page.locator('.current-speaker strong')).toHaveText('Leo');await expect(page.getByTestId('meeting-role-2').locator('[data-avatar]')).toHaveAttribute('data-avatar','star');
 await history();await expect(page.locator('.conversation-scroll')).toContainText('I have drafted five questions');await closeHistory();await shot('05-companion-discussion');assert.ok(await page.evaluate(()=>document.documentElement.scrollHeight<=innerHeight+10),'Desktop conversation should keep its composer visible.');
 await page.getByTestId('meeting-end').click();await expect(page.locator('.report-content')).toBeVisible();await page.reload();await expect(page.locator('.report-content')).toBeVisible();await shot('06-preserved-report');
 await page.getByRole('button',{name:'课程工作台',exact:true}).click();await page.getByTestId('task-retell').click();await page.getByLabel('想复述的概念').fill('sampling bias');await page.getByRole('button',{name:'开始说给青芽听'}).click();await expect(page.getByTestId('current-speech')).toContainText(/explain/i);await page.getByTestId('meeting-input').fill('Sampling bias happens when a sample does not represent the population.');await page.getByTestId('meeting-send').click();await expect(page.getByTestId('meeting-input')).toHaveValue('');await expect(page.getByTestId('current-speech')).toContainText(/example/i);await shot('07-short-retelling');
 await page.setViewportSize({width:390,height:844});await page.goto(base+'/#workspace');await page.getByTestId('choose-companion').waitFor();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await shot('08-mobile-home');
 await page.goto(base+'/#meeting');await page.getByTestId('meeting-input').waitFor();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await shot('09-mobile-conversation');
 await page.emulateMedia({reducedMotion:'reduce'});assert.equal(await page.locator('.dialogue-buddies img').first().evaluate(i=>getComputedStyle(i).animationName),'none');assert.deepEqual(errors,[]);
 console.log(JSON.stringify({result:'passed',provider:'explicit demo only',screenshots:out,checks:['character selection persisted','three transparent assets','motion toggle persisted','reduced-motion support','desktop compact home','PDF page citations','question source returns to reader','single expression paging/edit/favorite','short project wizard','two saved role avatars','current-speaker clarification/pause/reload','history drawer','report persistence','short retelling','mobile home/conversation','no uncaught errors']}));
}catch(e){await shot('failure').catch(()=>{});console.error(JSON.stringify({result:'failed',error:e.message,screenshots:out}));throw e;}finally{await browser.close();}
