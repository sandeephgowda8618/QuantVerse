// The knotted ticker tape on the landing page: plain WebGL 2, one mesh, one soft shadow, no library.
export class Ribbon {
  /** rows: [ticker, change, 1 if it rose]. Eighteen of them fill both sides of the ribbon. */
  constructor(rows) { this.ROW = rows; }

  HOLD = 23; T0 = 18; NS = 520;
  build() {
    this.tx = this.tex(1024, 3456, (g) => { g.clearRect(0, 0, 1024, 3456); g.textBaseline = 'middle'; this.ROW.forEach((e, k) => { const y = k * 192 + 101; g.font = '600 124px Technor, Arial'; const a = g.measureText(e[0]).width; g.font = '500 104px Technor, Arial'; const b = g.measureText(e[1]).width, x = (1024 - a - b - 34) / 2; g.fillStyle = e[2] ? '#3DDC97' : '#FF7A85'; g.fillText(e[1], x + a + 34, y); g.font = '600 124px Technor, Arial'; g.fillStyle = '#fff'; g.fillText(e[0], x, y); }); });
    const v = [], ix = [], n = this.NS; for (let i = 0; i <= n; i++) { for (let j = 0; j < 2; j++) v.push(0, 0, 0, 0, 1, 0, i / n * 9, j); if (i < n) { const k = i * 2; ix.push(k, k + 1, k + 2, k + 1, k + 3, k + 2); } } this.va = new Float32Array(v); this.rib = this.mesh(v, ix);
  }
  at3(a) { const b = this.t * 0.11 + (this.roll || 0), R = 2.5 + 0.1 * Math.sin(this.t * 0.7), r = 1.2, c = R + r * Math.cos(3 * a); let x = c * Math.cos(2 * a) * 1.25, y = c * Math.sin(2 * a), z = r * 1.5 * Math.sin(3 * a); const p = Math.sin(this.t * 0.2) * 0.25, y2 = y * Math.cos(p) - z * Math.sin(p), z2 = y * Math.sin(p) + z * Math.cos(p); return [x * Math.cos(b) + z2 * Math.sin(b), y2 + 4.5, -x * Math.sin(b) + z2 * Math.cos(b)]; }
  scene() {
    const n = this.NS, v = this.va, hw = 0.66, no = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); }, cr = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]];
    for (let i = 0; i <= n; i++) { const a = -i / n * Math.PI * 2, e = 0.01, p = this.at3(a), q = this.at3(a - e), o = this.at3(a + e), T = no(q.map((x, k) => x - o[k])), out = [p[0], p[1] - 4.5, p[2]]; let N = no(cr(T, no(cr(out, T)))); let W = no(cr(N, T)); const w = 0.55 * Math.sin(3 * a + this.t * 0.35), c = Math.cos(w), s = Math.sin(w); const N2 = N.map((x, k) => x * c + W[k] * s); W = W.map((x, k) => x * c - N[k] * s); for (let j = 0; j < 2; j++) { const d = j ? -hw : hw, h = (i * 2 + j) * 8; v[h] = p[0] + W[0] * d; v[h + 1] = p[1] + W[1] * d; v[h + 2] = p[2] + W[2] * d; v[h + 3] = N2[0]; v[h + 4] = N2[1]; v[h + 5] = N2[2]; } }
    const gl = this.gl; gl.bindBuffer(gl.ARRAY_BUFFER, this.rib.vb); gl.bufferSubData(gl.ARRAY_BUFFER, 0, v); this.put(this.rib, [[this.T(0, 0, 0), this.hex('#121B21'), 0, 0.22]], { mode: 1, tex: this.tx, rows: 9, off: -this.t * 0.16 });
    return { yaw: 0.1, pit: 0.12, dist: 23, at: [0, 4.2, 0], ox: 0.3, oy: -0.24, py: -0.5, pd: 40, R: 8, far: 20 };
  }
  t = this.T0 || 0; mx = 0; my = 0; sx = 0; sy = 0;
  hex(h) { return [1, 3, 5].map((i) => Math.pow(parseInt(h.slice(i, i + 2), 16) / 255, 2.2)); }
  mul(a, b) { const o = new Float32Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; }
  T(x, y, z) { return [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]; }
  look(E, C) { const no = (a) => { const l = Math.hypot(...a); return a.map((v) => v / l); }, cr = (p, q) => [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]], z = no(E.map((v, i) => v - C[i])), x = no(cr([0, 1, 0], z)), y = cr(z, x), d = (a) => -(a[0] * E[0] + a[1] * E[1] + a[2] * E[2]); return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, d(x), d(y), d(z), 1]; }
  /* meshes: position, normal, uv */
  mesh(v, ix) {
    const gl = this.gl, m = { n: ix.length, va: gl.createVertexArray(), vb: gl.createBuffer(), ib: gl.createBuffer(), nb: gl.createBuffer() }; gl.bindVertexArray(m.va);
    gl.bindBuffer(gl.ARRAY_BUFFER, m.vb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.DYNAMIC_DRAW); [[0, 3, 0], [1, 3, 12], [2, 2, 24]].forEach(([l, s, o]) => { gl.enableVertexAttribArray(l); gl.vertexAttribPointer(l, s, gl.FLOAT, false, 32, o); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, m.ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(ix), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, m.nb); for (let i = 0; i < 6; i++) { gl.enableVertexAttribArray(3 + i); gl.vertexAttribPointer(3 + i, i === 5 ? 1 : 4, gl.FLOAT, false, 84, i * 16); gl.vertexAttribDivisor(3 + i, 1); } gl.bindVertexArray(null); return m;
  }
  put(m, list, o = {}) { const gl = this.gl, a = new Float32Array(list.length * 21); list.forEach((e, i) => { a.set(e[0], i * 21); a.set(e[1], i * 21 + 16); a[i * 21 + 19] = e[2] || 0; a[i * 21 + 20] = e[3] === undefined ? 0.35 : e[3]; }); gl.bindBuffer(gl.ARRAY_BUFFER, m.nb); gl.bufferData(gl.ARRAY_BUFFER, a, gl.DYNAMIC_DRAW); this.q.push([m, list.length, o]); }
  tex(w, h, f) { const gl = this.gl, c = document.createElement('canvas'); c.width = w; c.height = h; const t = gl.createTexture(), up = () => { f(c.getContext('2d')); gl.bindTexture(gl.TEXTURE_2D, t); gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); const x = gl.getExtension('EXT_texture_filter_anisotropic'); if (x) gl.texParameterf(gl.TEXTURE_2D, x.TEXTURE_MAX_ANISOTROPY_EXT, 8); }; up(); this.ups.push(up); return t; }
  prog(vs, fs) { const gl = this.gl, p = gl.createProgram(); [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(([k, s]) => { const x = gl.createShader(k); gl.shaderSource(x, '#version 300 es\nprecision highp float;precision highp int;precision highp sampler2DShadow;\n' + s); gl.compileShader(x); if (!gl.getShaderParameter(x, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(x)); gl.attachShader(p, x); }); gl.linkProgram(p); const u = {}; for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); } return { p, u }; }
  setup() {
    const gl = this.gl; this.ups = [];
    const VS = 'layout(location=0) in vec3 p;layout(location=1) in vec3 n;layout(location=2) in vec2 uv;layout(location=3) in mat4 m;layout(location=7) in vec4 c;layout(location=8) in float ro;uniform mat4 V;';
    this.ps = this.prog(VS + 'void main(){gl_Position=V*m*vec4(p,1.);}', 'void main(){}');
    this.pm = this.prog(VS + 'uniform mat4 L;out vec3 P,N;out vec4 C,Q;out float R;out vec2 U;void main(){vec4 w=m*vec4(p,1.);P=w.xyz;mat3 k=mat3(m);vec3 s=vec3(dot(k[0],k[0]),dot(k[1],k[1]),dot(k[2],k[2]));N=k*(n/s);C=c;R=ro;U=uv;Q=L*vec4(P+normalize(N)*.03,1.);gl_Position=V*w;}',
      `in vec3 P,N;in vec4 C,Q;in float R;in vec2 U;uniform vec3 E,K;uniform sampler2DShadow Z;uniform sampler2D X;uniform float mode,off,rows,hot,cells,far;out vec4 o;
      float card(vec3 d,vec3 c,vec2 s,float b){vec3 r=normalize(cross(vec3(0,1,0),c)),u=cross(c,r);float k=dot(d,c);if(k<=0.)return 0.;vec2 q=abs(vec2(dot(d,r),dot(d,u))/k)-s;return smoothstep(b,-b,max(q.x,q.y));}
      vec3 env(vec3 d,float r){float b=.03+r*.7;vec3 c=mix(vec3(.80,.83,.85),vec3(.95,.97,1.),smoothstep(-.2-r,.8+r,d.y));c=mix(c,vec3(.13,.16,.18),.92*card(d,normalize(vec3(-.95,.12,.35)),vec2(.34,1.6),b)*(1.-r*.6));c=mix(c,vec3(.10,.13,.15),.9*card(d,normalize(vec3(.9,.1,-.5)),vec2(.55,1.4),b)*(1.-r*.6));c=mix(c,vec3(.2,.23,.25),.75*card(d,normalize(vec3(.15,.05,1.)),vec2(.22,.5),b)*(1.-r*.7));c+=1.5*card(d,normalize(vec3(-.35,.95,.45)),vec2(.5,.36),b)*(1.-r*.55);c+=.8*card(d,normalize(vec3(.6,.5,.75)),vec2(.16,.6),b)*(1.-r*.6);return c;}
      float shade(){vec3 q=Q.xyz/Q.w*.5+.5;if(q.x<0.||q.x>1.||q.y<0.||q.y>1.||q.z>1.)return 1.;float s=0.;float w=(mode<0.?3.1:1.5)/1024.;for(int i=-3;i<=3;i++)for(int j=-3;j<=3;j++)s+=texture(Z,vec3(q.xy+vec2(i,j)*w,q.z-.0015));return s/49.;}
      void main(){float s=shade();if(mode<0.){float f=smoothstep(far,far*.35,length(P.xz));o=vec4(mix(vec3(1.),vec3(.62,.68,.72),(1.-s)*.62*f),1.);return;}
      vec3 v=normalize(E-P),n=normalize(N);vec3 c=C.rgb;float me=C.a,r=R;bool bk=dot(n,v)<0.;if(bk)n=-n;
      if(mode>.5&&mode<1.5){float u=(U.x+off)*(bk?-1.:1.),k=mod(floor(u),rows)+(bk?rows:0.);vec2 g=vec2(u,U.y/rows/2.);vec4 t=textureGrad(X,vec2(fract(u),(k+U.y)/rows/2.),dFdx(g),dFdy(g));if(bk){c=mix(vec3(.004,.36,.17),vec3(.004,.012,.016),t.a);r=.3;}else c=mix(c,pow(t.rgb,vec3(2.2)),t.a);}
      if(mode>1.5){float u=U.x*cells+off,k=mod(floor(u),rows),f=fract(u);vec2 g=vec2(1.-U.y,u/rows);vec4 t=textureGrad(X,vec2(1.-U.y,(k+f)/rows),dFdx(g),dFdy(g));float ac=smoothstep(.62,.5,abs(U.x*cells-hot));c=mix(c,mix(vec3(.82),vec3(1.),ac),t.a);c*=1.-.75*smoothstep(.035,.0,min(f,1.-f));}
      float ks=max(dot(n,K),0.)*s;vec3 F0=mix(vec3(.045),c,me),h=normalize(K+v);float nv=max(dot(n,v),0.);vec3 F=F0+(max(vec3(1.-r),F0)-F0)*pow(1.-nv,5.);
      vec3 am=mix(vec3(.50,.53,.55),vec3(.80,.83,.86),n.y*.5+.5);vec3 q=c*(1.-me)*(am*mix(.78,1.,s)+ks*.95)+env(reflect(-v,n),r)*F*mix(.7,1.,s)*mix(1.,mix(.34,1.08,smoothstep(-.35,.55,reflect(-v,n).y+.12*sin(reflect(-v,n).x*5.))),me);q+=F*pow(max(dot(n,h),0.),mix(500.,18.,r))*s*(1.-r)*2.2;q=q/(1.+max(max(q.r,max(q.g,q.b))-.85,0.)*.6);o=vec4(pow(clamp(q,0.,1.),vec3(1./2.2)),1.);}`);
    const st = this.sh = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, st); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, 1024, 1024); [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE]].forEach(([k, v]) => gl.texParameteri(gl.TEXTURE_2D, k, v));
    this.fb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, st, 0); gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    this.floor = this.mesh([-60, 0, -60, 0, 1, 0, 0, 0, 60, 0, -60, 0, 1, 0, 1, 0, 60, 0, 60, 0, 1, 0, 1, 1, -60, 0, 60, 0, 1, 0, 0, 1], [0, 1, 2, 0, 2, 3]); this.build();
  }
  draw() {
    const gl = this.gl, c = this.cv; if (!gl || !c || !c.clientWidth || gl.isContextLost()) return; const r = Math.min(2, (window.devicePixelRatio || 1) * (c.getBoundingClientRect().width / c.clientWidth || 1), 2600 / c.clientWidth), W = Math.round(c.clientWidth * r), H = Math.round(c.clientHeight * r); if (c.width !== W || c.height !== H) { c.width = W; c.height = H; }
    this.sx += (this.mx - this.sx) * 0.05; this.sy += (this.my - this.sy) * 0.05; this.q = []; const v = this.scene(), as = W / H, nar = as < 0.9;
    const yaw = v.yaw + this.sx * 0.5, pit = Math.max(0.02, v.pit + this.sy * 0.25), D = nar ? v.pd || v.dist * 1.5 : v.dist, C = v.at, E = [C[0] + Math.sin(yaw) * Math.cos(pit) * D, Math.max(0.3, C[1] + Math.sin(pit) * D), C[2] + Math.cos(yaw) * Math.cos(pit) * D], f = 1 / Math.tan(0.28), n = 0.5, F = 140;
    const PV = this.mul([f / as, 0, 0, 0, 0, f, 0, 0, nar ? 0 : -v.ox, -(nar && v.py !== undefined ? v.py : v.oy), (F + n) / (n - F), -1, 0, 0, 2 * F * n / (n - F), 0], this.look(E, C)), K = [-0.40, 0.83, 0.39], R = v.R, LV = this.mul([1 / R, 0, 0, 0, 0, 1 / R, 0, 0, 0, 0, -1 / 40, 0, 0, 0, 0, 1], this.look(K.map((k, i) => C[i] * (i === 1 ? 0.6 : 1) + k * 30), [C[0], C[1] * 0.6, C[2]])); LV[14] += 0; for (let i = 0; i < 4; i++) LV[i * 4 + 2] = LV[i * 4 + 2]; LV[14] -= 0.75;
    gl.enable(gl.DEPTH_TEST); gl.bindFramebuffer(gl.FRAMEBUFFER, this.fb); gl.viewport(0, 0, 1024, 1024); gl.clear(gl.DEPTH_BUFFER_BIT); gl.useProgram(this.ps.p); gl.uniformMatrix4fv(this.ps.u.V, false, LV); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1.5, 3);
    this.q.forEach(([m, k]) => { gl.bindVertexArray(m.va); gl.drawElementsInstanced(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0, k); }); gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.clearColor(1, 1, 1, 1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); const u = this.pm.u; gl.useProgram(this.pm.p); gl.uniformMatrix4fv(u.V, false, PV); gl.uniformMatrix4fv(u.L, false, LV); gl.uniform3fv(u.E, E); gl.uniform3fv(u.K, K); gl.uniform1i(u.Z, 0); gl.uniform1i(u.X, 1); gl.uniform1f(u.far, v.far || R * 1.6); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.sh); gl.activeTexture(gl.TEXTURE1);
    const I = this.T(0, 0, 0); this.put(this.floor, [[I, [1, 1, 1]]], { mode: -1 }); this.q.forEach(([m, k, o]) => { gl.uniform1f(u.mode, o.mode || 0); gl.uniform1f(u.off, o.off || 0); gl.uniform1f(u.rows, o.rows || 1); gl.uniform1f(u.hot, o.hot || 0); gl.uniform1f(u.cells, o.cells || 1); gl.bindTexture(gl.TEXTURE_2D, o.tex || null); gl.bindVertexArray(m.va); gl.drawElementsInstanced(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0, k); });
    gl.bindVertexArray(null); gl.activeTexture(gl.TEXTURE0);
  }
  loop = (now) => { this.raf = requestAnimationFrame(this.loop); const dt = Math.min(0.05, (now - (this.prev || now)) / 1000); this.prev = now; if (!this.on || this.still) return; this.t += dt; this.draw(); };
  start = (el) => {
    if (!el || el === this.cv) return; this.cv = el; this.mq = window.matchMedia('(prefers-reduced-motion: reduce)'); this.gl = el.getContext('webgl2', { antialias: true, alpha: false }); if (!this.gl) return; this.setup();
    el.addEventListener('webglcontextlost', (e) => e.preventDefault()); el.addEventListener('webglcontextrestored', () => { this.setup(); this.draw(); });
    this.onMq = () => { this.still = this.mq.matches; if (this.still) this.t = this.HOLD; this.draw(); }; this.mq.addEventListener('change', this.onMq); this.onMq();
    this.io = new IntersectionObserver((e) => { this.on = e[e.length - 1].isIntersecting; }); this.io.observe(el); this.ro = new ResizeObserver(() => this.draw()); this.ro.observe(el);
    if (document.fonts) document.fonts.load('500 20px Technor').then(() => { if (this.gl && this.cv) { this.ups.forEach((f) => f()); this.draw(); } }).catch(() => {});
    this.raf = requestAnimationFrame(this.loop);
  };
  lean = (e) => { const b = this.cv.getBoundingClientRect(); this.mx = (e.clientX - b.left) / b.width - 0.5; this.my = (e.clientY - b.top) / b.height - 0.5; };
  stop() { cancelAnimationFrame(this.raf); [this.io, this.ro].forEach((o) => o && o.disconnect()); if (this.mq && this.onMq) this.mq.removeEventListener('change', this.onMq); this.cv = null; }
}
