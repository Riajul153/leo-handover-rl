"""Run monitor for the live testbed (stdlib only).

Serves one page that polls /api/state every second and plots the run log written by xapp/live_ran_xapp.py.

  python xapp/dashboard.py                      # follow results/testbed/live_xapp_decisions.jsonl
  python xapp/dashboard.py --replay RUN.jsonl   # step through a recorded run at 1 s per decision
Then open http://<host>:8080
"""
import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def load_rows(path):
    rows, events = [], []
    try:
        lines = Path(path).read_text().splitlines()
    except FileNotFoundError:
        return rows, events
    du = None
    for ln in lines:
        try:
            r = json.loads(ln)
        except json.JSONDecodeError:
            continue  # line still being written
        ch = r.get("channel") or {}
        if du is None:
            du = {"DU:1": 1, "DU:2": 2}.get(ch.get("serving_du")) or 1
        ra = r.get("ran_action")
        if ra and ra.get("outcome") == "complete":
            du = 3 - du
        um = r.get("ue_measured") or {}
        g = ch.get("gain_db") or {}
        pol = r.get("policy") or {}
        kpm = {"DU:1": 1, "DU:2": 2}.get((r.get("live_kpm") or {}).get("e2_node"))
        rows.append({"t": r["t"], "ho": r["action"] == "handover",
                     "sat": r.get("serving_cell", r.get("target_cell")), "du": du, "kpm": kpm,
                     "sim": um.get("sim_snr_serving_sat"), "ue": um.get("sinr_db"),
                     "g1": g.get("DU:1"), "g2": g.get("DU:2"), "ps": pol.get("p_stay")})
        if ra:
            ack = None
            if str(ra.get("xapp_reply", "")).startswith("OK"):
                ack = int(ra["xapp_reply"].split()[1]) / 1000.0
            events.append({"t": r["t"], "from": ra.get("from_sat"), "to": r.get("target_cell"),
                           "path": ra.get("path", ""), "ack_ms": ack, "secs": ra.get("seconds"),
                           "outcome": ra.get("outcome"), "du": du})
    return rows, events


def load_compare(explorer_path, summary_path, summary_key, trace_meta):
    """Baselines on the same pass (simulator, results/explorer/data.json) + their test-set means (summary.json)."""
    try:
        d = json.loads(Path(explorer_path).read_text())
    except FileNotFoundError:
        return {"available": False}
    test = {}
    try:
        test = {r["policy"]: r for r in json.loads(Path(summary_path).read_text())[summary_key]["table"]}
    except (FileNotFoundError, KeyError):
        pass
    meta = {}
    try:
        meta = json.loads(Path(trace_meta).read_text())
    except FileNotFoundError:
        pass
    methods = []
    for p in d["policies"]:
        name = p["name"]
        rl, oracle = name.startswith("RL"), name.startswith("Optimum")
        short = name.split("·")[-1].strip() if "·" in name else name.split("(")[0].strip()
        key = "RL (MaskablePPO, 5 seeds)" if rl else ("Optimum" if oracle else short)
        label = ("RL policy (the live xApp)" if rl else "Optimum (offline, knows the future)" if oracle
                 else name.split("·")[0].strip() + f" · {short}")
        tr = test.get(key)
        methods.append({"label": label, "rl": rl, "oracle": oracle,
                        "ho_t": [t for t, h in enumerate(p["ho"]) if h],
                        "total": p["summary"]["handovers"], "mean_mbps": p["summary"]["mean_mbps"],
                        "test": None if tr is None else {"policy": key, "ho_per_h": round(tr["ho_per_h"], 1),
                                                         "mean_mbps": round(tr["mean_mbps"], 1),
                                                         "p5_mbps": round(tr["p5_mbps"], 1)}})
    same = meta.get("start_s") == d.get("start_s") and meta.get("window") == d.get("window")
    return {"available": True, "same_pass": same, "site": d.get("site"), "window": d.get("window"),
            "cond": d.get("cond"), "T": d.get("T"), "test_key": summary_key, "methods": methods}


