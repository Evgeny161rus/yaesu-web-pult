// Regression tests for the RF waterfall history and CAT-2 panel settings.
// Runs the production code in a small VM; no browser or radio required.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');

// ---------------------------------------------------------------- RF waterfall
const app = fs.readFileSync('web/app.js', 'utf8');
const rfStart = app.indexOf('function rfRow(');
const rfEnd = app.indexOf('function paintWfRow(', rfStart);
assert.ok(rfStart > 0 && rfEnd > rfStart, 'rfRow source found');

const shifts = [];
const ctx = { clearRect() {}, drawImage(_tmp, dx) { shifts.push(dx); } };
const canvas = { width: 400, height: 120, getContext: () => ctx };
const wf = { canvas, rows: 120, avg: 1, rf: null, rfSpan: 0, binHz: 0 };
const C = { wfSrc: 'rf' };
const document = {
  createElement: () => ({ width: 0, height: 0, getContext: () => ({ drawImage() {} }) }),
};
const rfContext = vm.createContext({
  wf, C, document,
  paintWfRow() {},
  renderWfMode() {},
});
vm.runInContext(app.slice(rfStart, rfEnd), rfContext);

const row = new Uint8Array(400);
const span = 200000;
const binHz = span / (row.length - 1);
rfContext.rfRow(row, -100000, span);
assert.equal(rfContext.wf.rf.historyCenter, -100000);
shifts.length = 0;

// Ten 100 Hz steps at a 200 kHz span should accumulate into two bin shifts.
for (let i = 1; i <= 10; i++) rfContext.rfRow(row, -100000 - i * 100, span);
assert.deepEqual(shifts, [-1, -1], 'history shifts twice for ten 100 Hz steps');
assert.ok(Math.abs(rfContext.wf.rf.historyCenter - (-100000 - 2 * binHz)) < 1e-6,
  'sub-bin remainder is preserved');

// A single larger retune still shifts the whole delta.
shifts.length = 0;
rfContext.rfRow(row, -101000 - 1500, span);
assert.deepEqual(shifts, [-3], 'large retune shifts three bins at once');

// ---------------------------------------------------------------- CAT-2 panel
const panel = fs.readFileSync('web/panel.js', 'utf8');

const collectStart = panel.indexOf('function collect()');
const collectEnd = panel.indexOf('function save()', collectStart);
assert.ok(collectStart > 0 && collectEnd > collectStart, 'collect source found');

const values = {
  radio_backend: 'native', hamlib_path: 'rigctld', hamlib_model: '1049', hamlib_extra: '',
  cat_port: 'COM14', cat_baud: '38400', audio_in_dev: 'USB Audio Device',
  audio_out_dev: 'USB Audio Device', audio_api: '', ptt_method: 'TX1', ptt_port: '',
  simulate: false, password: '', auto_connect: true, open_panel: true, open_pult: false,
  max_tx_seconds: '180', http_port: '8080', https_port: '8443', cw_method: 'cat',
  cw_port: '', waterfall_source: 'ftx1', ftx1_wf_port: 'COM12', ftx1_wf_rate: '2',
  scope_libft4222: '', scope_d2xx: '', scope_serial: '', scope_auto_download: true,
  sdr_driver: 'rtlsdr', sdr_device: '', rtlsdr_sample_rate: '1024000', rtlsdr_gain: '40',
};
const collectContext = vm.createContext({
  cfg: { ftx1_wf_baud: 38400 },
  $: id => {
    const key = id.replace(/^#/, '');
    return {
      value: values[key] ?? '',
      checked: !!values[key],
      trim() { return String(this.value).trim(); },
    };
  },
});
vm.runInContext(panel.slice(collectStart, collectEnd), collectContext);
assert.equal(collectContext.collect().ftx1_wf_baud, 38400,
  'configured CAT-2 baud is preserved');

const optStart = panel.indexOf('function opt(');
const fillStart = panel.indexOf('function fillDevices(', optStart);
const fillEnd = panel.indexOf('// Звук:', fillStart);
assert.ok(optStart > 0 && fillStart > optStart && fillEnd > fillStart, 'fillDevices source found');

const nodes = {
  '#cat_port': { innerHTML: '' },
  '#ptt_port': { innerHTML: '' },
  '#cw_port': { innerHTML: '' },
  '#ftx1_wf_port': { innerHTML: '' },
};
const portCfg = { cat_port: 'COM14', ptt_port: '', cw_port: '', ftx1_wf_port: 'COM12' };
const fillContext = vm.createContext({
  cfg: portCfg,
  ports: [{ device: 'COM12', desc: 'Silicon Labs CP2105', kind: 'standard' }],
  esc: s => String(s),
  window: { tr: (_key, fallback) => fallback },
  tr: (_key, fallback) => fallback,
  $: id => nodes[id],
  fillAudio() {},
});
vm.runInContext(panel.slice(optStart, fillEnd), fillContext);
fillContext.fillDevices();
assert.ok(nodes['#ftx1_wf_port'].innerHTML.includes('Авто'),
  'FTX-1 WF port keeps the automatic option after manual selection');
assert.ok(!nodes['#cat_port'].innerHTML.includes('Авто'),
  'automatic option is only added for the FTX-1 WF port');

portCfg.ftx1_wf_port = '';
fillContext.fillDevices();
assert.ok(/value="" selected>Авто/.test(nodes['#ftx1_wf_port'].innerHTML),
  'automatic option is selected when no CAT-2 port is configured');

console.log('RF waterfall history and CAT-2 panel settings passed');
