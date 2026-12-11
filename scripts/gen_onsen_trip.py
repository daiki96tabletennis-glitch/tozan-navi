"""温泉旅行とゆる登山のハブ・プラン・OGP画像を生成する。"""

import importlib
import json
import re
import sys
from html import escape, unescape
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.dont_write_bytecode = True
import ym_icons as Y

ROOT = Path(__file__).resolve().parent.parent
ic = lambda n: Y.svg(n)

def carousel(plan, keys):
    """山ページと同じく4.5秒ごとに切り替える。説明の文も写真に合わせて替える"""
    PH, CAP = plan['PH'], plan['CAP']
    imgs = ''.join('<img src="%s" alt="%s" loading="lazy"%s>' % (PH[k][0], PH[k][1], ' class="on"' if i == 0 else '') for i, k in enumerate(keys))
    dots = ''.join('<i%s></i>' % (' class="on"' if i == 0 else '') for i in range(len(keys)))
    caps = ''.join('<span%s>%s</span>' % (' class="on"' if i == 0 else '', CAP.get(k, PH[k][1])) for i, k in enumerate(keys))
    cred = '<br>'.join('写真%d：%s' % (i + 1, credit(PH[k])) for i, k in enumerate(keys))
    return ('<figure class="ph car">%s<div class="cdots">%s</div><details class="ym-photo-credit"><summary>写真クレジット</summary>%s</details></figure>'
            '<p class="phc ccap">%s</p>' % (imgs, dots, cred, caps))
def credit(t):
    who, lic, url = t[2], t[3], t[4]; site = t[5] if len(t) > 5 else 'Wikimedia Commons'
    if not url:
        return '%s（%s）' % (who, lic)
    return '%s（%s）／<a href="%s" rel="noopener" target="_blank">%s</a>' % (who, lic, url, site)
def photo(plan, k, cls='ph'):
    PH, CAP = plan['PH'], plan['CAP']
    src, alt, who, lic, url = PH[k][:5]; site = PH[k][5] if len(PH[k]) > 5 else 'Wikimedia Commons'
    cap = CAP.get(k, '')
    return ('<figure class="%s"><img src="%s" alt="%s" loading="lazy">' % (cls, src, alt) + ('<details class="ym-photo-credit"><summary>写真クレジット</summary>'
            '写真：%s</details></figure>' % credit(PH[k])) + (('<p class="phc">' + cap + '</p>') if cap else ''))

def pin_js(lst):
    return json.dumps(lst, ensure_ascii=False)

def timeline(rows, highlights=(), turn=None):
    out = []
    for t, i, h, b, s in rows:
        clock = re.match(r'\d{1,2}:\d{2}', t)
        if turn and clock and clock[0].zfill(5) >= turn.zfill(5):
            out.append(f'<li class="highlight caution"><div class="tl-t">{turn}</div>'
                       f'<div class="tl-dot">{ic("triangle-alert")}</div><div class="tl-c">'
                       '<b>引き返す時刻</b></div></li>')
            turn = None
        marker = ' class="highlight"' if t in highlights else ''
        out.append('<li%s><div class="tl-t">%s</div><div class="tl-dot">%s</div><div class="tl-c"><b>%s</b><p>%s</p>%s</div></li>'
                   % (marker, re.sub(r'(か|／)', r'\1<wbr>', t), ic(i), h, b, ('<small>%s</small>' % s) if s else ''))
    return '<ol class="tl">%s</ol>' % ''.join(out)

def steps(rows, note):
    out = []
    for n, (h, b, t) in enumerate(rows, 1):
        out.append('<li><span class="sn">%d</span><div><b>%s</b>%s<p>%s</p></div></li>' % (n, h, (' <em>%s</em>' % t) if t else '', b))
    return ('<ol class="steps">%s</ol><p class="attr">%s</p>' % (''.join(out), note))

