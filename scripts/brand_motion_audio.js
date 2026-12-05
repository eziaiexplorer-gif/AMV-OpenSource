/* A tiny deterministic score. Each event is [beat, MIDI note, instrument, gain]. */
const fs = require('node:fs');
const rate = 48000;
const tau = Math.PI * 2;

function writeScore(filename, score, seconds) {
  const frames = Math.round(seconds * rate);
  const mix = new Float32Array(frames * 2);
  score.notes.forEach(([beat, midi, voice, gain], index) => {
    const start = Math.round(beat * 60 / score.bpm * rate);
    const hz = 440 * 2**((midi-69)/12);
    const decay = {felt:.62,pluck:.31,glass:.82,hit:.20}[voice];
    const pan = .5 + .24*Math.sin(index*2.35);
    const length = Math.min(frames-start, Math.ceil(rate*decay*6));
    for (let i=0; i<length; i++) {
      const t=i/rate, phase=tau*hz*t;
      const attack=1-Math.exp(-t/(voice==='glass'?.014:.005));
      const env=attack*Math.exp(-t/decay);
      let tone;
      if (voice==='hit') tone=Math.sin(phase*.5+5.5*(1-Math.exp(-28*t)))*.9 + .16*Math.sin(phase*3)*Math.exp(-90*t);
      if (voice==='felt') tone=.86*Math.sin(phase) + .22*Math.sin(phase*2.002)*Math.exp(-4*t) + .11*Math.sin(phase*3)*Math.exp(-7*t);
      if (voice==='pluck') tone=Math.sin(phase+.92*Math.sin(phase*2)*Math.exp(-7*t)) + .15*Math.sin(phase*3.99)*Math.exp(-8*t);
      if (voice==='glass') tone=.75*Math.sin(phase)+.22*Math.sin(phase*2.76)*Math.exp(-2*t)+.13*Math.sin(phase*4.15)*Math.exp(-4*t);
      const sample=tone*env*gain;
      const offset=2*(start+i);
      mix[offset]+=sample*Math.sqrt(1-pan);
      mix[offset+1]+=sample*Math.sqrt(pan);
    }
  });
  // A low-level stereo reflection joins the attacks without masking the lockup.
  let peak = .001;
  for(let i=0; i<frames; i++) {
    for(let ch=0;ch<2;ch++) {
      const delay = ch ? 8191 : 6173, pos=i*2+ch;
      if(i>delay) mix[pos]+=.17*mix[(i-delay)*2+1-ch];
      mix[pos]*=Math.min(1,(frames-i)/(rate*.19));
      peak=Math.max(peak,Math.abs(mix[pos]));
    }
  }
  const size=frames*4, buf=Buffer.alloc(44+size);
  buf.write('RIFF'); buf.writeUInt32LE(36+size,4); buf.write('WAVEfmt ',8);
  buf.writeUInt32LE(16,16); buf.writeUInt16LE(1,20); buf.writeUInt16LE(2,22);
  buf.writeUInt32LE(rate,24); buf.writeUInt32LE(rate*4,28); buf.writeUInt16LE(4,32);
  buf.writeUInt16LE(16,34); buf.write('data',36); buf.writeUInt32LE(size,40);
  for(let i=0;i<mix.length;i++) buf.writeInt16LE(Math.round(mix[i]/peak*23900),44+i*2);
  fs.writeFileSync(filename,buf);
}
module.exports={writeScore};
