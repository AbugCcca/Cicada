/** Actual browser + API/Worker, with an explicitly SIMULATED model endpoint. */
import { createRequire } from 'node:module';
import { existsSync,mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join,resolve } from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const {chromium,expect}=require('@playwright/test');
const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const browser=await chromium.launch({headless:true,executablePath:process.env.CICADA_BROWSER_EXECUTABLE||(existsSync(chrome)?chrome:undefined)});
const context=await browser.newContext({viewport:{width:1440,height:1000}});
const page=await context.newPage();
const base=process.env.CICADA_TEST_WEB||'http://127.0.0.1:3000';
const testAPI=process.env.CICADA_BROWSER_API||'http://127.0.0.1:8018';
const out=mkdtempSync(join(tmpdir(),'cicada-generic-browser-'));
const errors=[];let logins=0;let probes=0;
page.on('pageerror',e=>errors.push(e.message));
await page.route('**/api/**',async route=>{
 const source=new URL(route.request().url());
 if(source.pathname==='/api/auth/local')logins++;
 if(source.pathname==='/api/services/text/test')probes++;
 // Continue the browser request to preserve multipart file bytes. Replaying
 // CDP postData through route.fetch can omit file contents.
 await route.continue({url:testAPI+source.pathname+source.search});
});
const fixtures=[
 {file:'mechanics',title:'Forces and Motion',topic:'net force acceleration',assignment:'Compare acceleration at two masses under a controlled net force.',answers:['I measured acceleration and accounted for the net force.','I changed the mass while controlling the net force.']},
 {file:'cell-biology',title:'Membranes and Osmosis',topic:'osmosis isotonic water',assignment:'Compare potato mass changes across concentrations with equal immersion time.',answers:['I measured mass change to investigate osmosis.','I considered the membrane and the direction of water movement.']}
];
try {
 await page.goto(base);
 await page.getByTestId('load-example').waitFor({timeout:60000});
 assert.equal(await page.getByTestId('course-open').count(),0);
 assert.equal(logins,1);
 await page.screenshot({path:join(out,'01-empty-workspace.png')});
 await page.getByRole('button',{name:'服务配置与测试',exact:true}).click();
 await expect(page.getByTestId('service-text')).toContainText('尚未验证');
 assert.equal(probes,0,'Viewing statuses must not start a probe.');
 await page.getByTestId('service-test-text').click();
 await expect(page.getByTestId('service-text')).toContainText('测试通过');
 assert.equal(probes,1);
 await page.reload();
 await expect(page.getByTestId('service-text')).toContainText('测试通过');
 assert.equal(probes,1);
 await expect(page.getByTestId('service-ocr')).toContainText('尚未实现');
 await page.screenshot({path:join(out,'02-services.png')});
 for(const [index,item] of fixtures.entries()){
  await page.getByRole('button',{name:'课程工作台',exact:true}).click();
  await page.getByRole('button',{name:'新建课程',exact:true}).click();
  await page.getByLabel('课程名称',{exact:true}).fill(item.title);
  await page.getByLabel('课程代码（可选）',{exact:true}).fill('MRKT 201');
  await page.getByText('添加课程说明与作业要求',{exact:true}).click();
  await page.getByLabel('作业或项目要求（可稍后完善）',{exact:true}).fill(item.assignment);
  await page.getByRole('button',{name:'创建课程',exact:true}).click();
  await page.getByRole('button',{name:/我的课程/}).click();
  await page.locator('.course-card').filter({hasText:item.title}).getByTestId('course-open').click();
  await page.getByTestId('reader-settings-tab').click();
  await page.getByTestId('assignment-edit').click();
  await page.getByLabel('作业要求',{exact:true}).fill(item.assignment+' Explain assumptions and limitations.');
  await page.getByTestId('assignment-save').click();
  await page.getByRole('tab',{name:'读资料',exact:true}).click();
  await page.locator('input[type=file]').setInputFiles(resolve(`examples/disciplines/${item.file}.pdf`));
  await page.locator('.knowledge-card').first().waitFor({timeout:60000});
  await expect(page.locator('.knowledge-card').first()).toContainText(index===0?/net force/i:/osmosis/i);
  await page.getByTestId('source-page-1').first().click();
  await expect(page.getByTestId('pdf-page-image')).toHaveAttribute('alt',/第 1 页/);
  await expect.poll(()=>page.getByTestId('pdf-page-image').evaluate(img=>img.complete&&img.naturalWidth>100)).toBe(true);
  assert.doesNotMatch(await page.locator('main').innerText(),/café|cafe|survey|问卷|咖啡/i);
  await page.screenshot({path:join(out,`${index+3}-${item.file}-reader.png`)});
  await page.getByRole('button',{name:'双语语料库',exact:true}).click();
  await page.getByLabel('语料知识点').fill(item.topic);
  await page.getByTestId('phrase-generate').click();
  await page.locator('.phrase-card').first().waitFor();
  await page.getByTestId('phrase-edit').first().click();
  const edited=`I have reviewed ${item.topic}, and I will check our assumptions.`;
  await page.getByLabel('编辑英语表达').fill(edited);
  await page.getByTestId('phrase-save').click();
  await page.getByRole('button',{name:'收藏语料',exact:true}).first().click();
  await page.reload();
  await expect(page.locator('.phrase-card').first()).toContainText(edited);
  await expect(page.getByRole('button',{name:'取消收藏',exact:true}).first()).toBeVisible();
  await page.locator('.phrase-card').first().getByRole('button',{name:'用于会议'}).click();
  await expect(page.getByLabel('项目目标',{exact:true})).toHaveValue('');
  await expect(page.locator('.assignment-summary')).toContainText(item.assignment);
  await page.getByLabel('项目目标',{exact:true}).fill('Explain '+item.topic+' using the course experiment.');
  await page.getByLabel('我负责的部分',{exact:true}).fill('Evaluate assumptions and evidence');
  await page.getByLabel('当前进度',{exact:true}).fill('I have reviewed '+item.topic+'.');
  await page.getByLabel('本次会议任务',{exact:true}).fill('Discuss results and next steps');
  await page.getByText('补充共享事实与语言偏好',{exact:true}).click();
  await page.getByLabel(/^共享项目信息/).fill('Maya handles measurement. Leo interprets results. No deadline has been agreed.');
  await page.getByTestId('prepare-next').click();
  await expect(page.getByLabel('AI 组员 1 项目职责',{exact:true})).toHaveValue('');
  await page.getByLabel('AI 组员 1 项目职责',{exact:true}).fill('measurement');
  await page.getByLabel('AI 组员 2 项目职责',{exact:true}).fill('interpretation');
  await page.getByTestId('prepare-next').click();
  await page.getByTestId('meeting-start').click();
  await page.getByTestId('meeting-input').waitFor();
  const replies=[];
  for(const statement of item.answers){
   await page.getByTestId('meeting-input').fill(statement);
   await page.getByTestId('meeting-send').click();
   await expect(page.getByTestId('meeting-input')).toHaveValue('');
   await expect(page.getByTestId('meeting-input')).toBeEnabled();
   replies.push(await page.locator('.current-speech>.english').textContent());
  }
  assert.notEqual(replies[0],replies[1]);
  await expect(page.locator('.current-speaker strong')).toHaveText('Maya');
  await page.getByTestId('meeting-rephrase').click();
  await expect(page.locator('.current-speech>.english')).not.toHaveText(replies[1]);
  await page.getByRole('button',{name:'暂停',exact:true}).click();
  await expect(page.getByTestId('meeting-input')).toBeDisabled();
  await page.getByRole('button',{name:'恢复',exact:true}).click();
  await page.reload();
  await page.getByTestId('conversation-history').click();
  await expect(page.locator('.conversation-scroll')).toContainText(item.answers[1]);
  assert.doesNotMatch(await page.locator('.conversation-scroll').innerText(),/café|cafe|survey|问卷|咖啡/i);
  await page.getByRole('button',{name:'关闭对话记录'}).click();
  await page.getByTestId('meeting-end').click();
  await expect(page.locator('.report-content')).toBeVisible();
  await page.reload();
  await expect(page.locator('.report-content')).toBeVisible();
  const pending=page.waitForEvent('download');
  await page.getByRole('button',{name:/导出 Markdown/}).click();
  assert.match((await pending).suggestedFilename(),/\.md$/);
 }
 await page.setViewportSize({width:390,height:844});
 await page.goto(base+'/#services');
 await page.getByTestId('service-text').waitFor();
 await expect(page.locator('.sidebar')).toBeHidden();
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
 await page.screenshot({path:join(out,'05-mobile-services.png')});
 assert.deepEqual(errors,[]);
 console.log(JSON.stringify({result:'passed',provider:'SIMULATED; no real model quality claim',screenshots:out,checks:['empty account','explicit persistent connection test','assignment editing','two uploaded disciplines','source page image','phrase edit/favorite/reload','blank project setup','different contextual followups','alternation/clarification/pause/reload','saved reports/Markdown','no sample vocabulary','mobile services']}));
}catch(error){await page.screenshot({path:join(out,'failure.png'),fullPage:true}).catch(()=>{});console.error(JSON.stringify({result:'failed',screenshots:out,error:error.message}));throw error;}finally{await browser.close();}