CSS = r"""
*{box-sizing:border-box}body{margin:0;background:#f7f4ee;color:#2b2a26;font-family:'Zen Kaku Gothic New',sans-serif;line-height:1.75;-webkit-text-size-adjust:100%}
.ym-ic{width:1em;height:1em;vertical-align:-.15em;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.wrap{max-width:680px;margin:0 auto;padding:0 16px 60px}
.hero{margin:0 -16px;padding:22px 20px 26px;background:linear-gradient(160deg,#e9dfcf 0%,#f7f4ee 70%);}
.kicker{display:inline-block;font-size:12px;letter-spacing:.08em;color:#8a5a3b;background:#fff;border-radius:99px;padding:3px 12px}
h1{font-family:'Noto Serif JP',serif;font-size:27px;line-height:1.45;margin:12px 0 10px}
.lead{font-size:15px;color:#4a463f;margin:0}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.chip{background:#fff;border-radius:12px;padding:8px 12px;font-size:13px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.chip b{display:block;font:700 18px Outfit,sans-serif;color:#4e6535}
h2{font-family:'Noto Serif JP',serif;font-size:21px;margin:38px 0 6px}
.sub{font-size:13px;color:#6b665c;margin:0 0 14px}
.card{background:#fff;border-radius:18px;padding:18px;box-shadow:0 2px 10px rgba(60,50,30,.07);margin-bottom:14px}
.hph{margin:0 -16px;position:relative}.hph img{display:block;width:100%;height:300px;object-fit:cover;object-position:50% 60%}
.ph{margin:0;position:relative}.chk{list-style:none;padding:0;margin:0}.chk li{background:#fff;border-radius:14px;padding:12px 14px;margin-bottom:8px;font-size:14px;box-shadow:0 1px 4px rgba(60,50,30,.06)}.chk a{color:#4e6535}.note>b{display:block}.note p{margin:4px 0 0}.bring small{display:block;font-size:11.5px;color:#7a746a;line-height:1.5}.trouble summary{font-weight:700}.car{height:190px;overflow:hidden}.car img{position:absolute;inset:0;opacity:0;transition:opacity .9s}.car img.on{opacity:1}.cdots{position:absolute;left:0;right:0;bottom:9px;display:flex;gap:6px;justify-content:center}.cdots i{width:7px;height:7px;border-radius:50%;background:rgba(255,255,255,.55)}.cdots i.on{background:#fff}.ccap span{display:none}.ccap span.on{display:inline}.sph{margin:-2px 0 10px}.sph img{border-radius:10px}.phc{font-size:11.5px;color:#6b6358;padding:7px 14px 0;margin:0;line-height:1.5}.ph img{display:block;width:100%;height:190px;object-fit:cover}
.ym-photo-credit{position:absolute;right:6px;bottom:6px;font-size:10px;color:#fff;background:rgba(0,0,0,.45);border-radius:6px;padding:2px 6px;max-width:90%}
.ym-photo-credit summary{cursor:pointer;list-style:none}.ym-photo-credit a{color:#fff}
.trip{display:grid;gap:14px}.tc{background:#fff;border-radius:18px;overflow:hidden;box-shadow:0 2px 10px rgba(60,50,30,.07)}
.tt{padding:12px 16px 14px}.tt span{font:700 12px Outfit,sans-serif;color:#8a5a3b;letter-spacing:.05em}.tt b{display:block;font-size:16px;margin:2px 0}.tt p{margin:0;font-size:13px;color:#5d574c}
@media(min-width:600px){.trip{grid-template-columns:1fr 1fr}}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.three div{background:#fff;border-radius:14px;padding:14px 10px;text-align:center;font-size:13px;box-shadow:0 1px 6px rgba(0,0,0,.05)}
.three .ym-ic{width:28px;height:28px;color:#8a5a3b;display:block;margin:0 auto 6px}
.daytab{display:flex;gap:8px;margin-bottom:12px}.daytab button{flex:1;border:0;border-radius:99px;padding:10px;font:inherit;font-weight:700;background:#ece6da;color:#6b665c}
.daytab button.on{background:#4e6535;color:#fff}
.tl{list-style:none;margin:0;padding:0}.tl li{display:grid;grid-template-columns:52px 34px 1fr;gap:6px;position:relative;padding-bottom:16px}
.tl li:before{content:'';position:absolute;left:68px;top:30px;bottom:0;border-left:2px dotted #cfc6b5}.tl li:last-child:before{display:none}
.tl-t{font:700 14px Outfit,sans-serif;color:#8a5a3b;padding-top:5px;text-align:right}
.tl-dot{width:32px;height:32px;border-radius:50%;background:#f1ebe0;display:flex;align-items:center;justify-content:center;color:#4e6535;font-size:16px}
.tl-c b{font-size:15px}.tl-c p{margin:2px 0;font-size:14px;color:#4a463f}.tl-c small{display:block;font-size:12px;color:#7d776b}
.note{background:#fff7e6;border-radius:12px;padding:10px 14px;font-size:13px;color:#6b4a12}
.note .ym-ic{color:#c47f12}
#map{height:360px;border-radius:16px;overflow:hidden;margin-bottom:8px}
.maptab{display:flex;gap:6px;margin-bottom:8px}.maptab button{border:1px solid #d8d0c0;background:#fff;border-radius:99px;padding:5px 12px;font:inherit;font-size:13px}
.maptab button.on{background:#4e6535;border-color:#4e6535;color:#fff}
.mapwrap{position:relative}.locbtn{position:absolute;right:10px;bottom:28px;z-index:500;border:0;border-radius:99px;background:#fff;box-shadow:0 2px 8px rgba(0,0,0,.25);padding:9px 14px;font:inherit;font-size:13px;font-weight:700;color:#2d6fa3}
.locbtn.on{background:#2d6fa3;color:#fff}
.gps{border-radius:12px;padding:10px 14px;font-size:14px;margin:0 0 8px;display:none}.gps.ok{display:block;background:#eaf2fa;color:#1f4f78}.gps.off{display:block;background:#fdecea;color:#8a2b1f}.gps.wait{display:block;background:#f1ede4;color:#5d574c}
.save{background:#fff;border-radius:16px;padding:14px 16px;box-shadow:0 1px 6px rgba(0,0,0,.05);margin-top:10px}
.save b{display:block;font-size:15px}.save p{margin:4px 0 10px;font-size:13px;color:#5d574c}
.save button{width:100%;border:0;border-radius:99px;background:#4e6535;color:#fff;padding:12px;font:inherit;font-weight:700}
.a2hs{margin-top:12px;border-top:1px solid #eee6d8;padding-top:10px}.a2hs summary{cursor:pointer;font-weight:700;font-size:14px;color:#4e6535;list-style:none;border:1.5px solid #4e6535;border-radius:99px;padding:10px 14px;text-align:center}
.a2hs summary::-webkit-details-marker{display:none}.a2hs ol{margin:10px 0 4px;padding-left:20px;font-size:14px;line-height:1.7}.a2hs p{font-size:12px;margin:4px 0 0}.a2hs li b{display:inline;font-size:inherit}
.save button:disabled{background:#9aa88a}.save .st{font-size:13px;margin-top:8px;color:#4e6535}
.bar{height:6px;background:#eee6d8;border-radius:9px;overflow:hidden;margin-top:8px;display:none}.bar i{display:block;height:100%;width:0;background:#4e6535}
.attr{font-size:11px;color:#8b8478}
.steps{list-style:none;margin:0;padding:0}.steps li{display:flex;gap:12px;padding:12px 0;border-bottom:1px solid #eee6d8}
.sn{flex:none;width:28px;height:28px;border-radius:50%;background:#4e6535;color:#fff;font:700 14px Outfit;display:flex;align-items:center;justify-content:center}
.steps b{font-size:15px}.steps em{font-style:normal;font-size:12px;color:#8a5a3b;background:#f6eee2;border-radius:99px;padding:1px 8px;margin-left:4px}.steps p{margin:2px 0 0;font-size:14px;color:#4a463f}
.seatab{display:flex;gap:6px;margin-bottom:10px}.seatab button{flex:1;border:1px solid #d8d0c0;background:#fff;border-radius:99px;padding:8px 0;font:inherit;font-size:13px}
.seatab button.on{background:#4e6535;border-color:#4e6535;color:#fff}.sp b{font-size:16px}.sp p{margin:6px 0;font-size:14px}.sp .foot{background:#f6f1e7;border-radius:10px;padding:8px 10px;font-size:13px}
.season{display:grid;grid-template-columns:1fr 1fr;gap:10px}.season div{border-radius:14px;padding:14px;font-size:14px}
.s-ok{background:#eef3e6}.s-ice{background:#e7eef4}.season b{display:block;font-size:15px;margin-bottom:4px}
.bring{display:grid;grid-template-columns:1fr 1fr;gap:8px;list-style:none;padding:0;margin:0}.bring li{background:#fff;border-radius:12px;padding:10px 12px;font-size:14px}
.bring .ym-ic{color:#4e6535;margin-right:4px}
.inn{display:flex;gap:12px;align-items:center;padding:12px 0;border-bottom:1px solid #eee6d8}
.inn > a{flex:none}
.inn b{display:block;font-size:15px}.inn span{font-size:12px;color:#7d776b}
.btn{display:block;text-align:center;background:#bf0000;color:#fff;border-radius:99px;padding:12px;font-weight:700;text-decoration:none;margin-top:12px}
.btn.g{background:#4e6535}
.lk{display:flex;flex-direction:column;gap:8px;margin:10px 0 4px}.lk a{display:block;background:#fff;border:1.5px solid #4e6535;color:#4e6535;border-radius:12px;padding:10px 14px;font-weight:700;font-size:14px;text-decoration:none}
footer{text-align:center;padding:24px 16px;font-size:12px;line-height:1.7;color:#a09888;border-top:1px solid #e8e4dc;margin-top:24px}.trip-links{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:12px}
.trip-links .card{margin:0;overflow:hidden}.trip-links img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover}
.trip-links h3{font-size:16px;margin:8px 0}.trip-links h3 a,.inn a{color:#4e6535}
.trip-links p,.st-credit{font-size:12px}.st-credit{text-align:right;margin:6px 0 0}
.inn img{display:block;width:84px;height:64px;object-fit:cover;border-radius:10px}
.compare{overflow-x:auto}.compare table{border-collapse:collapse;min-width:540px;width:100%;font-size:14px}
.compare th,.compare td{padding:8px;text-align:left;border-bottom:1px solid #eee6d8}
.faq details{background:#fff;border-radius:14px;padding:12px 16px;margin-bottom:8px}.faq summary{font-weight:700;cursor:pointer}
.access{font-size:14px}.access td{padding:6px 4px;border-bottom:1px solid #eee6d8;vertical-align:top}.access td:first-child{white-space:nowrap;color:#8a5a3b;font-weight:700}
@media(max-width:420px){h1{font-size:24px}.three{grid-template-columns:1fr}.three div{display:flex;gap:10px;text-align:left;align-items:center}.three .ym-ic{margin:0}}
"""

