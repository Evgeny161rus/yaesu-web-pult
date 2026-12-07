// Regression tests for audio device grouping, filtering and status.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const source = fs.readFileSync('web/app.js', 'utf8');
const start = source.indexOf('const AUDIO_API_ORDER');
const end = source.indexOf('function fillServerFields', start);
assert.ok(start > 0 && end > start, 'audio UI source found');

const devices = [
  { index: 4, name: 'Микрофон (3- USB Audio Device)', api: 'MME', in: 2, out: 0 },
  { index: 14, name: 'Динамики (3- USB Audio Device)', api: 'MME', in: 0, out: 2 },
  { index: 43, name: 'Микрофон (3- USB Audio Device)', api: 'Windows WASAPI', in: 2, out: 0 },
  { index: 38, name: 'Динамики (3- USB Audio Device)', api: 'Windows WASAPI', in: 0, out: 2 },
  { index: 20, name: 'Микрофон (3- USB Audio Device)', api: 'Windows DirectSound', in: 2, out: 0 },
  { index: 6, name: 'Микрофон (fifine Microphone)', api: 'MME', in: 1, out: 0 },
  { index: 11, name: 'Динамики (fifine Microphone)', api: 'MME', in: 0, out: 2 },
  { index: 3, name: 'Микрофон (Steam Streaming Microphone)', api: 'MME', in: 8, out: 0 },
];

const elements = new Map();
function el(id) {
  if (!elements.has(id)) {
    const classes = new Set();
    elements.set(id, {
      id, innerHTML: '', value: '', textContent: '', checked: false,
      classList: {
        toggle(name, on) { if (on) classes.add(name); else classes.delete(name); },
        add(name) { classes.add(name); },
        contains(name) { return classes.has(name); },
      },
    });
  }
  return elements.get(id);
}

const store = { get: (_k, d) => d };
const context = vm.createContext({
  ADMIN: { audio: devices, status: null },
  store,
  tr: (_k, fallback) => fallback,
  escHtml: s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])),
  document: { getElementById: el },
  $: el,
});
vm.runInContext(source.slice(start, end), context);

const names = html => [...html.matchAll(/<option[^>]*>(.*?)<\/option>/g)]
  .map(m => m[1].replace(/<[^>]+>/g, '').trim());

assert.equal(context.audioCore('Микрофон (3- USB Audio Device)'), 'usb audio device');
assert.equal(context.audioEntries('in').length, 3, 'duplicate codec entries are grouped');
assert.equal(context.audioEntries('in')[0].api, 'Windows WASAPI', 'WASAPI is the quality default');

context.fillAudioSelect('srv_audio_in', 'USB Audio Device', 'in', false);
const compact = names(el('srv_audio_in').innerHTML);
assert.equal(compact.length, 2, 'compact list has Auto and one USB codec');
assert.ok(compact.some(x => x.includes('USB Audio Device') && x.includes('рекомендуется')));
assert.ok(!compact.some(x => x.includes('fifine')), 'non-codec devices are hidden');

context.fillAudioSelect('srv_audio_in', 'USB Audio Device', 'in', true);
const full = names(el('srv_audio_in').innerHTML);
assert.ok(full.some(x => x.includes('fifine')), 'show-all exposes other devices');
assert.ok(full.some(x => x.includes('USB Audio Device')));

el('srv_audio_in').value = 'Микрофон (3- USB Audio Device)';
el('srv_audio_out').value = 'Динамики (fifine Microphone)';
context.renderAudioWarning();
assert.equal(el('audioWarn').classList.contains('hidden'), false);
assert.ok(el('audioWarn').textContent.includes('не USB'));

el('srv_audio_out').value = 'Динамики (3- USB Audio Device)';
context.renderAudioWarning();
assert.equal(el('audioWarn').classList.contains('hidden'), true);

context.ADMIN.status = {
  audio_names: ['Микрофон (3- USB Audio Device)', 'Динамики (3- USB Audio Device)'],
  audio_api_used: 'MME', audio_latency_in: 40, audio_latency_out: 200,
  audio_overflows: 0, audio_underflows: 0,
};
context.renderAudioStatus();
const status = el('audioLiveStatus').textContent;
assert.ok(status.includes('MME') && status.includes('40/200') && status.includes('0/0'));

console.log('Audio device grouping, filtering and status passed');
