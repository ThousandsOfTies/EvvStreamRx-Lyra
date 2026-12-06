import assert from 'node:assert/strict';
import test from 'node:test';
import { attachRxPanel } from '../panel/bridge-adapter.mjs';

function panel() {
  const sent = [], frames = [];
  const bridge = Object.assign(new EventTarget(), { send: message => sent.push(message) });
  const rotary = Object.assign(new EventTarget(), { value: 0 });
  const display = { writeFrame: frame => frames.push([...frame]) };
  const status = {};
  const detach = attachRxPanel({bridge, rotary, display, status});
  return {bridge, rotary, display, status, sent, frames, detach};
}
const emit = (target, type, detail) => target.dispatchEvent(new CustomEvent(type, {detail}));

test('Rx adapter maps public input and bridge output without coupling panel instances', () => {
  const a = panel(), b = panel();
  try {
    emit(a.rotary, 'gar-rotary-input', {type: 'rotate', direction: -1});
    emit(a.rotary, 'gar-rotary-input', {type: 'press'});
    assert.deepEqual(a.sent, [{type:'rotary_rotate', direction:-1}, {type:'rotary_press'}]);
    assert.deepEqual(b.sent, []);
    emit(a.bridge, 'message', {type:'init', state:{gpio:{rotary:{counter:12}}, spi:{ili9341:{width:1,height:1,pixels:'/4A='}}}});
    assert.equal(a.rotary.value, 12); assert.equal(b.rotary.value, 0);
    assert.deepEqual(a.frames, [[255,128]]); assert.deepEqual(b.frames, []);
    assert.equal(a.display.width, 1); assert.equal(a.display.height, 1);
    assert.equal(a.status.source, a.bridge);
    a.detach();
    emit(a.bridge, 'message', {type:'rotary', counter:99});
    emit(a.rotary, 'gar-rotary-input', {type:'press'});
    assert.equal(a.rotary.value, 12); assert.equal(a.sent.length, 2); assert.equal(a.status.source, null);
  } finally { a.detach(); b.detach(); }
});

test('malformed Rx messages leave the previous display and rotary state intact', () => {
  const a = panel();
  try {
    for (const message of [null, {type:'rotary',counter:'bad'}, {type:'ili9341',width:5000,height:1,pixels:'/4A='}, {type:'ili9341',width:1,height:1,pixels:'bad!'}]) emit(a.bridge, 'message', message);
    assert.equal(a.rotary.value, 0); assert.deepEqual(a.frames, []);
  } finally { a.detach(); }
});