PLAN_CSS = r"""
.plan{--green:#4e6535;--green-bg:#eef2e6;--blue:#2f6690;--blue-bg:#e8f0f6;--amber:#9a6412;--amber-bg:#fbf1df}
.plan h2{margin-top:40px;scroll-margin-top:16px}
.plan h2 .ym-ic{color:var(--green);font-size:.85em}
.plan h3{font-size:15px;margin:16px 0 8px}
.plan .point{font-size:17px;font-weight:700;line-height:1.55;margin:0 0 10px}
.plan .sub{margin-bottom:14px}
.plan .caution{background:var(--amber-bg);border:1px solid var(--amber)}
.plan .caution .ym-ic,.plan .caution .label{color:var(--amber)}
.overview{margin:0 0 12px}
.overview-title{font-size:19px;font-weight:700;margin:0 0 12px}
.stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px}
.stat{background:var(--blue-bg);border:1px solid transparent;border-radius:12px;padding:10px;line-height:1.4}
.stat .label,.stat small{display:block;font-size:12px;color:#5d574c}
.stat strong{display:block;margin:3px 0;font:700 22px/1.2 Outfit,'Zen Kaku Gothic New',sans-serif;color:var(--blue);overflow-wrap:anywhere}
.stat.caution strong{color:var(--amber)}
.stat.gear{background:var(--green-bg)}
.stat.txt strong{font-size:16px;line-height:1.4}
.stat.gear strong{color:var(--green)}
.jumps,.flow{display:flex;gap:8px;overflow-x:auto;padding:2px 2px 8px}
.jumps a{flex:none;color:var(--green);background:var(--green-bg);border-radius:99px;padding:7px 12px;font-size:13px;font-weight:700;text-decoration:none}
.flow{list-style:none;margin:0 0 14px;gap:10px 16px;align-items:stretch;flex-wrap:wrap;overflow:visible}
.flow li{position:relative;flex:0 0 62px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:4px;font-size:11px;font-weight:700;line-height:1.4;color:var(--green);background:var(--green-bg);padding:8px 4px;border-radius:10px}
.flow li:not(:last-child)::after{content:'→';position:absolute;right:-15px;top:13px;color:var(--green)}
.flow li .ym-ic{font-size:20px}
.plan .chk li{padding:16px}
.plan .chk li p{margin:4px 0 0;font-size:13px;color:#5d574c}
.check-mark{display:inline-grid;place-items:center;vertical-align:middle;width:19px;height:19px;border:1px solid var(--amber);border-radius:4px}
.plan .tl li{grid-template-columns:minmax(58px,76px) 32px minmax(0,1fr);padding:8px 6px 14px;gap:8px}
.plan .tl li::before{display:none}
.plan .tl li.highlight{background:var(--blue-bg);border-radius:12px;margin:3px 0}
.plan .tl li.caution{background:var(--amber-bg)}
.plan .tl li.caution .tl-t{color:var(--amber)}
.plan .tl-t{font-size:21px;color:var(--blue);text-align:left;padding-top:3px}
.plan .tl-c p{font-size:12px;color:#5d574c}
.plan .tl-c small{color:#5d574c}
.plan .note{padding:16px}
.plan .bring{grid-template-columns:repeat(2,minmax(0,1fr))}
.plan .bring li{display:flex;align-items:flex-start;gap:8px;padding:16px}
.gear-icon{display:grid;flex:0 0 28px;place-items:center;width:28px;height:28px;border-radius:50%;background:var(--green-bg)}
.plan .gear-icon .ym-ic{margin:0}
.plan .caution .gear-icon{background:#fff}
.plan .bring small,.plan .attr{color:#6b665c}
.supplement{padding:6px 10px;margin:10px 0;background:#f1efeb;color:#6b665c;border-radius:10px;font-size:12px}
.supplement summary{cursor:pointer}
.supplement .lk a{font-size:12px;padding:6px 10px;border:1px solid #c9c3b8;color:#5d574c;font-weight:400}
.access-list{margin:0}
.access-row{padding:12px 0;border-bottom:1px solid #eee6d8}
.access-row:first-child{padding-top:0}
.access-row dt{font-size:15px;font-weight:700;margin-bottom:3px;color:var(--green)}
.access-row dt.caution{display:inline-block;border-radius:8px;padding:2px 8px;color:var(--amber)}
.access-row dd{margin:0;font-size:13px;color:#5d574c;overflow-wrap:anywhere}
.access-time{font:700 19px Outfit,sans-serif;color:var(--blue);white-space:nowrap}
.access-segment{display:flow-root}
.fare{float:right;margin-left:8px;text-align:right;color:#2b2a26}
.fare b{font:700 16px Outfit,'Zen Kaku Gothic New',sans-serif;white-space:nowrap}
@media(max-width:520px){.stats{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:380px){
 .plan .bring li{padding:12px;gap:6px}
 .plan .tl li{grid-template-columns:58px 25px minmax(0,1fr);gap:5px}
 .plan .tl-dot{width:25px;height:25px}
 .plan .tl-t{font-size:19px}
}
"""

