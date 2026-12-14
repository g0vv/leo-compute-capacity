// The Earth behind both studies: NASA's night lights and one day's photograph on a sphere, seen through air whose
// light is computed (the same tables as the front page, /v4/air.js: Rayleigh, haze and ozone, Hillaire 2020).
// Plain WebGL2, no library. Distances in km, the Earth's centre at the origin, north along +y.
import { buildTransmittance, buildMultiple, buildSky, LUT, AIR_GLSL, RG } from '/v4/air.js';

export { RG };
export const V = {
  add: (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], mul: (a, k) => [a[0] * k, a[1] * k, a[2] * k],
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  unit: (a) => { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n]; },
};
// a camera at `eye` looking at `to`; fov = vertical, degrees; shift moves the picture up (+) or down, in half-heights
export function camera(eye, to, up, fov, aspect, shift = 0) {
  const f = V.unit(V.add(to, V.mul(eye, -1))), r = V.unit(V.cross(f, up)), u = V.cross(r, f), ty = Math.tan(fov * Math.PI / 360);
  return { eye, r, u, f, tx: ty * aspect, ty, shift };
}
export function program(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type); gl.shaderSource(s, '#version 300 es\nprecision highp float; precision highp int; precision highp sampler2D;\n' + src); gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw new Error(gl.getProgramInfoLog(p));
  const loc = {}; return { p, u: (n) => (n in loc ? loc[n] : (loc[n] = gl.getUniformLocation(p, n))) };
}
export const CAM_GLSL = 'uniform vec3 cEye, cR, cU, cF; uniform vec3 cT;';   // cT: tan half width, tan half height, shift
export function setCamera(gl, pr, c) {
  gl.uniform3fv(pr.u('cEye'), c.eye); gl.uniform3fv(pr.u('cR'), c.r); gl.uniform3fv(pr.u('cU'), c.u); gl.uniform3fv(pr.u('cF'), c.f);
  gl.uniform3f(pr.u('cT'), c.tx, c.ty, c.shift);
}
// clip position of a point, and whether the Earth stands in front of it; for vertex shaders
export const PROJECT_GLSL = `${CAM_GLSL}
vec4 project(vec3 p) { vec3 d = p - cEye; float z = dot(d, cF); return vec4(dot(d, cR) / cT.x, dot(d, cU) / cT.y + cT.z * z, z * 0.5, z); }
bool hidden(vec3 p) { vec3 d = p - cEye; float t = -dot(cEye, d) / dot(d, d); return t > 0.0 && t < 1.0 && length(cEye + d * t) < ${RG.toFixed(1)}; }
`;

async function picture(gl, url, unit) {
  const r = await fetch(url); if (!r.ok) throw new Error(url + ': ' + r.status);
  const img = await createImageBitmap(await r.blob(), { colorSpaceConversion: 'none' }), t = gl.createTexture();
  gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, img); gl.generateMipmap(gl.TEXTURE_2D);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  const an = gl.getExtension('EXT_texture_filter_anisotropic'); if (an) gl.texParameterf(gl.TEXTURE_2D, an.TEXTURE_MAX_ANISOTROPY_EXT, 8);
  img.close(); return t;
}
// half-float tables holding the fourth root of their values, as the shader expects
function table(gl, data, w, h, unit) {
  const a = new Float32Array(data.length); for (let i = 0; i < a.length; i++) a[i] = Math.sqrt(Math.sqrt(Math.max(0, data[i])));
  const t = gl.createTexture(); gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.FLOAT, a);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  return t;
}
const QUAD = 'out vec2 xy; void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2.0 - 1.0; xy = p; gl_Position = vec4(p, 0.0, 1.0); }';

