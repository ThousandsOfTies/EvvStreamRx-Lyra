import './gar-components/connection-status.mjs';
import './gar-components/display.mjs';
import './gar-components/rotary.mjs';
import { JsonTransport } from './gar-components/json-transport.mjs';
import { attachRxPanel } from './bridge-adapter.mjs';

const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
const bridge = new JsonTransport({ url: `${protocol}//${location.host}/ws` });
const detach = attachRxPanel({
  bridge,
  display: document.querySelector('#display'),
  rotary: document.querySelector('#rotary'),
  status: document.querySelector('#bridge-status'),
});
bridge.connect();
window.addEventListener('pagehide', () => { detach(); bridge.close(); }, { once: true });