JS = r"""
(function(){
  if(window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.querySelectorAll('.car').forEach(function(f){
    var im=f.querySelectorAll('img'), d=f.querySelectorAll('.cdots i'), c=f.nextElementSibling.querySelectorAll('span'), n=0;
    if(im.length<2) return;
    setInterval(function(){
      [im,d,c].forEach(function(a){a[n].classList.remove('on');});
      n=(n+1)%im.length;
      [im,d,c].forEach(function(a){a[n].classList.add('on');});
    },4500);
  });
})();
function sea(n){document.querySelectorAll('.seatab button').forEach(function(b,i){b.className=i===n?'on':''});document.querySelectorAll('.sp').forEach(function(d,i){d.style.display=i===n?'':'none'});}
function day(n){document.querySelectorAll('.daytab button').forEach(function(b,i){b.className=i===n?'on':''});
 document.getElementById('d1').style.display=n===0?'':'none';document.getElementById('d2').style.display=n===1?'':'none';}
var LINE=%LINE%,PINS=%PINS%,WIDE=%WIDE%,map,lay;
function icon(k){var c={bus:'#2d6fa3',start:'#4e6535',view:'#c47f12',top:'#8a3b2b',onsen:'#b5483a'}[k]||'#555';
 return L.divIcon({className:'',html:'<span style="display:block;width:16px;height:16px;border-radius:50%;background:'+c+';border:3px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4)"></span>',iconSize:[16,16],iconAnchor:[8,8]});}
function show(w){document.querySelectorAll('.maptab button').forEach(function(b,i){b.className=(i===w)?'on':''});
 if(lay)map.removeLayer(lay);lay=L.layerGroup().addTo(map);
 if(w===0){L.polyline(LINE,{color:'#e0533a',weight:5,opacity:.9}).addTo(lay);
  PINS.forEach(function(p){L.marker(p.p,{icon:icon(p.k)}).addTo(lay).bindTooltip(p.n,{permanent:true,direction:'top',offset:[0,-8]});});
  map.fitBounds(L.polyline(LINE).getBounds(),{padding:[70,60]});}
 else{L.polyline([WIDE[0].p,WIDE[1].p],{color:'#2d6fa3',weight:4,dashArray:'6 8'}).addTo(lay);
  WIDE.forEach(function(p){L.marker(p.p,{icon:icon(p.k)}).addTo(lay).bindTooltip(p.n+'<br><small>'+p.t+'</small>',{permanent:true,direction:'top',offset:[0,-8]});});
  map.fitBounds([WIDE[0].p,WIDE[2].p],{padding:[50,50]});}}

var TILE='https://cyberjapandata.gsi.go.jp/xyz/std/',CN=%CACHE_NAME%;
function tl(z,la,lo){var n=Math.pow(2,z);return [Math.floor((lo+180)/360*n),Math.floor((1-Math.log(Math.tan(la*Math.PI/180)+1/Math.cos(la*Math.PI/180))/Math.PI)/2*n)];}
function tileList(){var u=[],a,b,z,x,y,m=0.004,la=LINE.map(function(p){return p[0]}),lo=LINE.map(function(p){return p[1]});
 function box(z0,z1,n,w,s2,e){for(z=z0;z<=z1;z++){a=tl(z,n,w);b=tl(z,s2,e);for(x=a[0];x<=b[0];x++)for(y=a[1];y<=b[1];y++)u.push(TILE+z+'/'+x+'/'+y+'.png');}}
 box(12,17,Math.max.apply(0,la)+m,Math.min.apply(0,lo)-m,Math.min.apply(0,la)-m,Math.max.apply(0,lo)+m);
 box(%WIDE_BOX%);return u;}
function extra(){return [location.pathname,'https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js','https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css'];}
function savedState(){if(!window.caches)return;var d=localStorage.getItem(CN);if(d){document.getElementById('savest').textContent='保存ずみ（'+d+'）。電波が無くても、このページを開けば地図が出ます。';document.getElementById('savebtn').textContent='もう一度保存する';}}
function saveMap(){var st=document.getElementById('savest'),bt=document.getElementById('savebtn'),bar=document.getElementById('bar');
 if(!('serviceWorker' in navigator)||!window.caches){st.textContent='このブラウザでは保存できません。';return;}
 bt.disabled=true;bar.style.display='block';st.textContent='保存しています…';
 navigator.serviceWorker.register('../sw.js').then(function(){return caches.open(CN);}).then(function(c){
  var list=tileList().concat(extra()),done=0,fail=0,i=0;
  function next(){if(i>=list.length)return Promise.resolve();var u=list[i++];
   return fetch(u,{mode:u.indexOf('http')===0&&u.indexOf(location.origin)!==0?'cors':'same-origin'}).then(function(r){if(!r.ok)throw 0;return c.put(u,r);}).catch(function(){fail++;}).then(function(){done++;bar.firstChild.style.width=Math.round(done/list.length*100)+'%';st.textContent='保存しています… '+done+' / '+list.length;return next();});}
  return Promise.all([next(),next(),next(),next()]).then(function(){
   var d=new Date();var t=(d.getMonth()+1)+'月'+d.getDate()+'日';
   if(fail){st.textContent=fail+'枚を保存できませんでした。電波の良い所でもう一度押してください。';}
   else{localStorage.setItem(CN,t);st.textContent='保存しました（'+t+'）。電波が無くても、このページを開けば地図が出ます。';bt.textContent='もう一度保存する';}
   bt.disabled=false;});
 }).catch(function(){st.textContent='保存できませんでした。';bt.disabled=false;});}
var me,acc,wid;
function dist(a,b){var k=Math.PI/180,x=(b[1]-a[1])*k*Math.cos((a[0]+b[0])/2*k),y=(b[0]-a[0])*k;return Math.sqrt(x*x+y*y)*6371000;}
function near(p){var best=1e9,bi=0,i,ax,ay,bx,by,t,q,d,c=Math.cos(p[0]*Math.PI/180);
 for(i=0;i<LINE.length-1;i++){ax=LINE[i][1]*c;ay=LINE[i][0];bx=LINE[i+1][1]*c;by=LINE[i+1][0];
  t=((p[1]*c-ax)*(bx-ax)+(p[0]-ay)*(by-ay))/(((bx-ax)*(bx-ax)+(by-ay)*(by-ay))||1e-12);t=Math.max(0,Math.min(1,t));
  q=[ay+t*(by-ay),(ax+t*(bx-ax))/c];d=dist(p,q);if(d<best){best=d;bi=i;}}return [best,bi];}
function left(i){var s=0;for(var j=i+1;j<LINE.length-1;j++)s+=dist(LINE[j],LINE[j+1]);return s;}
function loc(){var g=document.getElementById('gps'),b=document.getElementById('locbtn');
 if(wid!=null){navigator.geolocation.clearWatch(wid);wid=null;b.className='locbtn';g.className='gps';if(me){map.removeLayer(me);map.removeLayer(acc);me=null;}return;}
 if(!navigator.geolocation){g.className='gps off';g.textContent='このスマホでは現在地が使えません。';return;}
 g.className='gps wait';g.textContent='現在地を探しています…（はじめは少し時間がかかります）';b.className='locbtn on';var first=true;
 wid=navigator.geolocation.watchPosition(function(pos){var p=[pos.coords.latitude,pos.coords.longitude],a=pos.coords.accuracy;
  if(!me){me=L.circleMarker(p,{radius:8,color:'#fff',weight:3,fillColor:'#2d6fa3',fillOpacity:1}).addTo(map);acc=L.circle(p,{radius:a,color:'#2d6fa3',weight:1,fillOpacity:.12}).addTo(map);}
  else{me.setLatLng(p);acc.setLatLng(p).setRadius(a);}
  var n=near(p),lim=Math.max(40,a);
  if(n[0]>3000){g.className='gps wait';g.textContent='いまはコースから遠い所にいます（約'+(n[0]/1000).toFixed(1)+'km）。山に着いたら、もう一度見てください。';}
  else if(n[0]>lim){g.className='gps off';g.textContent='赤い線から約'+Math.round(n[0])+'m離れています。来た道を戻って、赤い線の上に戻りましょう。';}
  else{g.className='gps ok';g.textContent='コースの上にいます。山頂まで、道のりであと約'+(Math.round(left(n[1])/10)*10)+'m。';}
  if(first&&n[0]<=3000){map.setView(p,16);first=false;}
 },function(e){g.className='gps off';g.textContent=e.code===1?'現在地の使用が許可されていません。スマホの設定で、ブラウザの位置情報をオンにしてください。':'現在地が分かりませんでした。空が見える所で、もう一度押してください。';},{enableHighAccuracy:true,maximumAge:5000,timeout:30000});}
window.addEventListener('load',function(){map=L.map('map',{scrollWheelZoom:false});
 L.tileLayer('https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png',{maxZoom:17,attribution:'<a href="https://maps.gsi.go.jp/development/ichiran.html">地理院タイル</a>'}).addTo(map);show(0);setTimeout(function(){map.invalidateSize();show(0);},400);savedState();});
"""

def links(rows):
    """外部へのリンクのボタン（地図・時刻表）。rows は (アイコン, 文, URL)"""
    if not rows:
        return ''
    return '<div class="lk">%s</div>' % ''.join(
        '<a href="%s" target="_blank" rel="noopener">%s %s</a>' % (url, ic(icon), label) for icon, label, url in rows)


def details(rows):
    return ''.join('<details><summary>%s</summary><p>%s</p></details>' % row for row in rows)


def section_heading(plan, key, icon, anchor=None):
    return (f'<h2 id="{anchor or key}">{ic(icon)} {plan[key + "_heading"]}</h2>'
            f'<p class="point">{plan[key + "_point"]}</p>')


def overview(plan):
    icons = {'walk': 'footprints', 'leave': 'mountain-hut', 'ride': 'bus',
             'turn': 'triangle-alert', 'last': 'triangle-alert', 'gear': 'backpack',
             'winter': 'triangle-alert'}
    stats = []
    for kind, label, value, note in plan['summary']:
        style = 'caution' if kind in ('turn', 'last', 'winter') else kind
        if not re.search(r'\d', value):
            style += ' txt'  # 数字の無い値（持ち物など）は小さめの字
        extra = f'<small>{escape(note)}</small>' if note else ''
        stats.append(f'<div class="stat {style}"><span class="label">{ic(icons[kind])} {escape(label)}</span>'
                     f'<strong>{escape(value)}</strong>{extra}</div>')
    jumps = (('schedule', 'clock', 'スケジュール'), ('map-section', 'map', '地図'),
             ('packing', 'backpack', '持ち物'), ('trouble', 'triangle-alert', '困ったとき'),
             ('access', 'route', '行き方'))
    toc = ''.join(f'<a href="#{anchor}">{ic(icon)} {label}</a>' for anchor, icon, label in jumps)
    return ('<section class="card overview" aria-label="これだけ見ればOK">'
            '<p class="overview-title">これだけ見ればOK</p><div class="stats">'
            + ''.join(stats) + '</div></section><nav class="jumps" aria-label="目次">' + toc + '</nav>')