class State:
    def __init__(self, a):
        self.a = a
        self.t0 = time.time()

    def snapshot(self):
        path = self.a.replay or self.a.run
        rows, events = load_rows(path)
        mode = "replay" if self.a.replay else "live"
        if self.a.replay and rows:
            n = int((time.time() - self.t0) * self.a.speed) + 1
            if n > len(rows) + 15:  # loop after a short pause at the end
                self.t0 = time.time()
                n = 1
            rows = rows[:n]
            tmax = rows[-1]["t"]
            events = [e for e in events if e["t"] <= tmax]
        summ = Path(path).with_suffix(".summary.json")
        finished = (not self.a.replay) and summ.exists() and summ.stat().st_mtime >= Path(path).stat().st_mtime - 5
        age = time.time() - Path(path).stat().st_mtime if Path(path).exists() else None
        meta = {"mode": mode, "run": str(path), "policy": self.a.policy, "ho_path": events[0]["path"] if events else "",
                "finished": finished, "age_s": age, "steps": self.a.steps}
        if self.a.status and not self.a.replay:  # always-on supervisor (testbed/live_forever.sh)
            try:
                sup = json.loads(Path(self.a.status).read_text())
                sup["age_s"] = time.time() - sup.get("updated", 0)
                meta["sup"] = sup
            except (FileNotFoundError, json.JSONDecodeError):
                meta["sup"] = {"state": "absent", "age_s": None}
        return {"meta": meta, "rows": rows, "events": events}


