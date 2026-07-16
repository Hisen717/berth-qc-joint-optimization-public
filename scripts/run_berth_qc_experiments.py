from __future__ import annotations

import csv
import html
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from berth_qc_scheduler import (  # noqa: E402
    TerminalConfig,
    build_qc_usage_rows,
    compute_metrics,
    decode_schedule,
    entries_to_rows,
    fcfs_order,
    fixed_qc_counts,
    greedy_qc_counts,
    metrics_to_rows,
    read_calls,
    run_ga,
    save_json,
    write_csv,
)


DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"


def run_scenario(scenario: str, instance_path: Path, seed: int = 42) -> dict:
    cfg = TerminalConfig()
    calls = read_calls(instance_path)
    schedules = {}
    histories = []

    result = decode_schedule(calls, fcfs_order(calls), fixed_qc_counts(calls, 4), cfg, "FCFS_BASIC")
    schedules["FCFS_BASIC"] = result

    result = decode_schedule(calls, fcfs_order(calls), greedy_qc_counts(calls, cfg), cfg, "FCFS_QC_GREEDY")
    schedules["FCFS_QC_GREEDY"] = result

    result, history = run_ga(
        calls,
        cfg,
        "GA_NO_QC",
        optimize_qc=False,
        seed=seed,
        population_size=40,
        generations=70,
    )
    schedules["GA_NO_QC"] = result
    histories.extend({"scenario": scenario, "algorithm": "GA_NO_QC", **row} for row in history)

    result, history = run_ga(
        calls,
        cfg,
        "BA_QCGA",
        optimize_qc=True,
        seed=seed + 17,
        population_size=56,
        generations=110,
    )
    schedules["BA_QCGA"] = result
    histories.extend({"scenario": scenario, "algorithm": "BA_QCGA", **row} for row in history)

    all_entries = []
    metrics = []
    entries_by_algorithm = {}
    for algorithm, schedule in schedules.items():
        entries_by_algorithm[algorithm] = schedule.entries
        all_entries.extend(entries_to_rows(schedule.entries))
        metrics.append(compute_metrics(schedule.entries, cfg, scenario, schedule.objective, schedule.infeasible_count))

    schedule_path = OUTPUTS / f"berth_qc_schedule_{scenario}.csv"
    metrics_path = OUTPUTS / f"berth_qc_metrics_{scenario}.csv"
    qc_usage_path = OUTPUTS / f"berth_qc_usage_{scenario}.csv"
    convergence_path = OUTPUTS / f"berth_qc_convergence_{scenario}.csv"

    write_csv(schedule_path, all_entries)
    write_csv(metrics_path, metrics_to_rows(metrics))
    write_csv(qc_usage_path, build_qc_usage_rows(entries_by_algorithm, scenario, cfg))
    write_csv(convergence_path, histories)

    return {
        "scenario": scenario,
        "calls": [call.__dict__ for call in calls],
        "schedule_path": str(schedule_path),
        "metrics_path": str(metrics_path),
        "qc_usage_path": str(qc_usage_path),
        "convergence_path": str(convergence_path),
        "schedules": {algorithm: entries_to_rows(result.entries) for algorithm, result in schedules.items()},
        "metrics": metrics_to_rows(metrics),
        "convergence": histories,
    }


def color_for(index: int) -> str:
    colors = [
        "#2563eb",
        "#dc2626",
        "#059669",
        "#7c3aed",
        "#ea580c",
        "#0891b2",
        "#be123c",
        "#4f46e5",
        "#65a30d",
        "#9333ea",
        "#0f766e",
        "#b45309",
    ]
    return colors[index % len(colors)]