def trip_flow(plan):
    items = ''.join(f'<li>{ic(icon)}<span>{escape(label)}</span></li>' for icon, label in plan['flow'])
    return f'<ol class="flow" aria-label="1泊2日の流れ">{items}</ol>'


def supplementary_links(rows, label):
    if not rows:
        return ''
    return f'<details class="supplement"><summary>{label}</summary>{links(rows)}</details>'


def packing(plan):
    winter_label = plan.get('bring_winter_label', '冬だけ')
    groups = {'必ず': [], 'あると安心': [], winter_label: []}
    for icon, label, note in plan['bring'] + ([plan['bring_winter']] if 'bring_winter' in plan else []):
        group = '必ず'
        if icon == 'snowflake':
            group = winter_label
        elif icon in plan['bring_optional']:
            group = 'あると安心'
        warning = group == winter_label or icon == 'bell'
        style = ' class="caution"' if warning else ''
        extra = f'<small>{note}</small>' if note else ''
        alert = ic('triangle-alert') + ' ' if warning else ''
        groups[group].append(f'<li{style}><span class="gear-icon">{ic(icon)}</span>'
                             f'<span><b>{alert}{label}</b>{extra}</span></li>')
    return ''.join(
        f'<h3>{label}</h3><ul class="bring">{"".join(items)}</ul>'
        for label, items in groups.items() if items)


def access_rows(plan):
    rows = []
    if len(plan['access']) != len(plan['access_icons']):
        raise ValueError('行き方の各行にアイコンを指定してください')
    for (label, description), icon in zip(plan['access'], plan['access_icons']):
        # 時刻・運賃を装飾するのは本文だけ。リンクの属性値はそのまま残す。
        parts = re.split(r'(<[^>]+>)', description)
        for index, part in enumerate(parts):
            if index % 2 == 0:
                parts[index] = access_text(part)
        warning = '最終' in description or '終電' in label
        style = ' class="caution"' if warning else ''
        alert = ic('triangle-alert') + ' ' if warning else ''
        rows.append(f'<div class="access-row"><dt{style}>{ic(icon)} {alert}{label}</dt>'
                    f'<dd>{"".join(parts)}</dd></div>')
    return '<dl class="access-list">' + ''.join(rows) + '</dl>'


def access_text(text):
    result = []
    amount = r'\d[\d,]*円'
    fare = rf'(?P<price>（?(?:特急料金を含め|大人片道|小人片道|どちらも|いずれも|合計|片道)?{amount}.*)'
    for sentence in re.split(r'(?<=。)', text):
        match = re.search(fare, sentence)
        if match:
            # 運賃の区分や条件も同じ行に置く（大人・小人、片道・往復など）。
            price = re.sub(amount, r'<b>\g<0></b>', match['price'])
            sentence = re.sub(fare, lambda _: f'<span class="fare">{price}</span>', sentence)
            sentence = f'<span class="access-segment">{sentence}</span>'
        result.append(re.sub(r'\d{1,2}:\d{2}', r'<strong class="access-time">\g<0></strong>', sentence))
    return ''.join(result)


def home_guide(trip):
    """保存した地図を山ですぐ開けるように、記事をホーム画面に追加してもらう案内（ページからは追加できないので手順を出す）"""
    return ('<details class="a2hs"><summary>%s ホーム画面に追加する（山ですぐ開けるように）</summary><ol>'
            '<li>先に上の「%s」を押し、「保存しました」と出るのを待ちます。</li>'
            '<li>インスタなどのアプリの中で開いているときは、メニュー（「…」など）から「ブラウザで開く」を選び、Safari か Chrome で開き直します。</li>'
            '<li><b>iPhone</b>：Safari の共有のマーク（四角から上向きの矢印）を押し、「ホーム画面に追加」→「追加」。<br>'
            '<b>Android</b>：Chrome の右上の「︙」から「ホーム画面に追加」。</li>'
            '<li>山では、ホーム画面の「%sの地図」を押して開きます。電波が無くても、記事と地図と現在地が見られます（写真は出ません）。</li>'
            '</ol><p>旅行が終わったら、アイコンを長押しして消せます。</p></details>'
            % (ic('smartphone'), trip['plan']['save_label'], trip['mountain']))


