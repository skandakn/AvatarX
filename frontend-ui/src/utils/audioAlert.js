// Web Audio API siren/beep synthesizer for Driver Alert HUD

let audioCtx = null;
let activeInterval = null;

function getAudioContext() {
  if (!audioCtx && typeof window !== 'undefined') {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      audioCtx = new AudioCtx();
    }
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

export function unlockAudio() {
  const ctx = getAudioContext();
  if (!ctx) return false;
  try {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.001, ctx.currentTime);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.05);
    return true;
  } catch {
    return false;
  }
}

export function playSirenPattern(severity = 'critical') {
  stopSiren();
  const ctx = getAudioContext();
  if (!ctx) return;

  const triggerCycle = () => {
    try {
      const now = ctx.currentTime;
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = severity === 'critical' ? 'sawtooth' : 'square';
      // Dual-tone emergency sweep
      osc.frequency.setValueAtTime(660, now);
      osc.frequency.linearRampToValueAtTime(980, now + 0.22);
      osc.frequency.linearRampToValueAtTime(660, now + 0.44);

      gain.gain.setValueAtTime(0.001, now);
      gain.gain.exponentialRampToValueAtTime(0.25, now + 0.04);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.45);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(now);
      osc.stop(now + 0.46);
    } catch {
      // Ignore audio errors if blocked by autoplay policy
    }
  };

  triggerCycle();
  activeInterval = setInterval(triggerCycle, 600);
}

export function stopSiren() {
  if (activeInterval) {
    clearInterval(activeInterval);
    activeInterval = null;
  }
}