PAGE = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>leo-handover-rl / testbed</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:14px Roboto,"Helvetica Neue",Arial,sans-serif;color:#111;background:#fff}
header{height:48px;background:#fff;color:#111;display:flex;align-items:center;padding:0 18px;gap:24px;border-bottom:1px solid #9e9e9e}
header .name{font-size:16px;font-weight:500}
header .tab{font-size:13px;text-transform:uppercase;letter-spacing:.6px;color:#111}
header .tab.on{border-bottom:2px solid #111;padding-bottom:2px}
header .status{margin-left:auto;font-size:13px;font-weight:500;color:#111}
.wrap{display:flex;min-height:calc(100vh - 48px)}
aside{width:290px;background:#fff;border-right:1px solid #9e9e9e;padding:14px 18px;flex:none}
aside h3{font-size:12px;font-weight:700;color:#111;text-transform:uppercase;letter-spacing:.6px;margin:16px 0 6px}
aside table{width:100%;border-collapse:collapse}
aside td{padding:4px 0;vertical-align:top;font-size:13px;color:#111}
aside td.k{color:#333;width:44%}
aside td.v{font-family:"Roboto Mono",Menlo,Consolas,monospace;font-size:13px;color:#000;overflow-wrap:anywhere}
main{flex:1;padding:14px;display:grid;grid-template-columns:repeat(auto-fill,minmax(540px,1fr));gap:14px;align-content:start;background:#fff}
.card{background:#fff;border:1px solid #9e9e9e;border-radius:2px;padding:10px 12px 8px}
.card.wide{grid-column:1/-1}
.title{font-family:"Roboto Mono",Menlo,Consolas,monospace;font-size:14px;font-weight:500;color:#000;display:flex;align-items:center}
.legend{margin-left:auto;font-family:Roboto,Arial,sans-serif;font-size:13px;color:#111}
.legend span{margin-left:14px;white-space:nowrap}
.legend i{display:inline-block;width:16px;height:3px;vertical-align:middle;margin-right:5px}
canvas{width:100%;height:250px;display:block;margin-top:6px}
.readout{font-family:"Roboto Mono",Menlo,Consolas,monospace;font-size:13px;color:#111;height:20px;margin-top:2px}
table.ev{width:100%;border-collapse:collapse;font-size:14px;margin-top:8px}
table.ev th{text-align:left;font-weight:700;color:#111;border-bottom:2px solid #616161;padding:6px 8px}
table.ev td{border-bottom:1px solid #bdbdbd;padding:6px 8px;font-family:"Roboto Mono",Menlo,Consolas,monospace;font-size:13px;color:#000}
table.ev tr.new td{background:#fff3c4}
.dim{color:#555}
</style></head><body>
<header><span class="name">leo-handover-rl</span><span class="tab on">Scalars</span>
<span class="status" id="status">connecting...</span></header>
<div class="wrap">
<aside>
<h3>Run</h3><table id="run"></table>
<h3>Progress</h3><table id="prog"></table>
<h3>Setup</h3><table>
<tr><td class="k">RAN</td><td class="v">OAI CU + 2 DU, nrUE (rfsim)</td></tr>
<tr><td class="k">Core</td><td class="v">Open5GS</td></tr>
<tr><td class="k">RIC</td><td class="v">FlexRIC near-RT</td></tr>
<tr><td class="k">Monitor</td><td class="v">E2SM-KPM, 1 s</td></tr>
<tr><td class="k">Control</td><td class="v">E2SM-RC style 3 / act 1</td></tr>
<tr><td class="k">Pass</td><td class="v">Starlink, Dhaka, 600 s</td></tr>
</table>
</aside>
<main>
<div class="card"><div class="title">link/snr_db<div class="legend"><span><i style="background:#0057b8"></i>serving satellite (sim)</span><span><i style="background:#d55e00"></i>UE measured SINR</span></div></div>
<canvas id="c1"></canvas><div class="readout" id="r1"></div></div>
<div class="card"><div class="title">ran/serving_cell<div class="legend"><span><i style="background:#000"></i>xApp</span><span><i style="background:#e69f00"></i>E2SM-KPM report</span></div></div>
<canvas id="c2"></canvas><div class="readout" id="r2"></div></div>
<div class="card"><div class="title">policy/p_stay<div class="legend"><span><i style="background:#7b1fa2"></i>P(stay)</span></div></div>
<canvas id="c3"></canvas><div class="readout" id="r3"></div></div>
<div class="card"><div class="title">channel/dl_gain_db<div class="legend"><span><i style="background:#007a4d"></i>DU 1</span><span><i style="background:#c2185b"></i>DU 2</span></div></div>
<canvas id="c4"></canvas><div class="readout" id="r4"></div></div>
<div class="card wide"><div class="title">events/handover</div>
<table class="ev"><thead><tr><th>t (s)</th><th>decision</th><th>E2 control</th><th>RIC ack</th><th>RAN outcome</th><th>serving cell</th></tr></thead><tbody id="ev"></tbody></table></div>
<div class="card wide" id="cmpcard" style="display:none"><div class="title">compare/handovers_same_pass<div class="legend" id="cmpleg"></div></div>
<div class="dim" style="font-size:13px;margin-top:4px" id="cmpnote"></div>
<canvas id="c5" style="height:280px"></canvas><div class="readout" id="r5"></div>
<table class="ev"><thead><tr><th>method</th><th>handovers so far</th><th>handovers, full pass</th><th>mean Mbit/s, pass</th>
<th>200 test windows: HO/h</th><th>Mbit/s</th><th>p5 Mbit/s</th></tr></thead><tbody id="cmp"></tbody></table>
<div class="dim" style="font-size:13px;margin-top:8px" id="cmpfoot"></div></div>
</main></div>
<script>
let X_MAX = 60;
let S = null, hover = null, C = null;
const CMP_COL = ['#0057b8','#d55e00','#e69f00','#007a4d','#c2185b'];
fetch('/api/compare').then(r=>r.json()).then(j=>{C=j; draw();}).catch(()=>{});
function drawCompare(R){
  if(!C||!C.available) return; document.getElementById('cmpcard').style.display='';
  const T=C.T||600, now=R.length?R[R.length-1].t:T; let k=0;
  const M=C.methods.map(m=>({...m, color:m.rl?'#000':m.oracle?'#757575':CMP_COL[k++%CMP_COL.length]}));
  const upto=(m,t)=>m.ho_t.filter(x=>x<=t).length;
  const series=M.map(m=>{const pts=[[0,0]]; let n=0; m.ho_t.forEach(t=>{if(t<=now){n++; pts.push([t,n]);}}); pts.push([now,n]);
    return {color:m.color, width:m.rl?3.5:2, dash:m.oracle?[6,4]:null, step:true, pts};});
  const ymax=Math.max(...M.map(m=>m.total))+2;
  chart('c5', series, {y:[0,ymax], yticks:nice(0,ymax,4), xmax:T, events:false, now:R.length?now:null});
  document.getElementById('cmpleg').innerHTML=M.map(m=>`<span><i style="background:${m.color}"></i>${m.label.split(' · ').pop().replace(' (the live xApp)','').replace(' (offline, knows the future)','')}</span>`).join('');
  document.getElementById('cmpnote').textContent=`Cumulative handovers on the same ${T} s pass (${C.site}, window ${C.window}, ${C.cond} condition)`+
    (C.same_pass?'':'  [WARNING: comparison data is from a different pass than the live trace]')+
    '. Baselines and optimum: computed in the training simulator on this pass, not executed on the RAN. Lines grow with the live run.';
  const ht=hover!=null?hover:now;
  document.getElementById('r5').textContent=`t=${ht}  `+M.map(m=>`${m.label.split(' · ').pop().split(' (')[0]}: ${upto(m,ht)}`).join('   ');
  const liveDone=S.events.filter(e=>e.outcome==='complete').length;
  document.getElementById('cmp').innerHTML=M.map(m=>`<tr${m.rl?' style="font-weight:700"':''}><td><i style="display:inline-block;width:14px;height:3px;background:${m.color};vertical-align:middle;margin-right:6px"></i>${m.label}</td>`+
    `<td>${upto(m,now)}${m.rl&&R.length?` <span class="dim">(live testbed: ${liveDone})</span>`:''}</td><td>${m.total}</td><td>${fmt(m.mean_mbps)}</td>`+
    `<td>${m.test?fmt(m.test.ho_per_h):'-'}</td><td>${m.test?fmt(m.test.mean_mbps):'-'}</td><td>${m.test?fmt(m.test.p5_mbps):'-'}</td></tr>`).join('');
  document.getElementById('cmpfoot').innerHTML='Read handovers together with throughput: a method can make fewer handovers only by staying on satellites that are fading '+
    '(max remaining time: fewest handovers, lowest throughput). Test-set columns: mean over 200 Dhaka test windows ('+C.test_key+'); RL row there = 5 seeds.';
}
function nice(lo, hi, n){const span=hi-lo||1, step0=span/n, p=Math.pow(10,Math.floor(Math.log10(step0)));
  const step=[1,2,2.5,5,10].map(m=>m*p).find(s=>s>=step0); const out=[];
  for(let v=Math.ceil(lo/step)*step; v<=hi+1e-9; v+=step) out.push(+v.toFixed(6)); return out;}
function chart(id, series, opt){
  const c=document.getElementById(id), dpr=window.devicePixelRatio||1, W=c.clientWidth, H=c.clientHeight;
  c.width=W*dpr; c.height=H*dpr; const g=c.getContext('2d'); g.scale(dpr,dpr); g.clearRect(0,0,W,H);
  const L=46,R=12,T=8,B=26, w=W-L-R, h=H-T-B, [y0,y1]=opt.y, XM=opt.xmax||X_MAX;
  const xs=v=>L+v/XM*w, ys=v=>T+h-(v-y0)/(y1-y0)*h;
  g.font='12px Roboto,Arial,sans-serif'; g.fillStyle='#111'; g.strokeStyle='#d0d0d0'; g.lineWidth=1;
  (opt.yticks||nice(y0,y1,4)).forEach(v=>{const y=Math.round(ys(v))+.5; g.beginPath(); g.moveTo(L,y); g.lineTo(L+w,y); g.stroke();
    g.textAlign='right'; g.fillText(opt.ylab?opt.ylab(v):v, L-7, y+4);});
  const xs_step = nice(0, XM, 6)[1] || 10;
  for(let v=0; v<=XM; v+=xs_step){const x=Math.round(xs(v))+.5; g.beginPath(); g.moveTo(x,T); g.lineTo(x,T+h); g.stroke();
    g.textAlign='center'; g.fillText(v, x, T+h+17);}
  g.strokeStyle='#757575'; g.setLineDash([3,3]);
  (S&&opt.events!==false?S.events:[]).forEach(e=>{const x=Math.round(xs(e.t))+.5; g.beginPath(); g.moveTo(x,T); g.lineTo(x,T+h); g.stroke();});
  g.setLineDash([]);
  series.forEach(s=>{g.strokeStyle=s.color; g.lineWidth=s.width||2; if(s.dash) g.setLineDash(s.dash); g.beginPath(); let on=false, py=null;
    s.pts.forEach(([t,v])=>{ if(v==null){on=false; return;} const x=xs(t), y=ys(Math.max(y0,Math.min(y1,v)));
      if(!on){g.moveTo(x,y); on=true;} else { if(s.step){g.lineTo(x,py);} g.lineTo(x,y);} py=y;});
    g.stroke(); g.setLineDash([]);});
  if(opt.now!=null){const x=Math.round(xs(opt.now))+.5; g.strokeStyle='#000'; g.lineWidth=1.5; g.beginPath(); g.moveTo(x,T); g.lineTo(x,T+h); g.stroke();
    g.fillStyle='#000'; g.textAlign=opt.now>XM*0.9?'right':'left'; g.fillText(' now (live t='+opt.now+' s) ', x, T+12);}
  if(hover!=null){const x=Math.round(xs(hover))+.5; g.strokeStyle='#000'; g.lineWidth=1; g.beginPath(); g.moveTo(x,T); g.lineTo(x,T+h); g.stroke();}
  c.onmousemove=ev=>{const r=c.getBoundingClientRect(); hover=Math.max(0,Math.min(XM,Math.round((ev.clientX-r.left-L)/w*XM))); draw();};
  c.onmouseleave=()=>{hover=null; draw();};
}
function rowAt(t){ if(!S||!S.rows.length) return null; let best=S.rows[0]; for(const r of S.rows){ if(r.t<=t) best=r; else break;} return best; }
function fmt(v,d=1){return v==null?'-':(+v).toFixed(d);}
function kv(id, pairs){document.getElementById(id).innerHTML=pairs.map(([k,v])=>`<tr><td class="k">${k}</td><td class="v">${v}</td></tr>`).join('');}
function draw(){
  if(!S) return; const R=S.rows, m=S.meta;
  const tl = R.length ? R[R.length-1].t : 0; X_MAX = Math.max(60, Math.ceil((tl+1)/60)*60);
  chart('c1',[{pts:R.map(r=>[r.t,r.sim]),color:'#0057b8',width:2},{pts:R.map(r=>[r.t,r.ue]),color:'#d55e00',width:1.8}],{y:[6,20]});
  chart('c2',[{pts:R.map(r=>[r.t,r.du]),color:'#000',step:true,width:2.6},{pts:R.map(r=>[r.t,r.kpm]),color:'#e69f00',step:true,dash:[6,4],width:2.4}],
        {y:[0.5,2.5],yticks:[1,2],ylab:v=>'DU '+v});
  chart('c3',[{pts:R.map(r=>[r.t,r.ps]),color:'#7b1fa2',width:2}],{y:[0,1],yticks:[0,0.25,0.5,0.75,1]});
  chart('c4',[{pts:R.map(r=>[r.t,r.g1]),color:'#007a4d',step:true,width:1.8},{pts:R.map(r=>[r.t,r.g2]),color:'#c2185b',step:true,width:1.8}],{y:[-10,4]});
  const h=hover!=null?rowAt(hover):R[R.length-1];
  if(h){document.getElementById('r1').textContent=`t=${h.t}  sat ${h.sat}  sim=${fmt(h.sim,2)} dB  ue=${fmt(h.ue)} dB`;
    document.getElementById('r2').textContent=`t=${h.t}  xApp: DU ${h.du}  kpm: ${h.kpm?'DU '+h.kpm:'-'}`;
    document.getElementById('r3').textContent=`t=${h.t}  P(stay)=${fmt(h.ps,3)}  ${h.ho?'-> handover':''}`;
    document.getElementById('r4').textContent=`t=${h.t}  DU1 ${fmt(h.g1)} dB  DU2 ${fmt(h.g2)} dB`;}
  const last=R.length?R[R.length-1].t:null, ok=S.events.filter(e=>e.outcome==='complete').length;
  const acks=S.events.map(e=>e.ack_ms).filter(v=>v!=null), hot=S.events.map(e=>e.secs).filter(v=>v!=null);
  const sup=m.sup, supOk=sup&&sup.age_s!=null&&sup.age_s<30;
  kv('run',[['mode',m.mode+(supOk?' (always-on)':'')],['log',m.run.split('/').slice(-1)[0]],['policy',m.policy],['actions','stay | 5 candidates']]
    .concat(supOk?[['pass',sup.pass+' (x'+(1/sup.period).toFixed(1)+' speed)'],['testbed restarts',sup.restarts],
      ['testbed up',sup.testbed_up_since?Math.round((Date.now()/1000-sup.testbed_up_since)/60)+' min':'-']]:[]));
  kv('prog',[['t',last==null?'-':last+' s'],['decisions',R.length],['handovers',`${S.events.length} decided / ${ok} done`],
    ['RIC ack (mean)',acks.length?(acks.reduce((a,b)=>a+b,0)/acks.length).toFixed(2)+' ms':'-'],
    ['RRC HO (mean)',hot.length?(hot.reduce((a,b)=>a+b,0)/hot.length).toFixed(2)+' s':'-']]);
  document.getElementById('ev').innerHTML=S.events.slice().reverse().map((e,i)=>
    `<tr class="${i==0&&last!=null&&last-e.t<5?'new':''}"><td>${e.t}</td><td>${e.from} &rarr; ${e.to}</td><td>${e.path.startsWith('E2SM-RC')?'E2SM-RC handover ctrl':e.path}</td>`+
    `<td>${e.ack_ms==null?'<span class="dim">-</span>':e.ack_ms.toFixed(2)+' ms'}</td><td>${e.outcome} (${fmt(e.secs,2)} s)</td><td>DU ${e.du}</td></tr>`).join('')
    || '<tr><td colspan="6" class="dim">no handovers yet</td></tr>';
  drawCompare(R);
  const st=document.getElementById('status');
  if(m.mode==='replay') st.textContent='replay of a recorded run';
  else if(sup && !supOk) st.textContent=sup.state==='stopped'?'always-on loop stopped (systemctl --user start leo-live)':'always-on loop not running';
  else if(supOk && sup.state==='running' && m.age_s!=null && m.age_s<5) st.textContent='● live · pass '+sup.pass+' · t='+(last==null?0:last)+' s';
  else if(supOk && sup.state!=='running') st.textContent=sup.state+': '+sup.note+' (previous pass shown)';
  else if(supOk) st.textContent='starting pass '+sup.pass+'...';
  else if(m.finished) st.textContent='run finished';
  else if(m.age_s!=null && m.age_s<5) st.textContent='live';
  else st.textContent='waiting for run';
}
async function poll(){ try{ const r=await fetch('/api/state'); S=await r.json(); draw(); }catch(e){ document.getElementById('status').textContent='disconnected'; } }
window.onresize=draw; poll(); setInterval(poll,1000);
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="results/testbed/live_xapp_decisions.jsonl")
    ap.add_argument("--replay", default="", help="recorded run to replay instead of following the live log")
    ap.add_argument("--speed", type=float, default=1.0, help="replay decisions per second")
    ap.add_argument("--policy", default="policy.onnx (PPO, load, seed 0)")
    ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--status", default="", help="status.json of the always-on supervisor (testbed/live_forever.sh)")
    ap.add_argument("--compare", default="results/explorer/data.json", help="baselines on the same pass (simulator)")
    ap.add_argument("--summary", default="results/tables/summary.json", help="test-set metrics table")
    ap.add_argument("--summary_key", default="load/T1", help="condition/test set of the live policy (Dhaka, load)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    st = State(a)
    compare = json.dumps(load_compare(a.compare, a.summary, a.summary_key, "xapp/trace/meta.json")).encode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.startswith("/api/state"):
                body = json.dumps(st.snapshot()).encode()
                ctype = "application/json"
            elif self.path.startswith("/api/compare"):
                body, ctype = compare, "application/json"
            elif self.path in ("/", "/index.html"):
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    print(f"dashboard on http://{a.host}:{a.port}  ({'replay ' + a.replay if a.replay else 'following ' + a.run})",
          flush=True)
    ThreadingHTTPServer((a.host, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