// opts: { night: url, day: url, units: first texture unit to use (7 are taken) }
export async function createEarth(gl, opts) {
  const U = opts.units || 0, float = gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float');
  const T = buildTransmittance(), M = buildMultiple(T), S = buildSky(T, M);
  table(gl, T, LUT.tw, LUT.th, U); table(gl, M, LUT.mw, LUT.mh, U + 1); table(gl, S, LUT.sw, LUT.sh, U + 2);
  await Promise.all([picture(gl, opts.night, U + 3), picture(gl, opts.day, U + 4)]);
  // pass 1, only when the view changes: the light of the air and what it lets through, for every pixel
  const air = program(gl, QUAD, `${AIR_GLSL} ${CAM_GLSL} uniform vec3 sun; in vec2 xy; layout(location=0) out vec4 oL; layout(location=1) out vec4 oT;
    void main() { sunS = sun; vec3 d = normalize(cF + cR * xy.x * cT.x + cU * (xy.y - cT.z) * cT.y);
      vec2 s = airSpan(cEye, d); vec3 L = vec3(0.0), T = vec3(1.0);
      if (s.y > 0.0) { float b = dot(cEye, d), c = dot(cEye, cEye) - RG * RG, q = b * b - c; float end = q > 0.0 && b < 0.0 ? -b - sqrt(q) : s.y; L = airLight(cEye, d, s.x, end, 28, q > 0.0 && b < 0.0 ? 1.0 : 0.0, T); }
      vec3 disc = vec3(0.0);
      float bs = dot(cEye, d), cs = dot(d, sun); if (cs > 0.0 && (bs > 0.0 || bs * bs - dot(cEye, cEye) + RG * RG < 0.0)) disc = T * smoothstep(${Math.cos(0.0056).toFixed(8)}, ${Math.cos(0.0044).toFixed(8)}, cs) * 30.0;
      oL = vec4(L + disc, 1.0); oT = vec4(T, 1.0); }`);
  // pass 2, every frame: the ground under the air
  const put = program(gl, QUAD, `${AIR_GLSL} ${CAM_GLSL} uniform sampler2D tL, tT, night, day; uniform vec3 sun; uniform float spin, lamps, dim; uniform vec4 box; uniform float glare; in vec2 xy; out vec4 o;
    vec3 lin(vec3 c) { return c * c * (0.3 + 0.7 * c); }
    void main() { sunS = sun; vec3 d = normalize(cF + cR * xy.x * cT.x + cU * (xy.y - cT.z) * cT.y);
      ivec2 px = ivec2(gl_FragCoord.xy - box.xy); vec3 c = texelFetch(tL, px, 0).rgb, T = texelFetch(tT, px, 0).rgb;
      float b = dot(cEye, d), q = b * b - dot(cEye, cEye) + RG * RG;
      vec3 n = normalize(cEye + d * (-b - sqrt(max(q, 0.0))));
      float u = atan(-n.z, n.x) / 6.2831853 + 0.5 - spin, v = 0.5 - asin(clamp(n.y, -1.0, 1.0)) / 3.14159265;
      float ua = fract(u), ub = fract(u + 0.5) - 0.5; vec2 uv = vec2(fwidth(ua) < fwidth(ub) ? ua : ub, v);
      vec3 nt = texture(night, uv).rgb, dy = lin(texture(day, uv).rgb);
      float edge = clamp(q / max(fwidth(q), 1e-6), 0.0, 1.0);
      if (q > 0.0 && b < 0.0) { float mu = dot(n, sun); vec3 E = sunAt(RG, mu) * max(mu, 0.0) + skyLight(0.0, mu);
        // Black Marble: lamps are the yellow part; the blue part is moonlit land and ice, kept just bright enough to tell land from sea
        float y = max(nt.r - 0.80 * nt.b - 0.015, 0.0); vec3 lamp = (y * (0.25 + 2.6 * y) * vec3(1.0, 0.66, 0.34) * 2.2 + nt.b * nt.b * vec3(0.012, 0.018, 0.030)) * lamps * (1.0 - smoothstep(-0.10, 0.02, mu));
        c += T * (dy * E / 3.14159 + lamp) * edge; }
      // what a lens adds round a Sun this bright: a halo and a faint flare along the horizon
      vec3 sv = vec3(dot(sun, cR), dot(sun, cU), dot(sun, cF)); vec2 sp = vec2(sv.x / cT.x, sv.y / cT.y + cT.z * sv.z) / max(sv.z, 1e-3), e = (xy - sp) * vec2(cT.x / cT.y, 1.0); float far = length(e);
      vec3 add = glare * (vec3(1.0, 0.86, 0.66) * 0.9 * exp(-far * 26.0) + vec3(0.40, 0.62, 1.0) * 0.20 * exp(-far * 5.5) + vec3(0.75, 0.85, 1.0) * 0.16 * exp(-abs(e.y) * 120.0 - abs(e.x) * 2.6));
      o = vec4((film(c) + add * (1.0 - film(c))) * dim, 1.0); o.rgb = pow(o.rgb, vec3(1.0 / 2.2)); o.rgb += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0; }`);
  const fb = gl.createFramebuffer(), tx = [gl.createTexture(), gl.createTexture()]; let size = '', key = '';
  const vao = gl.createVertexArray();
  const luts = (p) => { gl.uniform1i(p.u('transLut'), U); gl.uniform1i(p.u('msLut'), U + 1); gl.uniform1i(p.u('skyLut'), U + 2); };
  return {
    // box: [x, y, w, h] in device pixels; sun: unit vector; spin: turns; gain: exposure; lamps: brightness of the night lights
    draw(cam, box, sun, { spin = 0, gain = 1, lamps = 1, dim = 1, glare = 0 } = {}) {
      const [x, y, w, h] = box, s = w + 'x' + h, k = s + [cam.eye, cam.f, cam.tx, cam.ty, cam.shift, sun].join();
      gl.bindVertexArray(vao); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
      if (s !== size) {
        size = s; gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
        tx.forEach((t, i) => { gl.activeTexture(gl.TEXTURE0 + U + 5 + i); gl.bindTexture(gl.TEXTURE_2D, t);
          if (i === 0 && float) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null); else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
          gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0); });
        gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1]);
      }
      if (k !== key) {
        key = k; gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, w, h); gl.disable(gl.SCISSOR_TEST); gl.useProgram(air.p); luts(air); setCamera(gl, air, cam); gl.uniform3fv(air.u('sun'), sun); gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(x, y, w, h); gl.useProgram(put.p); luts(put); setCamera(gl, put, cam);
      gl.uniform1i(put.u('tL'), U + 5); gl.uniform1i(put.u('tT'), U + 6); gl.uniform1i(put.u('night'), U + 3); gl.uniform1i(put.u('day'), U + 4);
      gl.uniform3fv(put.u('sun'), sun); gl.uniform1f(put.u('spin'), spin); gl.uniform1f(put.u('gain'), gain); gl.uniform1f(put.u('lamps'), lamps); gl.uniform1f(put.u('dim'), dim); gl.uniform1f(put.u('glare'), glare); gl.uniform4f(put.u('box'), x, y, w, h);
      gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindVertexArray(null);
    },
  };
}
