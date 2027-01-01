/* 温泉・サウナの施設を360度で見回す画面（外部のライブラリなし）。
   置き方：<div class="spa3d" data-spa3d="/data/spa3d/<施設>.json"></div>
   はじめは1枚の絵だけを出し、押してから360度の画像を読む。画像は Blender で作った3D（scripts は .claude/prototypes/spa3d/）。
   json：{name, poster, scenes:[{key,label,src,cam:[x,y,z],yaw,view,fov,spots:[{at:[x,y,z],text,to}]}], plan:{src,label,text}} */
(function () {
  'use strict';
  var RAD = Math.PI / 180;
  var VS = 'attribute vec2 p;varying vec2 v;void main(){v=p;gl_Position=vec4(p,0.,1.);}';
  var FS = 'precision highp float;varying vec2 v;uniform sampler2D t;uniform vec4 c;uniform float k;' + // c=(向き,上下,横の広さtan,縦の広さtan)
    'void main(){vec3 d=normalize(vec3(v.x*c.z,1.,v.y*c.w));float s=sin(c.y),o=cos(c.y);' +
    'd=vec3(d.x,d.y*o-d.z*s,d.y*s+d.z*o);float a=atan(d.x,d.y)+c.x;' +
    'vec2 u=vec2(fract(a/6.2831853+.5),.5-asin(clamp(d.z,-1.,1.))/3.1415927);gl_FragColor=vec4(texture2D(t,u).rgb*k,1.);}';

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }

  function track(name, data) {
    if (window.gtag) window.gtag('event', name, data);
  }

  function start(box, D) {
    var stage = el('div', 's3-stage'), cv = el('canvas', 's3-cv'), layer = el('div', 's3-layer'), tabs = el('div', 's3-tabs');
    var wait = el('div', 's3-wait', '読み込んでいます'), big = el('button', 's3-big', '大きく見る'), hint = el('div', 's3-hint', '指でなぞると見回せます'), cap = el('p', 's3-cap');
    var plan = el('img', 's3-plan');
    big.type = 'button';
    cv.tabIndex = 0;
    cv.setAttribute('role', 'img');
    stage.appendChild(cv); stage.appendChild(plan); stage.appendChild(layer); stage.appendChild(wait); stage.appendChild(hint); stage.appendChild(big);
    box.innerHTML = '';
    box.appendChild(tabs); box.appendChild(stage); box.appendChild(cap);
    var gl = cv.getContext('webgl', { antialias: false, alpha: false });
    if (!gl) { wait.textContent = 'この端末では3Dを表示できません'; return; }
    function sh(type, src) { var s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; }
    var pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.bindAttribLocation(pr, 0, 'p'); gl.linkProgram(pr); gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);  gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    var uc = gl.getUniformLocation(pr, 'c'), uk = gl.getUniformLocation(pr, 'k');
    var tex = {}, cur = null, yaw = 0, pit = 0, fov = 70, vy = 0, vp = 0, req = 0, fade = 0, born = 0, seen = 0, marks = [], drag = {}, n = 0, pinch = 0, token = 0;

    function size() {
      var r = Math.min(2, window.devicePixelRatio || 1), w = Math.round(cv.clientWidth * r), h = Math.round(cv.clientHeight * r);
      if (w && h && (cv.width !== w || cv.height !== h)) { cv.width = w; cv.height = h; gl.viewport(0, 0, w, h); }
    }
    function tans() { // fov は長い辺の広さ
      var a = cv.width / Math.max(1, cv.height), t = Math.tan(fov * RAD / 2);
      return a >= 1 ? [t, t / a] : [t * a * 1.25, t * 1.25];
    }
    function draw() {
      req = 0;
      if (!cur || !tex[cur.key]) return;
      size();
      if (Math.abs(vy) + Math.abs(vp) > 0.0002 && !n) { yaw += vy; pit += vp; vy *= 0.92; vp *= 0.92; ask(); }
      pit = Math.max(-1.35, Math.min(1.35, pit));
      if (fade < 1) { fade = Math.min(1, 0.3 + (Date.now() - born) / 350); ask(); }
      var t = tans();
      gl.uniform4f(uc, yaw, pit, t[0], t[1]);
      gl.uniform1f(uk, fade);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      // 印：位置は小さな丸。文字は画面の端で切れないように寄せ、ほかの印・下のボタンと重なるときはたたむ
      var W = cv.clientWidth, H = cv.clientHeight, used = [], list = [];
      marks.forEach(function (m) {
        var a = m.az - yaw, x = Math.cos(m.al) * Math.sin(a), y = Math.cos(m.al) * Math.cos(a), z = Math.sin(m.al), s = Math.sin(pit), c = Math.cos(pit);
        var f = y * c + z * s, u = z * c - y * s, px = x / f / t[0], py = u / f / t[1], on = f > 0.05 && Math.abs(px) < 0.97 && Math.abs(py) < 0.96;
        m.e.style.display = on ? '' : 'none';
        if (!on) return;
        m.x = (px + 1) / 2 * W; m.y = (1 - py) / 2 * H;
        m.e.style.transform = 'translate(' + m.x.toFixed(1) + 'px,' + m.y.toFixed(1) + 'px)';
        used.push([m.x - m.r, m.y - m.r, m.x + m.r, m.y + m.r, m]);
        list.push(m);
      });
      [big, hint].forEach(function (b) { if (b.offsetWidth) used.push([b.offsetLeft, b.offsetTop, b.offsetLeft + b.offsetWidth, b.offsetTop + b.offsetHeight, null]); });
      list.forEach(function (m) {
        if (!m.w) { m.w = m.l.offsetWidth; m.h = m.l.offsetHeight; }
        var lx = Math.max(6, Math.min(W - 6 - m.w, m.x - m.w / 2)), tops = [m.y - m.r - 3 - m.h, m.y + m.r + 3], k, ly, hit;
        for (k = 0; k < 2; k++) {
          ly = tops[k];
          hit = ly < 2 || ly + m.h > H - 2 || used.some(function (q) { return q[4] !== m && lx < q[2] + 3 && lx + m.w > q[0] - 3 && ly < q[3] + 2 && ly + m.h > q[1] - 2; });
          if (!hit) break;
        }
        m.l.style.visibility = hit ? 'hidden' : 'visible';
        if (hit) return;
        m.l.style.transform = 'translate(' + (lx - m.x).toFixed(1) + 'px,' + (ly - m.y).toFixed(1) + 'px)';
        used.push([lx, ly, lx + m.w, ly + m.h, m]);
      });
    }
    function ask() { if (!req) req = requestAnimationFrame(draw); }

    function show(s) {
      var my = ++token;
      if (tabs.children.length > 5) tabs.classList.add('s3-many');      // 6つ以上は2段に折り返す
      Array.prototype.forEach.call(tabs.children, function (b) { b.setAttribute('aria-pressed', b.dataset.k === s.key ? 'true' : 'false'); });
      cap.textContent = s.text || '';
      plan.style.display = s.plan ? 'block' : 'none';
      layer.innerHTML = ''; marks = []; vy = vp = 0;
      track('spa3d_scene', { spa: D.key, scene: s.key });
      if (s.plan) {
        hint.style.display = 'none'; wait.style.display = 'none';
        plan.src = s.src; plan.alt = D.name + 'の' + s.label;
        cur = null;
        return;
      }
      if (!seen) hint.style.display = '';
      cv.setAttribute('aria-label', D.name + 'の' + s.label + '（3Dのイメージ）。' + (s.text || ''));
      function go() {
        if (my !== token) return;
        wait.style.display = 'none';
        cur = s; fade = 0; born = Date.now(); yaw = (s.view - s.yaw) * RAD; pit = (s.pitch || 0) * RAD; fov = s.fov || 75;
        gl.bindTexture(gl.TEXTURE_2D, tex[s.key]);
        (s.spots || []).forEach(function (p) {
          var d = [p.at[0] - s.cam[0], p.at[1] - s.cam[1], p.at[2] - s.cam[2]], e = el(p.to ? 'button' : 'span', p.to ? 's3-go' : 's3-tag'), l = el('span', 's3-lb', p.text);
          e.appendChild(l);
          e.style.display = 'none';      // 位置が決まるまで出さない
          if (p.to) { e.type = 'button'; e.setAttribute('aria-label', p.text); e.addEventListener('click', function () { pick(p.to); }); }
          layer.appendChild(e);
          marks.push({ e: e, l: l, r: p.to ? 12 : 4, to: !!p.to, az: Math.atan2(d[0], d[1]) - s.yaw * RAD, al: Math.atan2(d[2], Math.hypot(d[0], d[1])) });
        });
        marks.sort(function (a, b) { return (b.to ? 1 : 0) - (a.to ? 1 : 0); });      // 行き先の文字を先に置く
        ask();
      }
      if (tex[s.key]) { go(); return; }
      wait.textContent = '読み込んでいます'; wait.style.display = '';
      var im = new Image();
      im.onload = function () {
        var t = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, t);
        var mx = gl.getParameter(gl.MAX_TEXTURE_SIZE), src = im;
        if (im.width > mx) { src = el('canvas'); src.width = mx; src.height = mx / 2; src.getContext('2d').drawImage(im, 0, 0, mx, mx / 2); }
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, src);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        tex[s.key] = t;
        if (cur && my !== token) gl.bindTexture(gl.TEXTURE_2D, tex[cur.key]);
        go();
      };
      im.onerror = function () { if (my === token) wait.textContent = '読み込めませんでした。もう一度ボタンを押してください'; };
      im.src = s.src;
    }
    function pick(k) { D.scenes.forEach(function (s) { if (s.key === k) show(s); }); }

    D.scenes.forEach(function (s) {
      var b = el('button', '', s.label);
      b.type = 'button'; b.dataset.k = s.key;
      b.addEventListener('click', function () { show(s); });
      tabs.appendChild(b);
    });
    cv.addEventListener('pointerdown', function (e) {
      drag[e.pointerId] = [e.clientX, e.clientY]; n = Object.keys(drag).length; pinch = 0; vy = vp = 0;
      if (cv.setPointerCapture) cv.setPointerCapture(e.pointerId);
    });
    cv.addEventListener('pointermove', function (e) {
      var d = drag[e.pointerId];
      if (!d || !cur) return;
      var dx = e.clientX - d[0], dy = e.clientY - d[1], t = tans();
      drag[e.pointerId] = [e.clientX, e.clientY];
      if (n === 2) {
        var k = Object.keys(drag), q = Math.hypot(drag[k[0]][0] - drag[k[1]][0], drag[k[0]][1] - drag[k[1]][1]);
        if (pinch) fov = Math.max(35, Math.min(95, fov * pinch / q));
        pinch = q;
      } else {
        vy = -dx * 2 * t[0] / cv.clientWidth; vp = dy * 2 * t[1] / cv.clientHeight;
        yaw += vy; pit += vp;
      }
      if (!seen) { seen = 1; hint.style.display = 'none'; }
      ask();
    });
    ['pointerup', 'pointercancel'].forEach(function (v) {
      cv.addEventListener(v, function (e) { delete drag[e.pointerId]; n = Object.keys(drag).length; pinch = 0; ask(); });
    });
    cv.addEventListener('keydown', function (e) {
      var k = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, 0.08], ArrowDown: [0, -0.08] }[e.key];
      if (k) { yaw += k[0]; pit += k[1]; e.preventDefault(); ask(); }
    });
    function setBig(on) {
      box.classList.toggle('s3-full', on);
      big.textContent = on ? '閉じる' : '大きく見る';
      document.documentElement.style.overflow = on ? 'hidden' : '';
      ask();
    }
    big.addEventListener('click', function () { setBig(!box.classList.contains('s3-full')); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setBig(false); });
    window.addEventListener('resize', ask);
    show(D.scenes[0]);
  }

  function init(box) {
    var b = box.querySelector('button');
    if (!b) return;
    b.addEventListener('click', function () {
      b.disabled = true;
      fetch(box.dataset.spa3d).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (D) {
        track('spa3d_open', { spa: D.key });
        start(box, D);
      }).catch(function () { b.disabled = false; });
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll('.spa3d'), init);
})();