def svg_berth_space_time(entries: list[dict], title: str, path: Path) -> None:
    width, height = 1400, 760
    margin_left, margin_top, margin_right, margin_bottom = 110, 70, 30, 70
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom
    max_h = max(float(e["end_h"]) for e in entries) if entries else 1
    quay = 2350.0

    def x(hour: float) -> float:
        return margin_left + (hour / max_h) * plot_w

    def y(pos: float) -> float:
        return margin_top + (pos / quay) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        f'<text x="{width/2}" y="34" text-anchor="middle" font-family="Arial" font-size="24" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'<rect x="{margin_left}" y="{margin_top}" width="{plot_w}" height="{plot_h}" fill="#ffffff" stroke="#cbd5e1"/>',
    ]
    for h in range(0, int(max_h) + 1, 24):
        xx = x(h)
        parts.append(f'<line x1="{xx:.1f}" y1="{margin_top}" x2="{xx:.1f}" y2="{margin_top+plot_h}" stroke="#e2e8f0"/>')
        parts.append(f'<text x="{xx:.1f}" y="{height-34}" text-anchor="middle" font-family="Arial" font-size="12" fill="#475569">{h}h</text>')
    for pos in range(0, int(quay) + 1, 250):
        yy = y(pos)
        parts.append(f'<line x1="{margin_left}" y1="{yy:.1f}" x2="{margin_left+plot_w}" y2="{yy:.1f}" stroke="#e2e8f0"/>')
        parts.append(f'<text x="{margin_left-12}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial" font-size="12" fill="#475569">{pos}m</text>')
    for idx, entry in enumerate(entries):
        xx = x(float(entry["start_h"]))
        yy = y(float(entry["berth_start_m"]))
        ww = max(4, x(float(entry["end_h"])) - xx)
        hh = max(8, y(float(entry["berth_end_m"])) - yy)
        fill = color_for(idx)
        label = f'{entry["call_id"]} {entry["vessel_name"]} QC{entry["qc_count"]}'
        parts.append(f'<rect x="{xx:.1f}" y="{yy:.1f}" width="{ww:.1f}" height="{hh:.1f}" rx="4" fill="{fill}" opacity="0.84" stroke="#0f172a" stroke-width="0.5"/>')
        parts.append(f'<text x="{xx+6:.1f}" y="{yy+18:.1f}" font-family="Arial" font-size="12" fill="#fff">{html.escape(label[:42])}</text>')
    parts.append(f'<text x="{width/2}" y="{height-10}" text-anchor="middle" font-family="Arial" font-size="13" fill="#475569">Time from planning start (hours)</text>')
    parts.append(f'<text transform="translate(24 {height/2}) rotate(-90)" text-anchor="middle" font-family="Arial" font-size="13" fill="#475569">Quay position (m)</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def svg_qc_usage(rows: list[dict], title: str, path: Path) -> None:
    width, height = 1200, 420
    ml, mt, mr, mb = 70, 50, 30, 55
    pw, ph = width - ml - mr, height - mt - mb
    max_h = max(int(r["hour"]) for r in rows) if rows else 1
    max_q = max(28, max(int(r["qc_used"]) for r in rows) if rows else 28)

    def x(hour: int) -> float:
        return ml + (hour / max_h) * pw

    def y(qc: int) -> float:
        return mt + ph - (qc / max_q) * ph

    pts = " ".join(f'{x(int(r["hour"])):.1f},{y(int(r["qc_used"])):.1f}' for r in rows)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        f'<text x="{width/2}" y="30" text-anchor="middle" font-family="Arial" font-size="22" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#fff" stroke="#cbd5e1"/>',
        f'<line x1="{ml}" y1="{y(28):.1f}" x2="{ml+pw}" y2="{y(28):.1f}" stroke="#dc2626" stroke-dasharray="6 4"/>',
        f'<text x="{ml+8}" y="{y(28)-6:.1f}" font-family="Arial" font-size="12" fill="#dc2626">QC total = 28</text>',
        f'<polyline fill="none" stroke="#2563eb" stroke-width="3" points="{pts}"/>',
    ]
    for h in range(0, max_h + 1, 24):
        parts.append(f'<text x="{x(h):.1f}" y="{height-24}" text-anchor="middle" font-family="Arial" font-size="12" fill="#475569">{h}h</text>')
    for q in range(0, max_q + 1, 7):
        parts.append(f'<text x="{ml-8}" y="{y(q)+4:.1f}" text-anchor="end" font-family="Arial" font-size="12" fill="#475569">{q}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def svg_metric_bars(metrics: list[dict], title: str, field: str, path: Path) -> None:
    width, height = 1100, 460
    ml, mt, mr, mb = 120, 60, 30, 90
    pw, ph = width - ml - mr, height - mt - mb
    max_v = max(float(m[field]) for m in metrics) if metrics else 1
    max_v = max(max_v, 1.0)
    bar_w = pw / max(1, len(metrics)) * 0.62
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#f8fafc"/>',
        f'<text x="{width/2}" y="34" text-anchor="middle" font-family="Arial" font-size="22" font-weight="700" fill="#0f172a">{html.escape(title)}</text>',
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#fff" stroke="#cbd5e1"/>',
    ]
    for idx, metric in enumerate(metrics):
        val = float(metric[field])
        x = ml + (idx + 0.2) * (pw / len(metrics))
        h = (val / max_v) * (ph - 20)
        y = mt + ph - h
        fill = color_for(idx)
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{h:.1f}" rx="5" fill="{fill}" opacity="0.88"/>')
        parts.append(f'<text x="{x+bar_w/2:.1f}" y="{y-8:.1f}" text-anchor="middle" font-family="Arial" font-size="12" fill="#0f172a">{val:.1f}</text>')
        parts.append(f'<text transform="translate({x+bar_w/2:.1f} {height-28}) rotate(-25)" text-anchor="end" font-family="Arial" font-size="12" fill="#334155">{html.escape(metric["algorithm"])}</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts), encoding="utf-8")


def build_dashboard(data: dict, path: Path) -> None:
    json_data = json.dumps(data, ensure_ascii=False)
    content = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>洋山四期泊位-岸桥联合调度可视化</title>
  <style>
    :root {{ color-scheme: light; --ink:#0f172a; --muted:#64748b; --line:#dbe3ef; --blue:#2563eb; --bg:#f6f8fb; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif; background: var(--bg); color: var(--ink); }}
    header {{ padding: 20px 28px 14px; background: #fff; border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 2; }}
    h1 {{ margin: 0 0 8px; font-size: 24px; }}
    .sub {{ color: var(--muted); font-size: 13px; }}
    main {{ padding: 18px 28px 32px; }}
    .toolbar, .cards, .panel {{ background: #fff; border: 1px solid var(--line); border-radius: 8px; }}
    .toolbar {{ display: flex; gap: 14px; align-items: center; padding: 12px; margin-bottom: 14px; flex-wrap: wrap; }}
    select, button, input {{ border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; padding: 8px 10px; font: inherit; }}
    button {{ background: var(--blue); color: #fff; border-color: var(--blue); cursor: pointer; }}
    input[type=range] {{ width: 320px; }}
    .cards {{ display: grid; grid-template-columns: repeat(6, minmax(120px, 1fr)); gap: 1px; overflow: hidden; margin-bottom: 14px; }}
    .card {{ padding: 13px 14px; background: #fff; }}
    .label {{ color: var(--muted); font-size: 12px; }}
    .value {{ font-size: 22px; font-weight: 750; margin-top: 4px; }}
    .grid {{ display: grid; grid-template-columns: minmax(0, 1.6fr) minmax(360px, 0.9fr); gap: 14px; }}
    .panel {{ padding: 14px; min-width: 0; }}
    .panel h2 {{ margin: 0 0 12px; font-size: 16px; }}
    svg {{ width: 100%; height: auto; display: block; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th, td {{ border-bottom: 1px solid #eef2f7; padding: 7px 6px; text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; }}
    .ship-active {{ background: #eff6ff; }}
    @media (max-width: 1100px) {{ .grid {{ grid-template-columns: 1fr; }} .cards {{ grid-template-columns: repeat(2, 1fr); }} }}
  </style>
</head>
<body>
  <header>
    <h1>上海洋山四期泊位-岸桥联合调度可视化</h1>
    <div class="sub">公开服务班期构造实例 · 泊位分配 BAP + 岸桥数量分配 QCA · 非 Shipxy 历史 ATA/ATD</div>
  </header>
  <main>
    <section class="toolbar">
      <label>场景 <select id="scenario"></select></label>
      <label>算法 <select id="algorithm"></select></label>
      <button id="play">播放</button>
      <label>时间 <input id="time" type="range" min="0" max="168" value="0" step="1"></label>
      <strong id="timeLabel">0h</strong>
    </section>
    <section class="cards" id="cards"></section>
    <section class="grid">
      <div class="panel">
        <h2>泊位时空图</h2>
        <svg id="berthSvg" viewBox="0 0 1200 620" role="img"></svg>
      </div>
      <div class="panel">
        <h2>船舶作业列表</h2>
        <table>
          <thead><tr><th>船舶</th><th>ETA</th><th>作业</th><th>QC</th><th>延误</th></tr></thead>
          <tbody id="shipRows"></tbody>
        </table>
      </div>
      <div class="panel">
        <h2>岸桥占用曲线</h2>
        <svg id="qcSvg" viewBox="0 0 1200 330" role="img"></svg>
      </div>
      <div class="panel">
        <h2>算法对比</h2>
        <svg id="barSvg" viewBox="0 0 900 330" role="img"></svg>
      </div>
    </section>
  </main>
<script>
const DATA = {json_data};
const colors = ["#2563eb","#dc2626","#059669","#7c3aed","#ea580c","#0891b2","#be123c","#4f46e5","#65a30d","#9333ea"];
const scenarioSel = document.getElementById("scenario");
const algorithmSel = document.getElementById("algorithm");
const timeSlider = document.getElementById("time");
const timeLabel = document.getElementById("timeLabel");
const cards = document.getElementById("cards");
let timer = null;

for (const s of Object.keys(DATA.scenarios)) scenarioSel.add(new Option(s, s));
for (const a of Object.keys(DATA.scenarios[scenarioSel.value].schedules)) algorithmSel.add(new Option(a, a));

scenarioSel.onchange = () => {{
  algorithmSel.innerHTML = "";
  for (const a of Object.keys(DATA.scenarios[scenarioSel.value].schedules)) algorithmSel.add(new Option(a, a));
  render();
}};
algorithmSel.onchange = render;
timeSlider.oninput = render;
document.getElementById("play").onclick = () => {{
  if (timer) {{ clearInterval(timer); timer = null; return; }}
  timer = setInterval(() => {{
    let next = Number(timeSlider.value) + 2;
    if (next > Number(timeSlider.max)) next = 0;
    timeSlider.value = next;
    render();
  }}, 180);
}};

function esc(s) {{ return String(s ?? "").replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;","'":"&#039;"}}[m])); }}
function metric() {{
  const metrics = DATA.scenarios[scenarioSel.value].metrics;
  return metrics.find(m => m.algorithm === algorithmSel.value);
}}
function schedule() {{ return DATA.scenarios[scenarioSel.value].schedules[algorithmSel.value] || []; }}
function x(hour, maxH, left, width) {{ return left + hour / maxH * width; }}
function y(pos, quay, top, height) {{ return top + pos / quay * height; }}

function renderCards(m) {{
  const items = [
    ["总等待", `${{Number(m.total_waiting_h).toFixed(1)}} h`],
    ["总延误", `${{Number(m.total_delay_h).toFixed(1)}} h`],
    ["最大延误", `${{Number(m.max_delay_h).toFixed(1)}} h`],
    ["岸桥利用率", `${{(Number(m.qc_utilization)*100).toFixed(1)}}%`],
    ["泊位占用率", `${{(Number(m.berth_occupancy)*100).toFixed(1)}}%`],
    ["目标值", Number(m.objective_value).toFixed(0)],
  ];
  cards.innerHTML = items.map(([k,v]) => `<div class="card"><div class="label">${{k}}</div><div class="value">${{v}}</div></div>`).join("");
}}

function renderBerth(entries) {{
  const svg = document.getElementById("berthSvg");
  const t = Number(timeSlider.value);
  const maxH = Math.max(1, ...entries.map(e => Number(e.end_h)));
  timeSlider.max = Math.ceil(maxH);
  timeLabel.textContent = `${{t}}h`;
  const L=90,T=35,W=1060,H=520, quay=2350;
  let s = `<rect width="1200" height="620" fill="#ffffff"/><rect x="${{L}}" y="${{T}}" width="${{W}}" height="${{H}}" fill="#f8fafc" stroke="#cbd5e1"/>`;
  for (let h=0; h<=maxH; h+=24) s += `<line x1="${{x(h,maxH,L,W)}}" y1="${{T}}" x2="${{x(h,maxH,L,W)}}" y2="${{T+H}}" stroke="#e2e8f0"/><text x="${{x(h,maxH,L,W)}}" y="590" text-anchor="middle" font-size="12" fill="#64748b">${{h}}h</text>`;
  for (let p=0; p<=quay; p+=250) s += `<line x1="${{L}}" y1="${{y(p,quay,T,H)}}" x2="${{L+W}}" y2="${{y(p,quay,T,H)}}" stroke="#e2e8f0"/><text x="${{L-8}}" y="${{y(p,quay,T,H)+4}}" text-anchor="end" font-size="12" fill="#64748b">${{p}}</text>`;
  s += `<line x1="${{x(t,maxH,L,W)}}" y1="${{T}}" x2="${{x(t,maxH,L,W)}}" y2="${{T+H}}" stroke="#0f172a" stroke-width="2"/>`;
  entries.forEach((e,i) => {{
    const xx=x(Number(e.start_h),maxH,L,W), yy=y(Number(e.berth_start_m),quay,T,H);
    const ww=Math.max(5,x(Number(e.end_h),maxH,L,W)-xx), hh=Math.max(10,y(Number(e.berth_end_m),quay,T,H)-yy);
    const active = Number(e.start_h) <= t && t < Number(e.end_h);
    s += `<rect x="${{xx}}" y="${{yy}}" width="${{ww}}" height="${{hh}}" rx="5" fill="${{colors[i%colors.length]}}" opacity="${{active?0.95:0.58}}" stroke="${{active?'#0f172a':'#ffffff'}}" stroke-width="${{active?2:1}}"/>`;
    s += `<text x="${{xx+5}}" y="${{yy+17}}" font-size="12" fill="#fff">${{esc(e.call_id)}} QC${{e.qc_count}}</text>`;
  }});
  svg.innerHTML = s;
}}

function renderRows(entries) {{
  const t = Number(timeSlider.value);
  document.getElementById("shipRows").innerHTML = entries.map(e => {{
    const active = Number(e.start_h) <= t && t < Number(e.end_h);
    return `<tr class="${{active?'ship-active':''}}"><td>${{esc(e.vessel_name)}}</td><td>${{e.arrival_h}}h</td><td>${{e.start_h}}-${{e.end_h}}h</td><td>${{e.qc_count}}</td><td>${{Number(e.delay_h).toFixed(1)}}h</td></tr>`;
  }}).join("");
}}

function renderQc(entries) {{
  const svg = document.getElementById("qcSvg");
  const maxH = Math.max(1, ...entries.map(e => Number(e.end_h)));
  const L=55,T=25,W=1090,H=250,maxQ=28;
  let pts = [];
  for (let h=0; h<=maxH; h++) {{
    const used = entries.filter(e => Number(e.start_h)<=h && h<Number(e.end_h)).reduce((a,e)=>a+Number(e.qc_count),0);
    pts.push(`${{x(h,maxH,L,W)}},${{T+H-used/maxQ*H}}`);
  }}
  let s = `<rect width="1200" height="330" fill="#fff"/><rect x="${{L}}" y="${{T}}" width="${{W}}" height="${{H}}" fill="#f8fafc" stroke="#cbd5e1"/><polyline points="${{pts.join(' ')}}" fill="none" stroke="#2563eb" stroke-width="3"/><line x1="${{L}}" y1="${{T}}" x2="${{L+W}}" y2="${{T}}" stroke="#dc2626" stroke-dasharray="6 4"/><text x="${{L+8}}" y="${{T+18}}" font-size="12" fill="#dc2626">28 台岸桥上限</text>`;
  svg.innerHTML = s;
}}

function renderBars() {{
  const svg = document.getElementById("barSvg");
  const metrics = DATA.scenarios[scenarioSel.value].metrics;
  const field = "objective_value";
  const maxV = Math.max(1, ...metrics.map(m => Number(m[field])));
  const L=80,T=25,W=770,H=235,bw=95;
  let s = `<rect width="900" height="330" fill="#fff"/><rect x="${{L}}" y="${{T}}" width="${{W}}" height="${{H}}" fill="#f8fafc" stroke="#cbd5e1"/><text x="${{L}}" y="18" font-size="12" fill="#64748b">目标函数值，越低越好</text>`;
  metrics.forEach((m,i) => {{
    const val=Number(m[field]), h=val/maxV*(H-20), xx=L+30+i*(W/metrics.length), yy=T+H-h;
    s += `<rect x="${{xx}}" y="${{yy}}" width="${{bw}}" height="${{h}}" rx="5" fill="${{colors[i%colors.length]}}" opacity="0.85"/><text x="${{xx+bw/2}}" y="${{yy-7}}" text-anchor="middle" font-size="12">${{val.toFixed(1)}}</text><text transform="translate(${{xx+bw/2}} 305) rotate(-22)" text-anchor="end" font-size="12" fill="#475569">${{esc(m.algorithm)}}</text>`;
  }});
  svg.innerHTML = s;
}}

function render() {{
  const entries = schedule();
  const m = metric();
  renderCards(m);
  renderBerth(entries);
  renderRows(entries);
  renderQc(entries);
  renderBars();
}}
render();
</script>
</body>
</html>
"""
    path.write_text(content, encoding="utf-8")


def write_visuals(results: dict) -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    dashboard_data = {"scenarios": {}}
    for scenario, result in results.items():
        dashboard_data["scenarios"][scenario] = {
            "schedules": result["schedules"],
            "metrics": result["metrics"],
            "convergence": result["convergence"],
        }
        best_entries = result["schedules"]["BA_QCGA"]
        qc_rows = [row for row in csv_rows(Path(result["qc_usage_path"])) if row["algorithm"] == "BA_QCGA"]
        svg_berth_space_time(best_entries, f"{scenario} BA-QCGA Berth Space-Time", OUTPUTS / f"berth_space_time_{scenario}.svg")
        svg_qc_usage(qc_rows, f"{scenario} BA-QCGA Quay Crane Usage", OUTPUTS / f"qc_usage_{scenario}.svg")
        svg_metric_bars(result["metrics"], f"{scenario} Algorithm Objective Comparison", "objective_value", OUTPUTS / f"algorithm_comparison_{scenario}.svg")
    save_json(OUTPUTS / "scheduler_dashboard_data.json", dashboard_data)
    build_dashboard(dashboard_data, OUTPUTS / "scheduler_dashboard.html")


def csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    scenarios = {
        "7d": DATA / "planning_instance_7d.csv",
        "14d": DATA / "planning_instance_14d.csv",
    }
    results = {}
    for idx, (scenario, path) in enumerate(scenarios.items()):
        results[scenario] = run_scenario(scenario, path, seed=42 + idx * 100)
    write_visuals(results)
    print("Generated experiment outputs:")
    for path in sorted(OUTPUTS.glob("berth_qc_*_*.csv")):
        print(f"- {path}")
    for path in sorted(OUTPUTS.glob("*")):
        if path.name.startswith(("berth_space_time", "qc_usage", "algorithm_comparison", "scheduler_dashboard")):
            print(f"- {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
