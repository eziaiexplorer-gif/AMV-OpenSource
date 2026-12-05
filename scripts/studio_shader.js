const VERTEX = 'attribute vec2 point; void main() { gl_Position = vec4(point, 0.0, 1.0); }';
const FRAGMENT = [
  'precision highp float;',
  'uniform vec2 resolution;',
  'uniform float progress;',
  'float edge(vec2 p, vec2 a, vec2 b) {',
  '  vec2 line = b - a;',
  '  return line.x * (p.y - a.y) - line.y * (p.x - a.x);',
  '}',
  'float segment(vec2 p, vec2 a, vec2 b) {',
  '  vec2 line = b - a;',
  '  return length(p - a - line * clamp(dot(p - a, line) / dot(line, line), 0., 1.));',
  '}',
  'vec3 spectrum(float stepIndex) {',
  '  return .53 + .47 * cos(6.283185 * (stepIndex + vec3(.04, .38, .69)));',
  '}',
  'void main() {',
  '  vec2 uv = (2.0 * gl_FragCoord.xy - resolution) / min(resolution.x, resolution.y);',
  '  vec2 p = uv;',
  '  p.x -= .075;',
  '  vec2 a = vec2(-.48, -.39), b = vec2(.47, -.34), c = vec2(.10, .58);',
  '  vec2 tip = vec2(.10, -.14);',
  '  float glass = step(0., edge(p, a, b)) * step(0., edge(p, b, c)) * step(0., edge(p, c, a));',
  '  float prism = min(segment(p, a, b), min(segment(p, b, c), segment(p, c, a)));',
  '  float grain = fract(sin(dot(gl_FragCoord.xy, vec2(127.1, 311.7))) * 43758.5453);',
  '  vec3 color = vec3(.030, .071, .137) + vec3(.050, .103, .18) * exp(-length(p * vec2(.48, .78)) * 2.2);',
  '  color += (.020 + .105 * step(tip.x, p.x)) * glass * vec3(.41, .75, 1.);',
  '  float facet = segment(p, c, vec2(.29, -.26));',
  '  color += vec3(.43, .77, 1.) * exp(-prism * 156.) * (.51 + .33 * smoothstep(.32, .66, progress));',
  '  color += vec3(.28, .58, .78) * exp(-facet * 120.) * .52;',
  '  float lightLeft = -.38;',
  '  float reach = mix(-1.7, tip.x + .023, smoothstep(0., .36, progress));',
  '  float guide = p.y - mix(-.19, tip.y, clamp((p.x - lightLeft) / .49, 0., 1.));',
  '  float beam = (1. - smoothstep(reach, reach + .023, p.x)) * smoothstep(-2.1, -1.07, p.x);',
  '  color += beam * (exp(-abs(guide) * 172.) * 1.3 + exp(-abs(guide) * 34.) * .52) * vec3(.68, .88, 1.);',
  '  float burst = smoothstep(.32, .84, progress);',
  '  float distanceFromExit = p.x - tip.x;',
  '  float bloom = smoothstep(-.018, .015, distanceFromExit) *',
  '    (1. - smoothstep(burst * 1.52, burst * 1.52 + .07, distanceFromExit));',
  '  for (int i = 0; i < 7; i++) {',
  '    float n = float(i);',
  '    float slope = .056 + .118 * n;',
  '    float arc = p.y - tip.y - distanceFromExit * slope + .07 * distanceFromExit * distanceFromExit;',
  '    vec3 tint = spectrum(.82 - n / 10.);',
  '    float ribbon = exp(-abs(arc) * (139. - 7. * n)) * (.91 + .1 * cos(n + distanceFromExit * 10.));',
  '    color += tint * bloom * (ribbon * 1.35 + exp(-abs(arc) * 29.) * .21);',
  '  }',
  '  float glint = exp(-length((p - tip) * vec2(2., 1.)) * 21.) * smoothstep(.34, .49, progress);',
  '  color += glint * vec3(.75, .90, 1.);',
  '  color += (grain - .5) * .017;',
  '  gl_FragColor = vec4(1. - exp(-color * 1.7), 1.);',
  '}',
].join('\n');

export function createInterference(stage, { width, height }) {
  const canvas = document.createElement('canvas');
  const scale = Math.min(1, 550 / Math.max(width, height));
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  Object.assign(canvas.style, { width: '100%', height: '100%', display: 'block' });
  stage.append(canvas);
  const gl = canvas.getContext('webgl', { alpha: false, antialias: false, preserveDrawingBuffer: true });
  if (!gl) throw Error('D3 requires WebGL for its prism shader');
  const program = gl.createProgram();
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(type);
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(shader));
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const point = gl.getAttribLocation(program, 'point');
  gl.enableVertexAttribArray(point);
  gl.vertexAttribPointer(point, 2, gl.FLOAT, false, 0, 0);
  gl.uniform2f(gl.getUniformLocation(program, 'resolution'), canvas.width, canvas.height);
  const progress = gl.getUniformLocation(program, 'progress');
  return state => {
    gl.uniform1f(progress, state.progress);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    return { backend: 'webgl-prism', primitives: 9,
      violations: gl.isContextLost() ? ['D3 lost its WebGL context'] : [] };
  };
}
