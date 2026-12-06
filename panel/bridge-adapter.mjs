/** GarStreamRx's Linux bridge messages and device assignments. No component internals. */
export function attachRxPanel({ bridge, display, rotary, status }) {
  status.source = bridge;
  const input = ({ detail }) => bridge.send(detail.type === 'press'
    ? { type: 'rotary_press' }
    : { type: 'rotary_rotate', direction: detail.direction });
  const receive = ({ detail: message }) => {
    if (!message || typeof message !== 'object') return;
    const frame = message.type === 'init' ? message.state?.spi?.ili9341
      : message.type === 'ili9341' ? message : null;
    if (frame?.pixels) {
      const width = Number(frame.width) || 320;
      const height = Number(frame.height) || 240;
      if (Number.isInteger(width) && Number.isInteger(height) && width > 0 && height > 0 && width <= 4096 && height <= 4096) {
        try {
          const bytes = Uint8Array.from(atob(frame.pixels), char => char.charCodeAt(0));
          if (bytes.length === width * height * 2) {
            display.width = width; display.height = height;
            display.writeFrame(bytes);
          }
        } catch { /* Invalid frame leaves the previous display intact. */ }
      }
    }
    const counter = message.type === 'init' ? message.state?.gpio?.rotary?.counter
      : message.type === 'rotary' ? message.counter : null;
    if (counter !== null && counter !== undefined && Number.isFinite(Number(counter))) rotary.value = counter;
  };
  rotary.addEventListener('gar-rotary-input', input);
  bridge.addEventListener('message', receive);
  return () => {
    rotary.removeEventListener('gar-rotary-input', input);
    bridge.removeEventListener('message', receive);
    status.source = null;
  };
}
