// Chat client for the Analytiverse Policy Assistant.
// Kept external (not inline) so a strict CSP (default-src 'self') can block
// inline/injected scripts. All dynamic values are escaped before innerHTML.
const form = document.getElementById('f');
const input = document.getElementById('q');
const send = document.getElementById('send');
const log = document.getElementById('log');

function el(cls, html) { const d = document.createElement('div'); d.className = cls; d.innerHTML = html; return d; }
function esc(s) { return s.replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const question = input.value.trim();
  if (!question) return;
  log.prepend(el('msg q', '<b>You:</b> ' + esc(question)));
  input.value = '';
  send.disabled = true;
  const pending = el('msg', '<span class="cite">Thinking…</span>');
  log.prepend(pending);
  try {
    const r = await fetch('/api/ask', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ question })
    });
    const data = await r.json();
    pending.remove();
    if (!r.ok) { log.prepend(el('msg err', 'Error: ' + esc(data.detail || r.statusText))); return; }
    let citesHtml = '';
    if (data.citations && data.citations.length) {
      const items = data.citations.map(c =>
        `<div class="cite"><b>[${esc(c.section_id)}]</b> ${esc(c.section_title || '')} (p.${esc(String(c.page))})</div>`
      ).join('');
      citesHtml = `<details open><summary>${data.citations.length} source(s)</summary>${items}</details>`;
    }
    const cls = 'msg' + (data.refused ? ' refused' : '');
    log.prepend(el(cls, `<div class="answer">${esc(data.answer)}</div>${citesHtml}`));
  } catch (err) {
    pending.remove();
    log.prepend(el('msg err', 'Network error: ' + esc(String(err))));
  } finally {
    send.disabled = false;
    input.focus();
  }
});