def page(trip, line, trips):
    plan = trip["plan"]
    body = []
    body.append(SITE_HEADER + '<main class="wrap plan">')
    body.append(photo(plan, plan['hero_photo'], 'hph'))
    shown = ' '.join(value for _, _, value, _ in plan['summary'])
    labels = {label for _, label, _, _ in plan['summary']} | {'歩く時間'}
    chips = ''.join('<div class="chip">%s<b>%s</b></div>' % row for row in plan['chips']
                    if row[0] not in labels and not any(t in shown for t in re.findall(r'\d{1,2}:\d{2}', row[1])))
    body.append('<section class="hero"><span class="kicker">%s</span>'
                '<h1>%s</h1><p class="lead">%s</p>'
                '<div class="chips">%s</div></section>'
                % (plan['kicker'], plan['heading'], plan['lead'], chips))

    body.append(overview(plan))
    body.append(section_heading(plan, 'trip', 'mountain') + trip_flow(plan) + '<div class="trip">')
    for photos, day_label, heading, intro in plan['trip_cards']:
        picture = photo(plan, photos) if isinstance(photos, str) else carousel(plan, photos)
        body.append('<div class="tc">%s<div class="tt"><span>%s</span><b>%s</b><p>%s</p></div></div>'
                    % (picture, day_label, heading, intro))
    body.append('</div>')
    day1_label, day2_label = (card[1] for card in plan['trip_cards'])
    turn = next((value for kind, _, value, _ in plan['summary'] if kind == 'turn'), None)
    body.append(section_heading(plan, 'schedule', 'clock', 'schedule') + '<p class="sub">%s</p>'
                '<div class="daytab"><button class="on" onclick="day(0)">%s</button><button onclick="day(1)">%s</button></div>'
                '<div class="card" id="d1">%s</div><div class="card" id="d2" style="display:none">%s'
                '<div class="note caution"><b>%s %s</b><p>%s</p></div>%s</div>'
                % (plan['schedule_intro'], day1_label, day2_label,
                   timeline(plan['DAY1']), timeline(plan['DAY2'], plan['schedule_highlight'], turn), ic('triangle-alert'),
                   plan['return_heading'], plan['return_note'],
                   supplementary_links(plan.get('bus_links'), '時刻表のリンク')))

    checks = []
    for icon, label, note in plan['checks']:
        required = icon in ('bell', 'notebook-pen', 'snowflake')
        marker = '<span class="check-mark">%s</span> %s' % (ic('check'), ic('triangle-alert')) if required else ic(icon)
        style = ' class="caution"' if required else ''
        checks.append(f'<li{style}><b>{marker} {label}</b><p>{note}</p></li>')
    body.append(section_heading(plan, 'check', 'clipboard-list') + '<p class="sub">%s</p><ul class="chk">%s</ul>'
                % (plan['check_intro'], ''.join(checks)))

    body.append(section_heading(plan, 'map', 'map', 'map-section') + '<p class="sub">%s</p>'
                '<div class="maptab"><button class="on" onclick="show(0)">%s</button><button onclick="show(1)">%s</button></div>'
                '<p id="gps" class="gps"></p>'
                '<div class="mapwrap"><div id="map"></div><button id="locbtn" class="locbtn" onclick="loc()">%s 現在地</button></div>'
                '<p class="attr">%s</p>%s'
                '<div class="save"><b>%s %s</b><p>%s</p>'
                '<button id="savebtn" onclick="saveMap()">%s</button><div class="bar" id="bar"><i></i></div><div class="st" id="savest"></div>%s</div>'
                % (plan['map_intro'], *plan['map_tabs'], ic('map-pin'),
                   plan['map_credit'], supplementary_links(plan.get('map_links'), '地図のリンク'),
                   ic('smartphone'), plan['save_heading'], plan['save_intro'], plan['save_label'],
                   home_guide(trip)))
    body.append(section_heading(plan, 'steps', 'footprints') + '<p class="sub">%s</p><div class="card">%s</div>'
                % (plan['steps_intro'], steps(plan['STEPS'], plan['steps_note'])))
    first, *other_trouble = plan['trouble']
    question, answer = first
    body.append(section_heading(plan, 'trouble', 'triangle-alert', 'trouble')
                + '<div class="faq trouble">'
                + f'<details class="caution" open><summary>{ic("triangle-alert")} {question}</summary><p>{answer}</p></details>'
                + details(other_trouble) + '</div>')

    seasons = plan['SEA']
    tabs = ''.join('<button%s onclick="sea(%d)">%s %s</button>' %
                   (' class="on"' if k == 0 else '', k, ic(x[1]), x[2].split('（')[0])
                   for k, x in enumerate(seasons))
    panes = ''.join('<div class="sp" id="sp%d"%s>%s<b>%s</b><p>%s</p><p class="foot%s">%s %s</p></div>' %
                    (k, '' if k == 0 else ' style="display:none"',
                     photo(plan, x[5], 'ph sph') if len(x) > 5 else '', x[2], x[3],
                     ' caution' if x[0] == 'winter' else '', ic('triangle-alert' if x[0] == 'winter' else 'footprints'), x[4])
                    for k, x in enumerate(seasons))
    body.append(section_heading(plan, 'season', 'calendar') + '<p class="sub">%s</p><div class="seatab">%s</div><div class="card">%s</div>'
                % (plan['season_intro'], tabs, panes))

    body.append(section_heading(plan, 'bring', 'backpack', 'packing') + '<p class="sub">%s</p>%s'
                % (plan['bring_intro'], packing(plan)))
    body.append(inns(trip))
    body.append(section_heading(plan, 'access', 'route', 'access') + '<div class="card">%s'
                '<p class="attr">%s</p>%s<a class="btn g" href="%s">%s</a></div>'
                % (access_rows(plan), plan['access_note'], supplementary_links(plan.get('bus_links'), '時刻表のリンク'),
                   plan['mountain_url'], plan['mountain_link']))
    body.append(section_heading(plan, 'faq', 'message-circle') + '<div class="faq">%s</div>'
                % details(plan['faq']))
    body.append('<h2 id="other-plans">%s ほかの温泉地のプラン</h2><p class="point">温泉地と山を見比べる。</p>' % ic('map-pin')
                + cards(t for t in trips if t != trip)
                + f'<p class="lk"><a href="{BASE}">温泉旅行のついでにゆる登山の一覧へ</a></p></main>')

    script = (JS.replace('%CACHE_NAME%', repr('ym-onsen-trip-' + trip['slug'] + '-v1'))
              .replace('%WIDE_BOX%', ','.join(map(str, plan['wide_box'])))
              .replace('%LINE%', json.dumps(line))
              .replace('%PINS%', pin_js(plan['PINS']))
              .replace('%WIDE%', pin_js(plan['WIDE'])))
    scripts = ('<script src="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js"></script>'
               f'<script>{script}</script><script defer src="/assets/js/onsen-inns.js"></script>')
    return document(trip['title'], trip['description'], trip['url'], trip['slug'],
                    ''.join(body), plan['faq'], trip=trip, scripts=scripts)


SITE_HEADER = """<header class="ym-site-header" style="background:#3a4f28;padding:12px 16px;margin:0"><div style="max-width:760px;margin:0 auto;display:flex;align-items:center;gap:8px"><a href="/" style="display:flex;align-items:center;gap:6px;text-decoration:none;min-width:0;margin-right:auto"><svg width="24" height="24" viewBox="0 0 36 36" style="flex-shrink:0" aria-hidden="true"><polygon points="18,4 34,30 2,30" fill="#405830"/><polygon points="18,10 30,30 6,30" fill="#789858"/><polygon points="10,30 17,17 24,30" fill="#2c4020"/></svg><span style="color:#fff;font-size:20px;font-weight:700;font-family:Georgia,serif;line-height:1">Yamatch</span></a><a href="/" style="background:rgba(255,255,255,0.15);border:1px solid rgba(255,255,255,0.3);color:#fff;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:600;line-height:1.2;text-decoration:none;white-space:nowrap">山を検索する</a><a href="/articles/" style="background:rgba(255,255,255,0.15);border:1px solid rgba(255,255,255,0.3);color:#fff;border-radius:8px;padding:6px 10px;font-size:12px;font-weight:600;line-height:1.2;text-decoration:none;white-space:nowrap">記事一覧へ</a></div></header>"""

TRACKING = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-TMTVVTEEGF"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());gtag('config','G-TMTVVTEEGF');</script>
<script defer src="/assets/js/ym-track.js?v=20261103b"></script>"""

FOOTER = """<footer>
  <p>Yamatch（やまっち） — 出発地から登る山を探せる登山サーチ</p>
  <p style="margin-top:6px"><a href="/" style="color:#7a9a7a">← トップページに戻る</a></p>
  <p style="margin-top:6px"><a href="/terms/" style="color:#7a9a7a">利用規約</a> | <a href="/privacy/" style="color:#7a9a7a">プライバシーポリシー</a> | <a href="/listing/" style="color:#7a9a7a">お店の掲載</a></p>
