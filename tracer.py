import json
import time
from pathlib import Path
from typing import Any, Optional


def _serialize(obj: Any) -> Any:
    if obj is None:
        return None
    if hasattr(obj, "model_dump"):
        return obj.model_dump()
    if hasattr(obj, "value"):  # Enum
        return obj.value
    if isinstance(obj, (list, tuple)):
        return [_serialize(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    return obj


def make_span(agent: str, input_data: Any, output_data: Any, started_at: float, error: Optional[str] = None) -> dict:
    return {
        "agent": agent,
        "input": _serialize(input_data),
        "output": _serialize(output_data),
        "error": error,
        "duration_ms": round((time.time() - started_at) * 1000),
    }


def save_html(session_id: str, spans: list[dict], out_dir: str = ".") -> str:
    path = str(Path(out_dir) / f"trace_{session_id[:8]}.html")
    Path(path).write_text(_render(session_id, spans))
    return path


def _render(session_id: str, spans: list[dict]) -> str:
    data_json = json.dumps(spans, indent=2, default=str)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Agent Trace — {session_id[:8]}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0f1117; color: #e2e8f0; padding: 32px; min-height: 100vh; }}
  h1 {{ font-size: 20px; font-weight: 600; color: #f8fafc; }}
  .meta {{ font-size: 12px; color: #475569; margin: 6px 0 36px; }}
  .pipeline {{ display: flex; flex-direction: column; }}
  .connector {{ width: 2px; height: 28px; background: #1e293b; margin-left: 22px; }}
  .span {{ border: 1px solid #1e293b; border-radius: 10px; overflow: hidden; background: #111827; }}
  .span-header {{ display: flex; align-items: center; gap: 12px; padding: 13px 18px; cursor: pointer; user-select: none; }}
  .span-header:hover {{ background: #1a2234; }}
  .dot {{ width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }}
  .dot.ok {{ background: #22c55e; box-shadow: 0 0 6px #22c55e88; }}
  .dot.err {{ background: #ef4444; box-shadow: 0 0 6px #ef444488; }}
  .agent-name {{ font-size: 14px; font-weight: 600; color: #f1f5f9; flex: 1; }}
  .badge {{ font-size: 11px; padding: 2px 10px; border-radius: 999px; background: #1e293b; color: #64748b; font-variant-numeric: tabular-nums; }}
  .arrow {{ color: #334155; font-size: 11px; transition: transform 0.15s; }}
  .arrow.open {{ transform: rotate(90deg); }}
  .body {{ display: none; border-top: 1px solid #1e293b; }}
  .body.open {{ display: grid; grid-template-columns: 1fr 1fr; }}
  .panel {{ padding: 18px; overflow: auto; max-height: 400px; }}
  .panel + .panel {{ border-left: 1px solid #1e293b; }}
  .panel-label {{ font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: #475569; margin-bottom: 10px; }}
  pre {{ font-size: 12px; font-family: "SF Mono", ui-monospace, monospace; color: #94a3b8; white-space: pre-wrap; word-break: break-word; line-height: 1.65; }}
  .err-text {{ color: #f87171; }}
  .parallel-label {{ font-size: 10px; color: #3b82f6; margin-left: 36px; margin-bottom: 6px; font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; }}
  .parallel-group {{ display: flex; flex-direction: column; gap: 6px; border-left: 2px solid #1d3a5f; padding-left: 16px; margin-left: 28px; }}
</style>
</head>
<body>
<h1>Agent Trace</h1>
<div class="meta">Session {session_id[:8]} &nbsp;&middot;&nbsp; {len(spans)} agent calls</div>
<div id="root"></div>
<script>
const spans = {data_json};

function fmt(v) {{ return JSON.stringify(v, null, 2); }}

function makeSpan(s) {{
  const ok = !s.error;
  const wrap = document.createElement("div");
  wrap.className = "span";

  const hdr = document.createElement("div");
  hdr.className = "span-header";
  hdr.innerHTML = `
    <div class="dot ${{ok ? "ok" : "err"}}"></div>
    <div class="agent-name">${{s.agent}}</div>
    <span class="badge">${{s.duration_ms != null ? s.duration_ms + " ms" : "—"}}</span>
    <span class="arrow">&#9658;</span>`;

  const body = document.createElement("div");
  body.className = "body";

  const inp = document.createElement("div");
  inp.className = "panel";
  inp.innerHTML = `<div class="panel-label">Input</div><pre>${{fmt(s.input)}}</pre>`;

  const out = document.createElement("div");
  out.className = "panel";
  out.innerHTML = s.error
    ? `<div class="panel-label">Error</div><pre class="err-text">${{s.error}}</pre>`
    : `<div class="panel-label">Output</div><pre>${{fmt(s.output)}}</pre>`;

  body.append(inp, out);

  hdr.addEventListener("click", () => {{
    body.classList.toggle("open");
    hdr.querySelector(".arrow").classList.toggle("open");
  }});

  wrap.append(hdr, body);
  return wrap;
}}

function connector() {{
  const d = document.createElement("div");
  d.className = "connector";
  return d;
}}

const root = document.getElementById("root");
const pipeline = document.createElement("div");
pipeline.className = "pipeline";

const PARALLEL = new Set(["LaborAgent", "MaterialAgent"]);
let i = 0;
while (i < spans.length) {{
  if (i > 0) pipeline.append(connector());

  if (PARALLEL.has(spans[i].agent) && i + 1 < spans.length && PARALLEL.has(spans[i + 1].agent)) {{
    const lbl = document.createElement("div");
    lbl.className = "parallel-label";
    lbl.textContent = "⇉ parallel fan-out";
    pipeline.append(lbl);
    const grp = document.createElement("div");
    grp.className = "parallel-group";
    grp.append(makeSpan(spans[i]), makeSpan(spans[i + 1]));
    pipeline.append(grp);
    i += 2;
  }} else {{
    pipeline.append(makeSpan(spans[i]));
    i++;
  }}
}}

root.append(pipeline);
</script>
</body>
</html>"""
