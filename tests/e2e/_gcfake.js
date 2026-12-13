/* 208i(피트 HYO-033): 통계 스크립트가 격리 틀(sandbox iframe) 안에서만 돌게 바뀜.
   가짜 count.js 는 틀 안에서 '보내려던 값'을 바깥(시험 화면)으로 넘기고, 시험 화면은 window.__gc 에 모은다. */
const BODY = 'window.goatcounter={count:function(o){parent.postMessage({__gcT:JSON.parse(JSON.stringify(o))},"*")}};';
async function collect(page) {
  await page.addInitScript(() => { if (window.top !== window) return; window.__gc = []; addEventListener("message", (e) => { if (e.data && e.data.__gcT) window.__gc.push(e.data.__gcT); }); });
}
module.exports = { BODY, collect };