</footer>
<script src="/assets/js/to-top.js?v=20261025a" defer></script>
<script src="/assets/js/share-btn.js?v=20261116" defer></script>"""

SITE = 'https://tozan-navi.com'
BASE = '/articles/onsen-yuru-tozan/'
OGP = '/images/ogp/onsen-yuru-tozan/'
DAY = '2026-12-10'
HUB_NAME = '温泉旅行のついでにゆる登山'
HUB_TITLE = HUB_NAME + '【関東】初心者向け1泊2日の5プラン｜朝ゆっくり・地図つき｜Yamatch'
HUB_DESCRIPTION = ('関東の温泉旅行のついでに、翌朝ゆっくり出て山を歩く初心者向けの1泊2日プランを5つ紹介。'
                   '伊香保・箱根仙石原・長瀞・筑波山・湯河原を、歩く時間や新宿からのアクセス、冬の滑り止めで比較できます。'
                   '電波が無くても使える地図と持ち物つき。')
# モデルコースで下りに使う乗り物。榛名富士ロープウェイは掃部ヶ岳とは別ルート。
PLACES = (
    ('haruna', 'ikaho-harunasan', '伊香保温泉', '榛名山', 36.4985, 138.9183, 2, ''),
    ('hakone', 'sengokuhara-kintoki', '仙石原温泉', '金時山', 35.2615, 139.0120, 3, ''),
    ('nagatoro', 'nagatoro-hodosan', '長瀞温泉', '宝登山', 36.0952, 139.1123, 2, 'ロープウェイ'),
    ('tsukuba', 'tsukuba-onsen', '筑波山温泉', '筑波山', 36.2135, 140.1013, 2, 'ケーブルカー'),
    ('yugawara', 'yugawara-makuyama', '湯河原温泉', '幕山', 35.14591604, 139.07462813, 2, ''),
)
AFF_ID = '57384242.53497bb8.57384243.366083eb'


def trip_data():
    mountains = {m['id']: m for m in json.loads((ROOT / 'data/mountains.json').read_text())}
    for key, slug, onsen, mountain, lat, lng, radius, lift in PLACES:
        plan = importlib.import_module('onsen_trip_plans.' + key).PLAN
        mid = Path(plan['mountain_url']).name
        winter = tuple(mountains[mid]['gearCalendar'][i] for i in (11, 0, 1))
        assert all(gear in ('no_crampons', 'light_crampons') for gear in winter), mid
        months = [month for month, gear in zip((12, 1, 2), winter) if gear == 'light_crampons']
        gear_text = ('12〜2月は必要' if len(months) == 3 else
                     '・'.join(map(str, months)) + '月は必要' if months else '通常は不要')
        walk = re.search(r'(\d+時間(?:\d+分)?|\d+分)', plan['chips'][0][1])[0]
        walk_label = '約' + walk
        if key == 'nagatoro':
            walk_label = '登り約' + walk + '（駐車場から）'
        elif key == 'yugawara':
            walk_label = walk + '（山道のみ）'
        # 筑波山だけ新宿の所要時間がチップにないため、access の発着時刻の差を表示。
        access = next((value for label, value in plan['chips'] if label.startswith('新宿から')), None)
        if access is None:
            times = []
            for _, row in plan['access'][:2]:
                start, end = re.search(r'新宿(\d+:\d+).*?筑波山神社入口(\d+:\d+)', row).groups()
                h1, m1 = map(int, start.split(':'))
                h2, m2 = map(int, end.split(':'))
                times.append((h2 - h1) * 60 + m2 - m1)
            access = '〜'.join(f'{t // 60}時間{t % 60}分' for t in times)
        elif key == 'yugawara':
            access += '（湯河原駅まで）'

        area = '箱根・' + onsen if key == 'hakone' else onsen
        duration = ('登り約' if key == 'nagatoro' else '歩く約') + walk
        title = f'{area}に泊まって{mountain}へ｜初心者のゆる登山 1泊2日モデルコース（{duration}）｜Yamatch'
        walking = {
            'nagatoro': f'駐車場からの登りは約{walk}。運行日はロープウェイで下ります。',
            'tsukuba': f'歩くのは約{walk}。下りは運行日のケーブルカーで。',
            'yugawara': f'湯河原駅から幕山公園へはバスで、山道を歩くのは約{walk}。',
        }.get(key, f'歩くのは約{walk}。')
        winter_note = {
            'haruna': '1月〜3月20日ごろは滑り止めが必要です。',
            'hakone': '12〜3月は滑り止めが必要です。',
        }.get(key, '')
        transit = '電車の時刻と帰りの終電' if key == 'nagatoro' else 'バスの時刻と帰りの最終便'
        description = (f'{area}に1泊し、2日目は朝ごはんのあと{mountain}へ。{walking}'
                       f'新宿からの行き方、{transit}、電波が無くても使える地図、持ち物まで、'
                       f'登山がはじめての人向けにまとめました。{winter_note}')
        yield dict(plan=plan, slug=slug, url=BASE + slug + '/', mid=mid, onsen=onsen,
                   name=area + '×' + mountain, mountain=mountain, walk=walk_label, access=access,
                   gear=gear_text, lift=lift, lat=lat, lng=lng, radius=radius, title=title,
                   description=description)


def plain(value):
    return unescape(re.sub(r'<[^>]+>', '', re.sub(r'<br\s*/?>', ' ', value, flags=re.I))).strip()


def schema(kind, **fields):
    return {'@context': 'https://schema.org', '@type': kind, **fields}


def document(title, description, url, slug, body, faq, *, trip=None, trips=(), scripts=''):
    image = SITE + OGP + slug + '.jpg'
    canonical = SITE + url
    headline = title.removesuffix('｜Yamatch')
    crumbs = [('ホーム', '/'), ('記事一覧', '/articles/'), (HUB_NAME, BASE)]
    if trip:
        crumbs.append((trip['name'], url))
        article = schema('Article', headline=headline, description=description, url=canonical, image=image,
                         datePublished=DAY, dateModified=DAY,
                         author={'@type': 'Person', 'name': 'Yamatch編集部'},
                         publisher={'@type': 'Organization', 'name': 'Yamatch', 'url': SITE})
    else:
        article = schema('CollectionPage', name=headline, description=description, url=canonical, image=image,
                         mainEntity={'@type': 'ItemList', 'itemListElement': [
                             {'@type': 'ListItem', 'position': i, 'name': t['name'], 'url': SITE + t['url']}
                             for i, t in enumerate(trips, 1)]})
    breadcrumb = schema('BreadcrumbList', itemListElement=[
        {'@type': 'ListItem', 'position': i, 'name': name, 'item': SITE + href}
        for i, (name, href) in enumerate(crumbs, 1)])
    faq_schema = schema('FAQPage', mainEntity=[
        {'@type': 'Question', 'name': plain(q), 'acceptedAnswer': {'@type': 'Answer', 'text': plain(a)}}
        for q, a in faq])
    ld = '\n'.join('<script type="application/ld+json">' +
                   json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c') +
                   '</script>' for data in (article, breadcrumb, faq_schema))
    modified = f'<meta property="article:modified_time" content="{DAY}">\n' if trip else ''
    if trip:
        # ホーム画面に追加したときのアイコンと名前（アプリとして開く設定は入れない＝Safari に保存した地図をそのまま使うため）
        modified += (f'<link rel="apple-touch-icon" href="{ICON_DIR}{slug}.png">\n'
                     f'<meta name="apple-mobile-web-app-title" content="{escape(trip["mountain"])}の地図">\n')
    leaflet = ('<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css">\n'
               if trip else '')
    return f'''<!DOCTYPE html>
<!-- generated: scripts/gen_onsen_trip.py -->
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{TRACKING}
<title>{escape(title)}</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{canonical}">
<link rel="icon" href="/favicon.ico">
<meta property="og:title" content="{escape(title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:type" content="{'article' if trip else 'website'}">
<meta property="og:url" content="{canonical}">
<meta property="og:site_name" content="Yamatch">
<meta property="og:image" content="{image}">
<meta name="twitter:card" content="summary_large_image">
{modified}{ld}
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Kaku+Gothic+New:wght@400;700&family=Noto+Serif+JP:wght@700&family=Outfit:wght@700&display=swap">
{leaflet}<style>{CSS}{PLAN_CSS if trip else ''}</style>
</head>
<body>{body}
{FOOTER}
{scripts}
</body></html>
'''


def inns(trip):
    plan = trip['plan']
    # 楽天トラベルのキーワード検索は Shift_JIS のクエリを受け付ける。
    keyword = quote(trip['onsen'], encoding='shift_jis')
    target = quote('https://kw.travel.rakuten.co.jp/keyword/Search.do?f_query=' + keyword, safe='')
    href = escape(f'https://hb.afl.rakuten.co.jp/hgc/{AFF_ID}/?pc={target}&m={target}')
    return (section_heading(plan, 'inn', 'mountain-hut') + f'<p class="sub">{plan["inn_intro"]}</p><div class="card">'
            f'<div id="onsen-inns" data-lat="{trip["lat"]}" data-lng="{trip["lng"]}" '
            f'data-radius="{trip["radius"]}" hidden></div>'
            f'<a class="btn" href="{href}" target="_blank" rel="sponsored noopener">{plan["inn_link"]}</a>'
            '<p class="st-credit" id="st-credit" hidden><a href="https://developers.rakuten.com/" '
            'target="_blank" rel="noopener">Supported by Rakuten Developers</a></p></div>')


def cards(trips, *, comparison=False):
    items = []
    for trip in trips:
        plan = trip['plan']
        src = plan['PH'][plan['hero_photo']][0]
        extra = f'<p>新宿から {trip["access"]}<br>滑り止め {trip["gear"]}</p>' if comparison else ''
        items.append(f'<article class="card"><a href="{trip["url"]}" tabindex="-1" aria-hidden="true">'
                     f'<img src="{escape(src)}" alt="" loading="lazy"></a>'
                     f'<h3><a href="{trip["url"]}">{escape(trip["name"])}</a></h3>'
                     f'<p>歩く時間 {trip["walk"]}</p>{extra}'
                     f'<details class="attr"><summary>写真の出典</summary>{credit(plan["PH"][plan["hero_photo"]])}</details>'
                     '</article>')
    return '<div class="trip-links">' + ''.join(items) + '</div>'


def hub(trips):
    faq = [
        ('登山をしたことがなくても行ける？',
         'はじめての人向けに、山に入る場所、歩く道、引き返す時刻まで各プランに載せています。'
         '宝登山は運行日にロープウェイで下りられます。筑波山は御幸ヶ原まで歩き、運行日のケーブルカーで下りることもできます。'),
        ('何を持っていけばいい？',
         '小さなリュック、雨具、脱ぎ着できる上着、飲み物を用意します。靴は各プランの持ち物を確認してください。'
         '山に入る前にスマホに地図を保存しておくと、電波が無いところでも地図を開けます。'),
        ('冬でも行ける？',
         '榛名山は1月〜3月20日ごろ、金時山は12〜3月に靴に付ける滑り止めが必要です。'
         '出かける前に雪や凍り具合を確かめます。ロープウェイやケーブルカーを使う日は、運行日も確認してください。'),
    ]
    rows = ''.join(
        f'<tr><th scope="row"><a href="{t["url"]}">{t["name"]}</a></th><td>{t["walk"]}</td>'
        f'<td>{t["access"]}</td><td>{t["lift"] + "（運行日）" if t["lift"] else "なし"}</td><td>{t["gear"]}</td></tr>'
        for t in trips)
    plan = trips[0]['plan']
    body = (
        SITE_HEADER + '<main class="wrap">' + photo(plan, plan['hero_photo'], 'hph')
        + f'<section class="hero"><h1>{HUB_NAME}【関東】</h1>'
        '<p class="lead">ふだん登山をしない人も、関東の温泉旅行のついでに山を歩いてみませんか。'
        '1日目は温泉地で観光して1泊。2日目は朝ごはんを食べて、10時ごろを目安にゆっくり出発し、'
        '山を2〜3時間ほど歩く旅です。宝登山は運行日にロープウェイで下りる短めのプラン。'
        '湯河原はお昼のバスで山へ向かいます。</p></section>'
        '<h2>温泉地と山で選ぶ5プラン</h2>' + cards(trips, comparison=True)
        + '<h2>選び方</h2><div class="card compare"><table><thead><tr>'
        '<th scope="col">プラン</th><th scope="col">歩く時間</th><th scope="col">新宿から</th>'
        '<th scope="col">下りの乗り物</th><th scope="col">12〜2月の滑り止め</th>'
        f'</tr></thead><tbody>{rows}</tbody></table></div>'
        '<p class="sub">榛名富士ロープウェイは、榛名山のプランで歩く掃部ヶ岳とは別の山に上がる乗り物です。</p>'
        f'<h2>よくある質問</h2><div class="faq">{details(faq)}</div></main>')
    return document(HUB_TITLE, HUB_DESCRIPTION, BASE, 'index', body, faq, trips=trips)


ICON_DIR = '/images/articles/onsen-yuru-tozan/icons/'
ICON_COLOR = {'harunasan': '#4e6535', 'kintoki': '#8a3b2b', 'hodosan': '#b07010', 'tsukuba': '#2d6fa3', 'makuyama': '#a8434f'}


def home_icon(trip):
    """ホーム画面のアイコン（180px）。サイトのロゴ・山ごとの色・山名・山の形・温泉のマーク。字体が無い環境では今の画像を残す"""
    import unicodedata
    dest = ROOT / ICON_DIR.strip('/') / (trip['slug'] + '.png')
    font = ROOT / '.claude/fonts/ZenKakuGothicNew-Black.ttf'
    sysdir = Path('/System/Library/Fonts')
    hira = [sysdir / n for n in (sysdir.iterdir() if sysdir.exists() else [])
            if unicodedata.normalize('NFC', n.name) == 'ヒラギノ角ゴシック W6.ttc']
    if not font.exists() or not hira:
        return
    georgia = Path('/System/Library/Fonts/Supplemental/Georgia Bold.ttf')
    if not georgia.exists():
        return
    color, name, size = ICON_COLOR[trip['mid']], trip['mountain'], 720
    image = Image.new('RGB', (size, size), color)
    draw = ImageDraw.Draw(image)
    # 上の白い帯にサイトのロゴ（ヘッダーと同じ三角3つ＋Georgia の「Yamatch」）
    logo_font = ImageFont.truetype(str(georgia), int(size * .085))
    text_w, mark_w, gap = draw.textlength('Yamatch', font=logo_font), size * .10, size * .02
    left, top, band = (size - (mark_w + gap + text_w)) / 2, size * .065, size * .13
    draw.rounded_rectangle((left - size * .04, top, left + mark_w + gap + text_w + size * .04, top + band),
                           radius=band / 2, fill='white')
    unit, mark_top = mark_w / 36, top + (band - mark_w) / 2
    for points, fill in (([(18, 4), (34, 30), (2, 30)], '#405830'), ([(18, 10), (30, 30), (6, 30)], '#789858'),
                         ([(10, 30), (17, 17), (24, 30)], '#2c4020')):
        draw.polygon([(left + x * unit, mark_top + y * unit) for x, y in points], fill=fill)
    box = draw.textbbox((0, 0), 'Yamatch', font=logo_font)
    draw.text((left + mark_w + gap - box[0], top + (band - (box[3] - box[1])) / 2 - box[1]), 'Yamatch',
              font=logo_font, fill='#3a4f28')
    draw.polygon([(x * size, y * size) for x, y in ((0, 1), (0, .76), (.2, .64), (.31, .69), (.52, .48), (.73, .66),
                                                    (.85, .6), (1, .72), (1, 1))], fill='#ffffff')
    face = ImageFont.truetype(str(font), int(size * (.22 if len(name) == 3 else .26)))
    box = draw.textbbox((0, 0), name, font=face)
    draw.text(((size - (box[2] - box[0])) / 2 - box[0], size * .235 - box[1]), name, font=face, fill='white')
    mark = ImageFont.truetype(str(hira[0]), int(size * .24))
    box = draw.textbbox((0, 0), '♨', font=mark)
    draw.text(((size - (box[2] - box[0])) / 2 - box[0], size * .85 - (box[3] - box[1]) / 2 - box[1]), '♨',
              font=mark, fill=color)
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.resize((180, 180), Image.Resampling.LANCZOS).save(dest, optimize=True)


def ogp(trip, slug):
    plan = trip['plan']
    path = ROOT / plan['PH'][plan['hero_photo']][0].lstrip('/')
    dest = ROOT / OGP.strip('/') / (slug + '.jpg')
    dest.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        size = (1200, round(image.height * 1200 / image.width))
        image.resize(size, Image.Resampling.LANCZOS).save(dest, quality=88, optimize=True)


def write_page(url, html):
    path = ROOT / url.lstrip('/') / 'index.html'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding='utf-8')
    print(path.relative_to(ROOT))


def main():
    trips = tuple(trip_data())
    # ホーム画面用のアイコンは既存の画像を使用する。
    for trip in trips:
        route = ROOT / 'data/onsen_trip' / trip['plan']['route_file']
        line = json.loads(route.read_text(encoding='utf-8'))
        write_page(trip['url'], page(trip, line, trips))
        ogp(trip, trip['slug'])
        home_icon(trip)
    write_page(BASE, hub(trips))
    ogp(trips[0], 'index')


if __name__ == '__main__':
    main()
