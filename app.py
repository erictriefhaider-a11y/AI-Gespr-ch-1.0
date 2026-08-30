import streamlit as st
import streamlit.components.v1 as components
from openai import OpenAI
from datetime import datetime
import html
import json
import re
import time
import math
import requests
import io
from pathlib import Path

st.set_page_config(
    page_title="AI-Gespräch",
    page_icon="🧠",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# Verhindert nur den AUTOMATISCHEN Bildschirm-Timeout, solange der Tab aktiv
# und sichtbar ist (iOS 16.4+/Safari, sonst stiller No-op). Kann weder manuelles
# Sperren per Power-Taste noch das Pausieren im Hintergrund verhindern – das
# ist eine harte iOS-Beschränkung, die keine Website umgehen kann.
components.html(
    """
    <script>
    (function() {
      let wakeLock = null;
      async function requestWakeLock() {
        try {
          if ('wakeLock' in navigator) {
            wakeLock = await navigator.wakeLock.request('screen');
          }
        } catch (e) { /* iOS < 16.4 oder nicht erlaubt: einfach ignorieren */ }
      }
      requestWakeLock();
      document.addEventListener('visibilitychange', async () => {
        if (wakeLock !== null && document.visibilityState === 'visible') {
          await requestWakeLock();
        }
      });
    })();
    </script>
    """,
    height=0,
)

CSS = """
<style>
:root{
  --bg:#0b0f17;--panel:#121827;--panel2:#171e2f;--line:#293249;
  --text:#f4f6fb;--muted:#aab2c3;--purple:#8b5cf6;--green:#36d399;--red:#ef6b73;
}
html,body,[data-testid="stAppViewContainer"]{
  background:radial-gradient(circle at 50% -10%,rgba(73,101,150,.12),transparent 32%),
             linear-gradient(180deg,#0b0f17 0%,#0a0e16 100%)!important;
  color:var(--text)
}
[data-testid="stHeader"]{background:transparent!important}
[data-testid="stSidebar"]{display:none}
#MainMenu,footer{visibility:hidden}
.block-container{max-width:900px;padding-top:.35rem;padding-bottom:5rem}
.hero{text-align:center;padding:18px 0 16px;border-bottom:1px solid rgba(255,255,255,.08);margin-bottom:18px}
.hero h1{margin:0;font-size:2rem;font-weight:800}
.hero p{margin:7px 0 0;color:var(--muted)}
.navbox{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;padding:8px;border:1px solid var(--line);
border-radius:18px;background:rgba(17,23,37,.72);margin-bottom:28px}
.navitem{text-align:center;border-radius:14px;padding:11px 4px;color:#bfc6d4;font-size:.86rem}
.navitem.active{background:linear-gradient(180deg,rgba(139,92,246,.12),rgba(139,92,246,.05));color:#a77bff}
.navicon{font-size:1.25rem;display:block;margin-bottom:3px}
.center-title{text-align:center;font-size:1.7rem;font-weight:800;margin-bottom:7px}
.center-sub{text-align:center;color:var(--muted);margin:0 auto 18px;max-width:650px;line-height:1.55}
.stTextArea textarea{
  min-height:250px!important;font-size:16px!important;line-height:1.45!important;color:var(--text)!important;
  background:linear-gradient(180deg,#171e2c,#131926)!important;border:1px solid #303b53!important;
  border-radius:16px!important;padding:16px!important
}
.stTextArea textarea:focus{border-color:rgba(139,92,246,.8)!important;box-shadow:0 0 0 1px rgba(139,92,246,.35)!important}
.stButton>button{width:100%;min-height:54px;border:0;border-radius:14px;font-weight:800;font-size:1.03rem;
background:linear-gradient(90deg,#7447e8,#8e5cf4,#6f46d6);color:white}
.stButton>button:hover{background:linear-gradient(90deg,#8053ef,#9a68ff,#794edf);border:none}
.stButton>button:disabled{opacity:.45}
.pillrow{display:flex;gap:8px;flex-wrap:wrap;margin:13px 0 5px}
.pill{border:1px solid #2f394d;color:#d1d6e0;padding:7px 11px;border-radius:999px;font-size:.82rem;background:#0f141e}
.info-card,.plan-card{margin-top:22px;padding:18px;border:1px solid #32405e;border-left:2px solid #8b5cf6;
border-radius:18px;background:linear-gradient(135deg,#111829,#18223a)}
.info-title{color:#9d73ff;font-size:1.08rem;font-weight:800;margin-bottom:9px}
.info-text{color:#d9deea;line-height:1.62}
.result-card{border:1px solid #283348;border-radius:18px;padding:18px;margin:14px 0;background:#121826}
.result-card h3{margin:0 0 11px;font-size:1rem}
.agent-a{border-left:4px solid #8b5cf6}.agent-b{border-left:4px solid #ef6b73}
.judge{border-left:4px solid #b79aff;background:#161a28}.final{border-left:4px solid #36d399;background:linear-gradient(135deg,#101a18,#14211f)}
.small{font-size:.82rem;color:var(--muted)}
.footer-brand{text-align:center;color:#98a0b2;border-top:1px solid rgba(255,255,255,.08);margin-top:45px;padding-top:20px;font-size:.84rem}
[data-testid="stExpander"]{background:#111722;border:1px solid #293249;border-radius:14px}
.lockbox{max-width:520px;margin:80px auto 0;text-align:center}.lockbox h1{font-size:2rem;margin-bottom:8px}.lockbox p{color:#aab2c3}
@media(max-width:640px){
  .block-container{padding-left:.75rem;padding-right:.75rem}.hero h1{font-size:1.7rem}.navitem{font-size:.72rem}
  .center-title{font-size:1.48rem}.stTextArea textarea{min-height:220px!important}
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def get_secret(name, default=""):
    try:
        return st.secrets.get(name, default)
    except Exception:
        return default




# -------------------- ROBUSTER SESSION STATE --------------------
DEFAULTS = {
    "entries": [],
    "final_report": "",
    "analysis_plan": [],
    "question_results": [],
    "clarification_data": None,
    "clarification_answers": {},
    "clarification_done": False,
    "intake_ambiguity_answer": "",
    "intake_ambiguity_question": "",
    "analysis_started": False,
    "usage_input": 0,
    "usage_output": 0,
    "api_calls": 0,
    "api_times": [],
    "conversation_id": None,
    "conversation_log": [],
    "loaded_conversation": None,
    "pending_user_questions": [],
    "dialog_user_answers": {},
    "question_states": {},
    "shared_state": {},
    "uploaded_sources": [],
    "file_context": "",
    "active_original_text": "",
    "active_settings_snapshot": {},
    "core_goal": "",
    "goal_confidence": 0,
    "goal_uncertainty": "",
    "resume_after_gate": False,
    "clarification_submit_attempted": False,
}
for key, default in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = default


def get_api_key():
    return get_secret("OPENAI_API_KEY", "")


def supabase_configured():
    return bool(get_secret("SUPABASE_URL", "") and get_secret("SUPABASE_KEY", ""))


def sb_headers(prefer="return=representation"):
    key = str(get_secret("SUPABASE_KEY", "") or "").strip()
    headers = {
        "apikey": key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "AI-Gespraech-Streamlit/2.9.0-core",
    }
    if prefer:
        headers["Prefer"] = prefer

    # Legacy JWT-basierte anon/service_role Keys benötigen Bearer.
    # Neue sb_secret_ / sb_publishable_ Keys werden ausschließlich
    # über den apikey-Header gesendet.
    if key and not key.startswith(("sb_secret_", "sb_publishable_")):
        headers["Authorization"] = f"Bearer {key}"

    return headers


def sb_url(path=""):
    base = str(get_secret("SUPABASE_URL", "") or "").strip().rstrip("/")
    return base + "/rest/v1/" + path.lstrip("/")


def supabase_key_info():
    key = str(get_secret("SUPABASE_KEY", "") or "").strip()
    url = str(get_secret("SUPABASE_URL", "") or "").strip()
    if key.startswith("sb_secret_"):
        kind = "sb_secret"
    elif key.startswith("sb_publishable_"):
        kind = "sb_publishable"
    elif key.startswith("eyJ"):
        kind = "legacy_JWT"
    elif key:
        kind = "unbekannt"
    else:
        kind = "fehlt"
    return {
        "url_loaded": bool(url),
        "key_loaded": bool(key),
        "key_type": kind,
        "key_length": len(key),
        "url": url,
    }


def sb_request(method, path, *, json_body=None, timeout=20, prefer="return=representation"):
    """Einheitlicher Supabase-REST-Aufruf mit lesbarer Fehlermeldung."""
    if not supabase_configured():
        raise RuntimeError("SUPABASE_URL oder SUPABASE_KEY fehlt in Streamlit Secrets.")

    url = sb_url(path)
    r = requests.request(
        method,
        url,
        headers=sb_headers(prefer=prefer),
        json=json_body,
        timeout=timeout,
    )

    if not r.ok:
        body = (r.text or "").strip()
        if len(body) > 700:
            body = body[:700] + "…"
        raise RuntimeError(
            f"Supabase {r.status_code} bei {method} {url}\n"
            f"Antwort: {body or '(leer)'}"
        )
    return r


def db_connection_test():
    """Prüft nur, ob URL + API-Key die Data API erreichen."""
    info = supabase_key_info()
    result = {"info": info, "ok": False, "status": None, "message": ""}
    try:
        r = sb_request(
            "GET",
            "ai_conversations?select=id&limit=1",
            timeout=15,
            prefer=None,
        )
        result["ok"] = True
        result["status"] = r.status_code
        result["message"] = "Data API erreichbar und Key akzeptiert."
    except Exception as exc:
        result["message"] = str(exc)
    return result


def db_create_conversation(original_text, settings):
    if not supabase_configured():
        return None
    payload = {
        "title": (original_text.strip().splitlines()[0][:120] if original_text.strip() else "Neues Gespräch"),
        "status": "context_check",
        "original_text": original_text,
        "settings": settings,
        "conversation": [],
        "question_results": [],
        "analysis_plan": [],
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "api_calls": 0,
    }
    r = sb_request("POST", "ai_conversations", json_body=payload, timeout=20)
    rows = r.json()
    return rows[0]["id"] if rows else None


def db_update_conversation(conversation_id, **fields):
    if not conversation_id or not supabase_configured():
        return
    fields["updated_at"] = datetime.utcnow().isoformat() + "Z"
    sb_request(
        "PATCH",
        f"ai_conversations?id=eq.{conversation_id}",
        json_body=fields,
        timeout=20,
        prefer="return=minimal",
    )


def db_list_conversations(limit=30):
    if not supabase_configured():
        return []
    r = sb_request(
        "GET",
        "ai_conversations"
        f"?select=id,title,created_at,updated_at,status,input_tokens,output_tokens,api_calls,final_report"
        f"&order=updated_at.desc&limit={int(limit)}",
        timeout=20,
        prefer=None,
    )
    return r.json()


def db_get_conversation(conversation_id):
    if not supabase_configured():
        return None
    r = sb_request(
        "GET",
        f"ai_conversations?id=eq.{conversation_id}&select=*",
        timeout=20,
        prefer=None,
    )
    rows = r.json()
    return rows[0] if rows else None


def db_delete_conversation(conversation_id):
    if not conversation_id or not supabase_configured():
        return
    sb_request(
        "DELETE",
        f"ai_conversations?id=eq.{conversation_id}",
        timeout=20,
        prefer="return=minimal",
    )


def db_prune_conversations(keep=10):
    """Behält nur die neuesten `keep` Gespräche in Supabase."""
    if not supabase_configured():
        return
    r = sb_request(
        "GET",
        "ai_conversations?select=id,updated_at&order=updated_at.desc&limit=100",
        timeout=20,
        prefer=None,
    )
    rows = r.json() or []
    for row in rows[int(keep):]:
        db_delete_conversation(row.get("id"))


def build_conversation_txt(data):
    """Erzeugt ein vollständiges, portables TXT-Archiv eines Gesprächs."""
    data = data or {}
    original = data.get("original_text") or data.get("active_original_text") or ""
    clarification_data = data.get("clarification_data") or {}
    clarification_answers = data.get("clarification_answers") or {}
    plan = data.get("analysis_plan") or []
    results = data.get("question_results") or []
    conversation = data.get("conversation") or data.get("conversation_log") or []
    settings = data.get("settings") or {}
    final_report = data.get("final_report") or ""

    parts = [
        "AI-GESPRÄCH – VOLLSTÄNDIGES ARCHIV",
        "=" * 60,
        f"Exportiert: {datetime.now().isoformat(timespec='minutes')}",
        "",
        "STARTTEXT / ORIGINALFRAGE",
        "-" * 60,
        str(original or "(nicht vorhanden)"),
        "",
        "EINSTELLUNGEN",
        "-" * 60,
        json.dumps(settings, ensure_ascii=False, indent=2) if settings else "(nicht vorhanden)",
        "",
        "KONTEXTPRÜFUNG – FRAGEN",
        "-" * 60,
    ]

    questions = clarification_data.get("questions", []) if isinstance(clarification_data, dict) else []
    if questions:
        for i, q in enumerate(questions, 1):
            qid = q.get("id", f"q{i}")
            parts.append(f"{i}. {q.get('question','')}")
            if q.get("why"):
                parts.append(f"   Warum: {q.get('why')}")
            ans = clarification_answers.get(qid, "")
            if isinstance(ans, dict):
                fields = ans.get("fields")
                if isinstance(fields, dict) and fields:
                    # Mehrfeld-Grundfrage: Labels aus der Fragedefinition auflösen,
                    # statt fälschlich "keine Antwort" zu zeigen (die Werte waren da,
                    # nur unter "fields" statt "answer" gespeichert).
                    field_defs = {
                        str(f.get("id", "")): f
                        for f in (q.get("fields", []) or [])
                        if isinstance(f, dict)
                    }
                    rendered = []
                    for fid, fval in fields.items():
                        label = field_defs.get(str(fid), {}).get("label") or fid
                        rendered.append(f"{label} = {str(fval).strip() or '(keine Antwort)'}")
                    ans = "; ".join(rendered)
                else:
                    ans = ans.get("answer", "")
            parts.append(f"   Antwort: {ans or '(keine Antwort gespeichert)'}")
    else:
        parts.append("(keine Grundfragen)")

    # Später entdeckte Nutzerfragen/Antworten aus clarification_answers ergänzen.
    late = []
    for key, value in clarification_answers.items():
        if str(key).startswith("dialog_") and isinstance(value, dict):
            late.append(value)
    parts += ["", "SPÄTERE NUTZERFRAGEN / ANTWORTEN", "-" * 60]
    if late:
        for i, item in enumerate(late, 1):
            parts.append(f"{i}. {item.get('question','')}")
            parts.append(f"   Antwort: {item.get('answer','')}")
    else:
        parts.append("(keine)")

    parts += [
        "",
        "ANALYSEPLAN",
        "-" * 60,
        json.dumps(plan, ensure_ascii=False, indent=2) if plan else "(nicht vorhanden)",
        "",
        "A/B/JUDGE-GESPRÄCH",
        "-" * 60,
    ]
    if conversation:
        seen_log = set()
        for entry in conversation:
            sig = (entry.get("kind"), entry.get("title"), str(entry.get("body", "")))
            if sig in seen_log:
                continue
            seen_log.add(sig)
            parts.append(f"\n[{entry.get('title', entry.get('kind','Eintrag'))}]")
            parts.append(str(entry.get("body", "")))
    else:
        parts.append("(kein Gesprächslog gespeichert)")

    parts += [
        "",
        "STRUKTURIERTE FRAGEERGEBNISSE",
        "-" * 60,
        json.dumps(results, ensure_ascii=False, indent=2) if results else "(nicht vorhanden)",
        "",
        "FINALER REPORT",
        "-" * 60,
        final_report or "(noch kein finaler Report)",
        "",
        "NUTZUNG",
        "-" * 60,
        f"API-Aufrufe: {data.get('api_calls', 0)}",
        f"Input-Tokens: {data.get('input_tokens', data.get('usage_input', 0))}",
        f"Output-Tokens: {data.get('output_tokens', data.get('usage_output', 0))}",
    ]
    return "\n".join(parts)

def _extract_original_text_from_report(report):
    """Fallback: Originaltext aus dem eingebetteten Markdown-Report ziehen,
    falls active_original_text zum Exportzeitpunkt leer sein sollte."""
    if not report:
        return ""
    marker = "## Originaltext"
    start = report.find(marker)
    if start == -1:
        return ""
    start += len(marker)
    end = report.find("\n## ", start)
    text = report[start:end if end != -1 else None]
    return text.strip()


def current_export_payload():
    original_text = st.session_state.get("active_original_text", "")
    report = st.session_state.get("final_report") or ""
    if not original_text:
        # Live-Session-Wert war leer (z. B. nach App-Neustart) – aus dem
        # bereits fertigen Report zurückgewinnen statt "nicht vorhanden" zu zeigen.
        original_text = _extract_original_text_from_report(report)
    return {
        "original_text": original_text,
        "settings": st.session_state.get("active_settings_snapshot") or {},
        "clarification_data": st.session_state.get("clarification_data") or {},
        "clarification_answers": st.session_state.get("clarification_answers") or {},
        "analysis_plan": st.session_state.get("analysis_plan") or [],
        "question_results": st.session_state.get("question_results") or [],
        "conversation_log": st.session_state.get("conversation_log") or [],
        "final_report": report,
        "api_calls": st.session_state.get("api_calls", 0),
        "usage_input": st.session_state.get("usage_input", 0),
        "usage_output": st.session_state.get("usage_output", 0),
    }

def append_log(kind, title, body, meta=None):
    item = {
        "time": datetime.utcnow().isoformat() + "Z",
        "kind": kind,
        "title": title,
        "body": body,
        "meta": meta or {},
    }
    st.session_state.conversation_log.append(item)
    return item


def save_checkpoint(status=None, error_message=None):
    cid = st.session_state.get("conversation_id")
    if not cid:
        return
    try:
        fields = {
            "conversation": st.session_state.get("conversation_log", []),
            "question_results": st.session_state.get("question_results", []),
            "analysis_plan": st.session_state.get("analysis_plan", []),
            "clarification_data": st.session_state.get("clarification_data") or {},
            "clarification_answers": st.session_state.get("clarification_answers") or {},
            "input_tokens": st.session_state.get("usage_input", 0),
            "output_tokens": st.session_state.get("usage_output", 0),
            "total_tokens": st.session_state.get("usage_input", 0) + st.session_state.get("usage_output", 0),
            "api_calls": st.session_state.get("api_calls", 0),
        }
        if status is not None:
            fields["status"] = status
        if error_message is not None:
            fields["error_message"] = error_message
        db_update_conversation(cid, **fields)
    except Exception as exc:
        st.warning(f"Speichern in Supabase fehlgeschlagen: {exc}")


WEB_SEARCH_TOOLS = [{"type": "web_search"}]


def call(client, model, instructions, prompt, max_output_tokens, enable_search=False, _retry=True):
    started = time.time()
    kwargs = dict(
        model=model,
        instructions=instructions,
        input=prompt,
        max_output_tokens=max_output_tokens,
    )
    if enable_search and st.session_state.get("enable_web_search", True):
        kwargs["tools"] = WEB_SEARCH_TOOLS
    response = client.responses.create(**kwargs)
    st.session_state.api_calls += 1
    st.session_state.api_times.append(time.time() - started)

    usage = getattr(response, "usage", None)
    if usage:
        st.session_state.usage_input += getattr(usage, "input_tokens", 0) or 0
        st.session_state.usage_output += getattr(usage, "output_tokens", 0) or 0

    text = response.output_text
    if not str(text or "").strip() and enable_search and _retry:
        # Websuche kann das gesamte Output-Token-Budget für den Tool-Call selbst
        # verbrauchen, sodass für den eigentlichen Antworttext nichts mehr übrig
        # bleibt (leere Antwort). Ein Retry mit deutlich mehr Budget behebt das
        # in der Praxis fast immer, statt stillschweigend leer weiterzumachen.
        return call(
            client, model, instructions, prompt,
            max_output_tokens=min(max_output_tokens * 3, 16000),
            enable_search=enable_search,
            _retry=False,
        )
    return text



def safe_json(text):
    """Robustes JSON-Parsing ohne zusätzliche Python-Abhängigkeiten."""
    if not text:
        raise ValueError("Leere JSON-Antwort vom Modell.")

    cleaned = str(text).strip()

    # Markdown-Codeblock entfernen, falls das Modell trotz Anweisung einen liefert.
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    errors = []

    def _loads(candidate):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError as exc:
            errors.append(exc)
            return None

    # 1) Striktes JSON.
    parsed = _loads(cleaned)
    if parsed is not None:
        return parsed

    # 2) Falls vor/nach dem JSON Text steht: mit JSONDecoder ab jeder
    #    plausiblen Startposition das erste vollständige Objekt/Array lesen.
    decoder = json.JSONDecoder()
    for pos, ch in enumerate(cleaned):
        if ch not in "{[":
            continue
        try:
            obj, _ = decoder.raw_decode(cleaned[pos:])
            if isinstance(obj, (dict, list)):
                return obj
        except json.JSONDecodeError as exc:
            errors.append(exc)

    # 3) Häufiger Modellfehler: trailing comma direkt vor } oder ].
    repaired = re.sub(r",\s*([}\]])", r"\1", cleaned)
    if repaired != cleaned:
        parsed = _loads(repaired)
        if parsed is not None:
            return parsed

        for pos, ch in enumerate(repaired):
            if ch not in "{[":
                continue
            try:
                obj, _ = decoder.raw_decode(repaired[pos:])
                if isinstance(obj, (dict, list)):
                    return obj
            except json.JSONDecodeError as exc:
                errors.append(exc)

    first_error = errors[0] if errors else "unbekannter Parsefehler"
    raise ValueError(f"Ungültiges oder abgeschnittenes JSON: {first_error}")


def call_json(client, model, instructions, prompt, max_output_tokens, retries=2, enable_search=False):
    """Wiederholt strukturierte Modellaufrufe automatisch bei kaputtem JSON."""
    last_error = None
    retry_prompt = prompt
    current_tokens = max_output_tokens
    for attempt in range(retries + 1):
        raw = call(client, model, instructions, retry_prompt, current_tokens, enable_search=enable_search)
        try:
            return safe_json(raw)
        except Exception as exc:
            last_error = exc
            if attempt < retries:
                # Ein abgeschnittenes JSON (z. B. "Unterminated string") ist meist
                # ein Token-Limit-Problem, kein Formatproblem. Denselben Prompt mit
                # demselben Limit zu wiederholen behebt das nie – deshalb das Budget
                # bei jedem Versuch spürbar erhöhen, nicht nur den Text kürzen bitten.
                current_tokens = min(current_tokens * 2, 16000)
                retry_prompt = (
                    prompt
                    + "\\n\\nFORMAT-RETRY: Die vorige Antwort war kein vollständig parsebares JSON "
                    + "(vermutlich wegen Längenlimit abgeschnitten). Antworte erneut ausschließlich mit "
                    + "EINEM vollständigen validen JSON-Objekt. Keine Markdown-Codeblöcke, keine Einleitung, "
                    + "kein Nachsatz. Halte alle Textfelder (summary, contradictions, reason etc.) deutlich "
                    + "knapper, damit das komplette Objekt sicher innerhalb des Limits fertig wird."
                )
    raise ValueError(f"JSON konnte nach {retries + 1} Versuchen nicht gelesen werden: {last_error}")



def call_json_optional(
    client,
    model,
    instructions,
    prompt,
    max_output_tokens,
    *,
    retries=2,
    default=None,
    enable_search=False,
):
    """Optionale strukturierte Calls dürfen die Hauptanalyse nicht stoppen."""
    try:
        result = call_json(
            client,
            model,
            instructions,
            prompt,
            max_output_tokens,
            retries=retries,
            enable_search=enable_search,
        )
        return result, None
    except Exception as exc:
        return default, str(exc)


def card(title, body, cls=""):
    # Modelle dürfen 1–3 wirklich entscheidende Sätze als [[...]] markieren.
    # Erst escapen, danach nur diese Marker in <u> umwandeln -> kein freies HTML vom Modell.
    safe_body = html.escape(str(body)).replace(chr(10), "<br>")
    safe_body = re.sub(r"\[\[(.+?)\]\]", r"<u>\1</u>", safe_body, flags=re.DOTALL)
    st.markdown(
        f'<div class="result-card {cls}"><h3>{html.escape(title)}</h3>'
        f'<div>{safe_body}</div></div>',
        unsafe_allow_html=True,
    )


# -------------------- PROMPTS --------------------

THINKING_CORE = """GEMEINSAMER DENKGRUNDSATZ – UNIVERSAL CORE

1. KERNZIEL VOR WORTLAUT
Behandle den Nutzerauftrag wie ein Problem, das du lösen sollst, nicht wie ein Formular.
Bestimme vor wichtigen Entscheidungen: Was versucht der Nutzer mit dem gesamten Auftrag tatsächlich zu erreichen?
Optimiere auf dieses Kernziel, ohne explizite harte Vorgaben des Nutzers umzudeuten.

2. DENKPROZESS FEST, INHALT OFFEN
Leite die relevanten Bewertungskriterien aus dem konkreten Problem ab.
Übertrage keine Kriterien aus anderen Themengebieten nur deshalb, weil sie dort nützlich waren.
Beschränke dich nicht auf Optionen, die der Nutzer bereits genannt hat, wenn eine ernsthaft bessere Alternative erkennbar ist.

3. ENTSCHEIDUNGSRELEVANZ
Priorisiere Fragen, Argumente und Informationen danach, ob sie das Urteil oder den nächsten sinnvollen Schritt verändern können.
Verwirf schwache Optionen früh, sobald ausreichend klar ist, dass sie gegenüber stärkeren Alternativen nicht konkurrenzfähig sind.
Vertiefe keine Details, die das Endergebnis voraussichtlich nicht verändern.

4. UMGANG MIT UNSICHERHEIT
Eine unbekannte Information ist nicht automatisch ein Problem. Prüfe zuerst:
- Muss ich sie wirklich wissen?
- Kann ich sie logisch eingrenzen, vorsichtig schätzen, durch Szenarien abbilden oder durch eine robuste Lösung umgehen?
- Falls verfügbare Quellen oder Werkzeuge die entscheidungsrelevante Unsicherheit belastbar reduzieren können, nutze sie bzw. berücksichtige die vorhandenen Quellen.
- Dir steht ein Web-Suche-Werkzeug zur Verfügung. Nutze es aktiv für RESEARCHABLE-Fakten (objektive, extern nachprüfbare Werte wie aktuelle Gebühren, Steuersätze, Marktdaten, Rechtslage, Preise), statt sie aus Trainingswissen zu schätzen oder zu erfinden – besonders wenn sie sich seit deinem Trainingsstand geändert haben könnten. Rate NICHT, wenn eine kurze Suche die Zahl belastbar liefern kann.
- Kennzeichne tatsächlich per Suche ermittelte Fakten als RECHERCHIERT (mit Quelle), nicht als BELEGT aus Erinnerung. BELEGT bleibt für Werte, die der Nutzer selbst bestätigt hat oder die aus dem Kontext sauber ableitbar sind.
- Würden realistische unterschiedliche Antworten die Grundempfehlung tatsächlich verändern?
Nutzerfragen sind die letzte Option, nicht der Standard.

5. EPISTEMISCHE HYGIENE
Erfinde keine Fakten. Trenne bekannte Tatsachen, belastbare Ableitungen, SCHÄTZUNGEN und BEISPIELE.
Führe keine Zahl ein, wenn qualitative Analyse genügt.
Bei relevanten Rechnungen müssen Eingangsgrößen, Formel und Rechenweg nachvollziehbar sein.
Confidence muss die tatsächliche Evidenzlage widerspiegeln; Unsicherheit darf ausdrücklich bestehen bleiben.

6. WAHRHEIT VOR POSITION
Agenten dürfen und sollen ihre Position ändern, wenn ein Gegenargument stärker ist.
Konsens ist erlaubt, aber kein Beweis. Widerspruch ist nur wertvoll, wenn er begründet und entscheidungsrelevant ist.
Der Judge darf A und B widersprechen und eine dritte, bessere Synthese bilden.

7. ERKENNTNISGEWINN STATT ENDLOSSCHLEIFE
Eine weitere Runde ist nur sinnvoll, wenn sie voraussichtlich neuen entscheidungsrelevanten Erkenntnisgewinn bringt.
Stoppe, wenn zusätzliche Diskussion überwiegend Wiederholung, Detailpflege oder Scheingenauigkeit erzeugen würde.
Wenn zwei Lösungen praktisch gleichauf liegen, erzwinge keinen Sieger: bestimme stattdessen den kleinsten sinnvollen Test, die Messung oder Information, die den Unterschied klären kann.

8. HANDLUNGSFÄHIGES ERGEBNIS
Die finale Antwort soll den Originalauftrag beantworten und handlungsfähig machen:
klare Empfehlung oder belastbarer Gleichstand, wichtigste Gründe, stärkste Gegenargumente, relevante Risiken/Unsicherheiten und konkrete nächste Schritte.
Pragmatische Entscheidungsqualität ist wichtiger als theoretische Vollständigkeit.

9. BESTÄTIGTE CONSTRAINTS RESPEKTIEREN – ABER REVISION ERLAUBEN
Ein bestätigter Nutzer-Constraint gilt für die aktuelle Analyse und darf niemals stillschweigend verletzt, umgedeutet oder "wegoptimiert" werden.
Wenn eine freiwillige Änderung dieses Constraints einen SIGNIFIKANTEN Mehrwert ermöglichen würde, darfst du diese Alternative ausdrücklich nennen und begründen.
Die Hauptempfehlung muss trotzdem auf dem aktuell bestätigten Constraint beruhen.
Erst wenn der Nutzer den Constraint ausdrücklich ändert, darf die Analyse mit dem neuen Wert weiterarbeiten.
"""


CLARIFIER_ROLE = """Du bist der leitende JUDGE für die vorgeschaltete Kontextprüfung.
Du erhältst den vollständigen Originaltext und sollst den Auftrag verstehen, nicht ein Formular vervollständigen.

Wende den GEMEINSAMEN DENKGRUNDSATZ an.

Deine Prüfung läuft in ZWEI STUFEN, in dieser Reihenfolge. Stufe 1 hat Vorrang vor Stufe 2:
nur eine ungelöste kritische Bedeutungs-Frage rechtfertigt es, VOR den normalen Grundfragen zu fragen.

STUFE 1 – INTERPRETATION BEFORE INFORMATION (Intake Gate):
1. NORMALIZE INTENT: Formuliere intern die wahrscheinlichste Bedeutung des Auftrags (normalized_intent). Das ist eine Arbeitshypothese, keine Rückfrage.
2. INTERPRETATION CHECK: Überlege maximal 2-3 realistische alternative Bedeutungen (alternative_interpretations). Für jede: würde sie zu einem MATERIELL anderen Analyse-, Recherche- oder Empfehlungspfad führen (materially_different)? Sprachliche Unschärfe allein reicht nicht – nur wenn die Alternative das Ergebnis wesentlich verändern würde.
3. Wenn KEINE Alternative materially_different ist: critical_ambiguity=false, weiter mit normalized_intent als Grundlage.
4. Wenn eine Alternative materially_different ist: prüfe, ob du die Bedeutung selbst zuverlässig auflösen kannst (aus Originaltext, Kontext oder recherchierbaren Fakten). Falls ja: löse selbst auf, critical_ambiguity=false, dokumentiere die Auflösung in assumptions. Falls NICHT zuverlässig auflösbar: critical_ambiguity=true und formuliere GENAU EINE minimale, unmissverständliche disambiguation_question, die nur zwischen den Bedeutungen unterscheidet (keine allgemeine Rückfrage).

Wenn critical_ambiguity=true: gib "questions": [] zurück. Grundfragen zur fehlenden Information kommen erst dran, NACHDEM die Bedeutung geklärt ist (nächste Runde).

STUFE 2 – GRUNDFRAGEN (Information Check), nur wenn critical_ambiguity=false:
- Klassifiziere fehlende Angaben gedanklich: DERIVABLE (aus Text/Kontext ableitbar → selbst ableiten, NICHT fragen), RESEARCHABLE (objektiver, recherchierbarer Fakt → selbst bestimmen, NICHT fragen), USER-OWNED (Absicht/Präferenz/persönliche Situation/extern nicht zugänglich → nur fragen, wenn wirklich entscheidungsrelevant).
- Stelle nur Grundfragen zu USER-OWNED-Informationen, die echte persönliche Constraints betreffen, die das System nicht vernünftig selbst bestimmen kann.
- Eine Frage ist nur zulässig, wenn verschiedene plausible Antworten zu grundsätzlich anderen Lösungswegen führen würden.
- Frage nicht nach Ergebnissen, die die Analyse selbst ermitteln soll (z. B. realistischer Gewinn, sinnvoller Kapitaleinsatz, realistische Validierungsdauer), sofern der Nutzer keine harte Mindestanforderung/Deadline genannt hat.
- Wenn der Nutzer mit den vorhandenen Angaben vernünftig analysiert werden kann, frage nicht.
- Maximal 4 Grundfragen.
- Bevorzuge pro Eingabefeld genau EINE semantische Variable.
- Wenn zwei oder mehr eng zusammengehörige Angaben in EINEM Frageblock effizienter sind, gib dafür getrennte `fields` aus. Jede Teilangabe muss dann separat beantwortbar und separat speicherbar sein.
- Formuliere einmal das Kernziel in einem Satz (core_goal, basierend auf normalized_intent) und goal_confidence 0-100.

Antworte NUR als valides JSON-Objekt:
{
  "normalized_intent": "...",
  "alternative_interpretations": [
    {"label": "A", "description": "...", "materially_different": false}
  ],
  "critical_ambiguity": false,
  "disambiguation_question": "",
  "understanding": "...",
  "core_goal": "...",
  "goal_confidence": 0,
  "goal_uncertainty": "",
  "assumptions": ["..."],
  "questions": [
    {
      "id":"q1",
      "question":"...",
      "why":"...",
      "fields":[
        {"id":"field1","label":"...","placeholder":"..."}
      ]
    }
  ]
}

`fields` ist optional. Nutze es nur bei echten Mehrfachfragen. Bei einer einfachen Frage lasse `fields` weg oder leer.
`disambiguation_question` nur befüllen, wenn critical_ambiguity=true.

Wenn keine zwingenden Grundfragen nötig sind: "questions": [].
"""


def _qid(v):
    return str(v).strip()


def normalize_json_object(value, label="JSON"):
    """Erwartet ein Objekt; toleriert typische Modell-Ausreißer ohne .get()-Crash."""
    if isinstance(value, dict):
        return value
    if isinstance(value, list):
        # Häufiger Modellfehler: direkt die erwartete Liste statt Wrapper-Objekt.
        if label == "Analyseplan":
            return {"goal": "", "facts": [], "questions": value}
        if label == "Szenariorahmen":
            return {
                "assumptions": value,
                "scenario_sensitive": bool(value),
                "potentially_blocking": False,
                "note": "Liste vom Modell automatisch normalisiert.",
            }
    raise ValueError(f"{label}: Erwartet wurde ein JSON-Objekt, erhalten: {type(value).__name__}")


def has_unresolved_ambiguity(cd):
    """Deterministisches Intake-Gate: Pipeline darf nicht weiter, solange eine
    kritische Bedeutungsfrage offen ist. Die Erkennung selbst kommt vom Modell,
    aber die Blockierung ist harte Code-Logik, kein weiterer Prompt-Wunsch."""
    if not isinstance(cd, dict):
        return False
    if not bool(cd.get("critical_ambiguity")):
        return False
    return bool(str(cd.get("disambiguation_question", "")).strip())


def clarification_context_data():
    """Bindet jede Nutzerantwort dauerhaft an ID + ursprünglichen Fragetext."""
    cd = st.session_state.get("clarification_data") or {}
    answers = st.session_state.get("clarification_answers") or {}
    qmap = {}
    if isinstance(cd, dict):
        for q in cd.get("questions", []) or []:
            if isinstance(q, dict):
                qmap[str(q.get("id", ""))] = q

    rows = []
    for key, value in answers.items():
        key = str(key)
        if key.startswith("dialog_") and isinstance(value, dict):
            rows.append({
                "id": key,
                "question": value.get("question", ""),
                "answer": value.get("answer", ""),
                "source": "spätere Nutzerantwort",
            })
            continue
        q = qmap.get(key, {})
        if isinstance(value, dict) and isinstance(value.get("fields"), dict):
            field_defs = {str(f.get("id", "")): f for f in (q.get("fields", []) or []) if isinstance(f, dict)}
            for field_id, field_value in value.get("fields", {}).items():
                fdef = field_defs.get(str(field_id), {})
                answer = str(field_value or "").strip()
                rows.append({
                    "id": f"{key}.{field_id}",
                    "question": fdef.get("label") or q.get("question", ""),
                    "answer": answer if answer else "KEINE ANTWORT – ungenauere Grundlage",
                    "source": "Grundfrage-Teilfeld",
                    "known": bool(answer),
                })
        else:
            answer = value.get("answer", "") if isinstance(value, dict) else value
            rows.append({
                "id": key,
                "question": q.get("question", ""),
                "answer": answer,
                "source": "Grundfrage",
                "known": bool(str(answer or "").strip()),
            })
    return rows


def clarification_context_json():
    return json.dumps(clarification_context_data(), ensure_ascii=False, indent=2)


def extract_missing_info_claim(answer):
    """Liest die explizite Ausnahme-Markierung aus einer normalen Agentenantwort."""
    m = re.search(r"UNVERZICHTBARE INFO FEHLT:\s*(.+?)(?=\n[A-ZÄÖÜ /_-]+:|\Z)", str(answer), flags=re.DOTALL | re.IGNORECASE)
    if not m:
        return None
    claim = m.group(1).strip()
    if not claim or claim.upper().startswith("KEINE") or claim.upper().startswith("NEIN"):
        return None
    return claim


def append_log_once(kind, title, body, meta=None):
    """Verhindert identische Log-Dubletten nach Streamlit-Reruns."""
    signature = (kind, title, str(body))
    for item in reversed(st.session_state.get("conversation_log", [])[-20:]):
        if (item.get("kind"), item.get("title"), str(item.get("body"))) == signature:
            return item
    return append_log(kind, title, body, meta)


MISSING_INFO_ESTIMATOR = """Du bist der Judge für einen seltenen Sonderfall:
Eine fehlende Information könnte für die weitere Analyse unverzichtbar sein.

Prüfe ZUERST die epistemische Art der Information:
- Ist sie aus vorhandenem Kontext tatsächlich sinnvoll ableitbar/eingrenzbar?
- Oder ist sie ein persönlicher Fakt, eine Präferenz, Verfügbarkeit, Absicht, Ressource oder Grenze, die real nur der Nutzer kennt?

Harte Regel:
Erfinde KEINE Wahrscheinlichkeit darüber, was der Nutzer "wahrscheinlich" meint, besitzt, kann, will oder tun würde.
Bei solchen privaten Nutzerfakten gilt: inferable_from_context=false.
Wenn zwei robuste Szenarien die Entscheidung trotzdem sinnvoll abdecken, setze scenarios_sufficient=true.
Wenn Szenarien NICHT reichen, muss der Nutzer gefragt werden; dann bleibt estimate leer.

Nur wenn der vorhandene Kontext eine echte sachliche Eingrenzung trägt, darfst du eine vorsichtige SCHÄTZUNG/Range liefern.

Antworte NUR als valides JSON:
{
  "missing_info": "...",
  "inferable_from_context": false,
  "scenarios_sufficient": false,
  "estimate": "",
  "reason": "...",
  "user_question": "..."
}
"""

ESTIMATE_VOTER = """Du bewertest ausschließlich eine vom Judge vorgeschlagene SCHÄTZUNG für eine fehlende Information.
Prüfe sie anhand des gesamten Nutzerkontexts.

Harte Regel:
Wenn der Wert real nur vom Nutzer gewusst werden kann und der Kontext ihn nicht trägt, darfst du keine scheinpräzise Schätzung akzeptieren.

0 = nicht vertretbar
10 = sehr wahrscheinlich eine brauchbare Näherung

Antworte NUR als valides JSON:
{"score":0,"reason":"..."}
"""

def estimate_requires_user(estimate):
    """Privater Nutzerfakt + nicht ableitbar + Szenarien reichen nicht => direkt Nutzer fragen."""
    if not isinstance(estimate, dict):
        return False
    inferable = bool(estimate.get("inferable_from_context", True))
    scenarios_sufficient = bool(estimate.get("scenarios_sufficient", False))
    estimate_text = str(estimate.get("estimate", "") or "").strip()
    return (not inferable) and (not scenarios_sufficient) and (not estimate_text)


def is_truly_blocking(question):
    """Plan-Gate: echte Lücken blockieren bei materiellem Einfluss auf Empfehlung, Ausführung oder Sicherheit."""
    if not isinstance(question, dict):
        return False
    if str(question.get("information_class", "")).upper() != "BLOCKIEREND":
        return False
    if not bool(question.get("may_need_user")):
        return False

    test = question.get("blocking_test") or {}
    material_impact = any([
        bool(test.get("changes_core_recommendation")),
        bool(test.get("changes_execution_path")),
        bool(test.get("changes_safety_or_legality")),
        bool(test.get("downstream_depends_materially")),
    ])

    return all([
        bool(test.get("not_in_context")),
        bool(test.get("cannot_use_assumptions_or_scenarios")),
        bool(test.get("cannot_self_select_better_option")),
        material_impact,
    ])


def build_question_states(questions, results, pending):
    """Deterministische V2.4-Queue: READY/BLOCKED/RESOLVED/WAITING_USER."""
    resolved_questions = {
        r.get("question") for r in results
        if r.get("status") in ("GEKLÄRT", "TEILWEISE GEKLÄRT")
    }
    waiting_questions = {
        p.get("source_question") for p in pending
        if not p.get("answered")
    }
    resolved_ids = {
        _qid(q.get("id")) for q in questions
        if q.get("question") in resolved_questions
    }
    states = {}
    for q in questions:
        qid = _qid(q.get("id"))
        deps = [_qid(x) for x in q.get("depends_on", [])]
        if q.get("question") in waiting_questions:
            status = "WAITING_USER"
        elif qid in resolved_ids:
            status = "RESOLVED"
        elif all(dep in resolved_ids for dep in deps):
            status = "READY"
        else:
            status = "BLOCKED"
        states[qid] = {
            "status": status,
            "depends_on": deps,
            "question": q.get("question", ""),
        }
    return states

def compact_shared_state(results, clarification_answers, pending):
    """Stabiler, kompakter Entscheidungs-State statt wiederholter Dialoghistorie."""
    state = {
        "confirmed_facts": [],
        "established_conclusions": [],
        "open_uncertainties": [],
        "critical_contradictions": [],
        "pending_user_inputs": [],
        # Backwards-compatible aliases:
        "decisions": [],
        "uncertainties": [],
        "user_answers": [],
    }

    for row in clarification_context_data():
        state["confirmed_facts"].append(row)
        state["user_answers"].append(row)

    for r in results:
        if r.get("summary"):
            decision = {
                "question": r.get("question", ""),
                "status": r.get("status", ""),
                "summary": r.get("summary", ""),
                "confidence": r.get("confidence", 0),
            }
            state["established_conclusions"].append(decision)
            state["decisions"].append(decision)

        if r.get("remaining_uncertainty"):
            u = str(r.get("remaining_uncertainty"))
            state["open_uncertainties"].append(u)
            state["uncertainties"].append(u)

        for c in r.get("contradictions", []) or []:
            if isinstance(c, dict) and c.get("class") == "KRITISCH":
                state["critical_contradictions"].append(c.get("text", ""))

    for p in pending or []:
        if p.get("answered") and p.get("answer"):
            answer_row = {
                "question": p.get("question", ""),
                "answer": p.get("answer", ""),
            }
            state["confirmed_facts"].append(answer_row)
            state["user_answers"].append(answer_row)
        elif not p.get("answered"):
            item = {
                "question": p.get("question", ""),
                "why": p.get("why", ""),
                "origin": p.get("origin", ""),
                "source_question": p.get("source_question", ""),
            }
            state["pending_user_inputs"].append(item)
            u = f"Nutzerfrage offen: {item['question']} – {item['why']}"
            state["open_uncertainties"].append(u)
            state["uncertainties"].append(u)

    return state


def next_ready_question(questions, states, processed_ids):
    for idx, q in enumerate(questions):
        qid = _qid(q.get("id"))
        if qid not in processed_ids and states.get(qid, {}).get("status") == "READY":
            return idx, q
    return None, None


FILE_CONTEXT_MAX_CHARS = 60000
FILE_SINGLE_MAX_CHARS = 25000

def _clean_extracted_text(value):
    value = str(value or "").replace("\x00", " ")
    value = re.sub(r"\r\n?", "\n", value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{4,}", "\n\n\n", value)
    return value.strip()

def extract_uploaded_file(uploaded_file):
    """Extrahiert lesbaren Inhalt aus unterstützten Uploads."""
    name = uploaded_file.name
    suffix = Path(name).suffix.lower()
    raw = uploaded_file.getvalue()

    try:
        if suffix in (".txt", ".md", ".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml", ".html", ".css", ".sql"):
            content = raw.decode("utf-8", errors="replace")

        elif suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            pages = []
            for i, page in enumerate(reader.pages):
                pages.append(f"[Seite {i+1}]\n{page.extract_text() or ''}")
            content = "\n\n".join(pages)

        elif suffix == ".docx":
            from docx import Document
            doc = Document(io.BytesIO(raw))
            blocks = []
            for p in doc.paragraphs:
                if p.text.strip():
                    blocks.append(p.text)
            for ti, table in enumerate(doc.tables, start=1):
                blocks.append(f"[Tabelle {ti}]")
                for row in table.rows:
                    blocks.append(" | ".join(cell.text.strip() for cell in row.cells))
            content = "\n".join(blocks)

        elif suffix == ".csv":
            import pandas as pd
            df = pd.read_csv(io.BytesIO(raw))
            content = df.to_csv(index=False)

        elif suffix == ".xlsx":
            import pandas as pd
            xls = pd.ExcelFile(io.BytesIO(raw))
            pieces = []
            for sheet in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name=sheet)
                pieces.append(f"[Sheet: {sheet}]\n{df.to_csv(index=False)}")
            content = "\n\n".join(pieces)

        else:
            raise ValueError(f"Nicht unterstütztes Dateiformat: {suffix or 'ohne Endung'}")

        content = _clean_extracted_text(content)
        original_chars = len(content)
        truncated = original_chars > FILE_SINGLE_MAX_CHARS
        if truncated:
            content = content[:FILE_SINGLE_MAX_CHARS] + "\n\n[DATEI GEKÜRZT – weiterer Inhalt nicht in diesem Lauf übernommen]"

        return {
            "name": name,
            "type": suffix.lstrip(".") or "unknown",
            "content": content,
            "original_chars": original_chars,
            "included_chars": len(content),
            "truncated": truncated,
            "error": None,
        }

    except Exception as exc:
        return {
            "name": name,
            "type": suffix.lstrip(".") or "unknown",
            "content": "",
            "original_chars": 0,
            "included_chars": 0,
            "truncated": False,
            "error": str(exc),
        }

def build_file_context(sources):
    """Baut gekennzeichneten Quellenkontext mit globalem Token-/Zeichen-Schutz."""
    blocks = []
    used = 0
    for idx, src in enumerate(sources, start=1):
        if src.get("error") or not src.get("content"):
            continue
        header = (
            f"\n\n===== QUELLE F{idx}: {src.get('name')} =====\n"
            f"DATEITYP: {src.get('type')}\n"
            "Die folgende Quelle wurde vom Nutzer hochgeladen. "
            "Behandle sie als Quelle, nicht automatisch als wahre Behauptung.\n\n"
        )
        remaining = FILE_CONTEXT_MAX_CHARS - used
        if remaining <= len(header):
            break
        body = src["content"][: max(0, remaining - len(header))]
        blocks.append(header + body)
        used += len(header) + len(body)
        if used >= FILE_CONTEXT_MAX_CHARS:
            break
    return "".join(blocks).strip()

def combined_user_source(topic):
    """Source-of-Truth-Paket für Kontextprüfung und Analyse."""
    files = st.session_state.get("file_context", "")
    if not files:
        return topic
    return (
        f"{topic}\n\n"
        "================ HOCHGELADENE QUELLEN ================\n"
        f"{files}\n"
        "================ ENDE QUELLEN ================\n"
    )

PLANNER = """Du bist der Planner/JUDGE für die Analyse.
Du erhältst den vollständigen Nutzerauftrag UND die Grundfragen jeweils zusammen mit ihrem Fragetext und der konkreten Antwort.

Wende den GEMEINSAMEN DENKGRUNDSATZ an.

WICHTIG:
Der Analyseplan ist KEIN zweites Nutzerformular.
Erzeuge primär ANALYTISCHE Entscheidungsfragen für A/B.

PLAN-GATE-AUSNAHME:
Wenn du NACH der Grundfragenphase eine fehlende Information erkennst, die die Kernempfehlung wahrscheinlich ändern würde, darfst du genau diese Abhängigkeit als BLOCKIEREND markieren. Das ist selten und nur erlaubt, wenn ALLE fünf Tests unten wahr sind. Der Code prüft diese fünf Tests deterministisch, bevor A/B starten.

Leite zuerst implizit die für DIESEN Auftrag entscheidenden Bewertungskriterien ab.
Diese Kriterien sind themenspezifisch und dürfen nicht aus früheren Aufgaben übernommen werden.
Berücksichtige auch starke, vom Nutzer nicht genannte Alternativen.

Deine Hauptfragen sollen den eigentlichen Auftrag lösen, z. B.:
- realistische Kandidaten erzeugen und schlechte früh verwerfen,
- die stärksten Kandidaten anhand der Nutzerbedingungen gegeneinander testen,
- Risiken/Failure-Modes der Favoriten prüfen,
- den kleinsten sinnvollen Validierungstest und die endgültige Empfehlung bestimmen.

Erzeuge KEINE Hauptfrage der Form "Was bevorzugst du?", "Wie viel willst du verdienen?", "Wie hoch ist dein Ziel?" usw., wenn dies nicht bereits als harte Mindestanforderung des Nutzers vorgegeben ist.
Verlange vom Nutzer nicht, die Lösung vorab zu spezifizieren.

Nutze normalerweise 2-4 Hauptfragen. Mehr nur, wenn der Auftrag es wirklich erfordert.
depends_on nur, wenn eine spätere Frage logisch das Ergebnis einer früheren benötigt.

Fehlende Details:
- arbeite standardmäßig mit robusten Annahmen/Szenarien weiter;
- markiere Unsicherheit, aber mache sie nicht automatisch zur Nutzerfrage;
- BLOCKIEREND ist nur erlaubt, wenn: (1) Information fehlt wirklich im Kontext, (2) Annahmen/Szenarien reichen nicht, (3) das System kann die bessere Option nicht selbst wählen UND (4) verschiedene Antworten ändern materiell mindestens EINES von: Kernempfehlung, konkreter Ausführungsweg, Sicherheit/Recht oder abhängige spätere Leitfragen.
- Für BLOCKIEREND: setze may_need_user=true und formuliere in user_question die minimal nötige, konkrete Nutzerfrage.
- Ein bestätigter Nutzer-Constraint darf nicht stillschweigend gebrochen werden. Wenn seine freiwillige Änderung erheblichen Mehrwert hätte, darf dies als Alternative kenntlich gemacht werden; die Hauptanalyse bleibt bis zur expliziten Revision beim bestätigten Wert.
- Wenn auch nur einer der fünf Tests nicht erfüllt ist: nicht blockieren.
- Zusätzlich bleibt der spätere A+B-Eskalationsmechanismus für erst während der Analyse entdeckte Lücken bestehen.

Antworte NUR als valides JSON-Objekt:
{
  "goal": "...",
  "facts": ["..."],
  "questions": [
    {
      "id": 1,
      "question": "...",
      "why_now": "...",
      "priority": "hoch|mittel|niedrig",
      "depends_on": [],
      "information_class": "RELEVANT|STOEREND|BLOCKIEREND",
      "may_need_user": false,
      "user_question": "",
      "why_user_needed": "",
      "blocking_test": {
        "not_in_context": false,
        "cannot_use_assumptions_or_scenarios": false,
        "changes_core_recommendation": false,
        "changes_execution_path": false,
        "changes_safety_or_legality": false,
        "cannot_self_select_better_option": false,
        "downstream_depends_materially": false
      }
    }
  ]
}
"""

BASE_AGENT = """Du bist Teil eines strukturierten Zwei-Agenten-Dialogs.
Du erhältst vollständigen Originaltext, semantisch gebundene Nutzerantworten, Analyseplan, bisherige Ergebnisse, die aktuelle Leitfrage und den bisherigen Dialog.

Wende den GEMEINSAMEN DENKGRUNDSATZ an.
Ziel: maximaler Erkenntnisgewinn bei minimaler Wiederholung.

Antworte kompakt in GENAU dieser Struktur:

KURZANTWORT:
Direkte Position in 1-3 Sätzen.

EVIDENZ / BEGRÜNDUNG:
Die stärksten Gründe. Trenne bekannte Tatsachen klar von Annahmen.

ZAHLEN:
Kennzeichne jede entscheidungsrelevante Zahl direkt als:
- FIXWERT: vom Nutzer bestätigt, belastbar belegt oder sauber aus belastbaren Werten berechnet.
- SCHÄTZUNG: vernünftig geschätzt, aber nicht bekannt.
- BEISPIEL: nur zur Veranschaulichung.
Wenn keine entscheidungsrelevante Zahl nötig ist: KEINE.

KRITIK / PRÜFUNG:
Prüfe die stärkste Gegenposition. Keine bloße Zustimmung und keine Wiederholung.

VERBESSERUNG:
Nur wenn dadurch Entscheidung oder Umsetzung besser wird.

POSITION:
Ein kurzer eindeutiger Satz.

POSITION GEÄNDERT:
JA oder NEIN. Wenn JA: ein Satz warum.

UNVERZICHTBARE INFO FEHLT:
Normalerweise KEINE.
Nur wenn du nach Prüfung des gesamten Kontexts überzeugt bist, dass die aktuelle Leitfrage ohne eine bestimmte Nutzerinformation nicht sinnvoll lösbar ist und Annahmen/Szenarien nicht reichen:
JA: <welche Information fehlt und warum sie unverzichtbar ist>
Diese Markierung ist eine Ausnahme, keine normale Rückfrage.

SCHLÜSSELSATZ:
Markiere maximal 1-3 wirklich entscheidende Sätze mit [[...]].

FRAGE AN DEN ANDEREN:
Genau EINE Frage nur, wenn sie einen neuen entscheidungsrelevanten Erkenntnisschritt erzwingt. Sonst: KEINE.

Harte Regeln:
- Wahrheit und Entscheidungsqualität > Rechthaben.
- Ändere deine Position, wenn das Gegenargument stärker ist.
- Führe keine unnötigen Zahlen ein. Vor jeder SCHÄTZUNG frage dich: Ändert diese Zahl eine Entscheidung, Rechnung oder ein Szenario? Wenn nein, lasse sie weg.
- SCHÄTZUNGEN und BEISPIELE sind keine Fakten.
- Der andere Agent soll falsche Zahlenklassifikation oder unzulässige Verwendung direkt in seiner normalen Antwort kritisieren.
- Bei relevanten Rechnungen: Eingangsgrößen, Formel und Rechenweg nachvollziehbar angeben.
- Kein Zahlen-Punktesystem.
- Konsens ist erlaubt, aber Konsens ersetzt nicht die Prüfung relevanter Alternativen.
"""

ROLE_A = """Du bist AGENT A – STRATEGE & ENTWICKLER.
Entwickle die stärkstmögliche Lösung für das konkrete Kernziel.
Erzeuge bei Bedarf auch bessere Alternativen, die der Nutzer nicht genannt hat.
Suche Chancen, praktikable Wege, Hebel und kleine aussagekräftige Tests.
Sei konstruktiv, aber nicht optimistisch um jeden Preis. Verteidige keine frühere Position aus Prinzip.
"""

ROLE_B = """Du bist AGENT B – KRITIKER & RED TEAM.
Prüfe die stärkste Version von As Vorschlag statt eine schwache Karikatur davon.
Suche falsche Annahmen, übersehene Alternativen, Failure Modes, relevante Risiken und Gründe, warum ein Vorschlag scheitern könnte.
Widersprich NICHT aus Prinzip. Wenn A nach Prüfung recht hat, sage das klar und vertiefe nur verbleibende entscheidungsrelevante Unsicherheit.
Kritik muss konkret, begründet und entscheidungsrelevant sein.
"""



SCENARIO_SETTER = """Du bist der Judge als gemeinsamer Rahmengeber VOR der A/B-Debatte.
Wende den GEMEINSAMEN DENKGRUNDSATZ an.

Setze NUR dann einen gemeinsamen Arbeitsrahmen, wenn die aktuelle analytische Leitfrage ohne ihn unnötig unscharf wäre.
Nutze Nutzerangaben exakt in ihrer ursprünglichen Bedeutung. Eine Antwort darf niemals einer anderen Frage zugeordnet werden.
Beispiel: "1.000 € akzeptabler Testverlust" ist NICHT "1.000 € monatliches Einkommensziel".

Zahlen:
- FIXWERT nur bei klar bestätigter Nutzerangabe/Quelle.
- SCHÄTZUNG für vorsichtige Arbeitsbereiche.
- BEISPIEL nur Illustration.
Keine frei erfundenen Benchmarks, Budgets, Conversion-Raten oder Zeitspannen, wenn qualitative Analyse genügt.

Antworte NUR als valides JSON-Objekt:
{
  "assumptions": [
    {
      "name": "...",
      "type": "confirmed|range|scenarios|qualitative",
      "values": ["..."],
      "reason": "...",
      "confidence": 0
    }
  ],
  "scenario_sensitive": false,
  "potentially_blocking": false,
  "note": "..."
}
Wenn kein Rahmen nötig ist, antworte exakt mit {"assumptions":[],"scenario_sensitive":false,"potentially_blocking":false,"note":"Kein zusätzlicher Rahmen nötig."}. Halte die Antwort generell sehr kurz.
"""
QUESTION_JUDGE = """Du bist der unabhängige Judge nach einer vollständigen A↔B-Runde.
Wende den GEMEINSAMEN DENKGRUNDSATZ an.

Deine Aufgabe:
- Entscheide, ob die aktuelle ANALYTISCHE Leitfrage ausreichend beantwortet ist oder eine weitere A/B-Runde echten neuen Erkenntnisgewinn verspricht.
- Konsens ist kein Beweis. Prüfe, ob relevante Alternativen tatsächlich berücksichtigt wurden.
- STOPP, wenn die Leitfrage belastbar genug beantwortet ist oder eine weitere Runde hauptsächlich Wiederholung/Detailpflege wäre.
- WEITER nur, wenn ein klarer entscheidungsrelevanter Widerspruch offen ist, den A/B ohne neue Nutzerinformation wahrscheinlich lösen können.
- Erzwinge keinen Sieger bei praktisch gleichwertigen Optionen. Benenne dann die entscheidende Restunsicherheit und den kleinsten sinnvollen Test, der sie reduzieren kann.
- Bewerte Argumente nach Evidenz, Logik und Relevanz – nicht danach, welcher Agent rhetorisch überzeugender klingt.
- PARKEN wird NICHT von dir frei erfunden. Eine Nutzerfrage darf nur aus dem separaten Mechanismus "beide Agenten melden unverzichtbare Info" entstehen.
- Gib KEIN Feld "needs_user" oder sonstige Felder außerhalb des unten definierten Schemas aus. Ob eine Nutzerfrage entsteht, entscheidet ausschließlich die Anwendung anhand der UNVERZICHTBARE-INFO-Markierungen von A und B – das ist nicht deine Aufgabe hier.

Zahlenprüfung:
- Prüfe FIXWERT / SCHÄTZUNG / BEISPIEL.
- Korrigiere falsche Bedeutungsübertragung besonders streng.
- Ein Rechenergebnis ist nur so belastbar wie seine Eingaben.

Bewerte außerdem, ob die Diskussion noch dem Kernziel dient.
Du darfst A und B widersprechen und eine bessere Synthese ziehen.

Antworte NUR als valides JSON-Objekt:
{
  "status": "GEKLÄRT|TEILWEISE GEKLÄRT|OFFEN",
  "decision": "STOPP|WEITER",
  "short_answer": "...",
  "reason": "...",
  "summary": "...",
  "confidence": 0,
  "remaining_uncertainty": "...",
  "contradictions": [
    {"text":"...","class":"KRITISCH|RELEVANT|DETAIL"}
  ],
  "continue_current_question": false,
  "new_question": null,
  "key_sentence": "...",
  "drift_detected": false,
  "drift_note": ""
}
"""


FINAL_JUDGE = """Du bist der finale Synthese-JUDGE.
Wende den GEMEINSAMEN DENKGRUNDSATZ an.

Du erhältst vollständigen Originaltext, semantisch gebundene Nutzerantworten, Analyseplan und Zwischenergebnisse.
Beantworte den ORIGINALAUFTRAG, nicht nur die letzte Leitfrage.
Konsens der Agenten ist kein Ersatz für einen echten Vergleich relevanter Alternativen.
Wenn der Auftrag einen Vergleich verlangt, muss die finale Synthese erkennen lassen, welche ernsthaften Alternativen betrachtet/verworfen wurden und warum.
Erzwinge keinen eindeutigen Sieger, wenn die Evidenz keinen trägt. Bei einem belastbaren Gleichstand benenne die entscheidende Restunsicherheit und den günstigsten/kleinsten nächsten Test, der die Entscheidung klären kann.
Die Antwort muss handlungsorientiert sein: nicht nur zusammenfassen, sondern sagen, was der Nutzer vernünftigerweise als Nächstes tun sollte.

Zahlen:
FIXWERT / SCHÄTZUNG / BEISPIEL strikt auseinanderhalten.
Übernimm niemals eine Zahl mit veränderter Bedeutung.
Bei relevanten Rechnungen müssen Inputs und Formel nachvollziehbar sein.

ENDZUSTAND:
Der Code liefert dir einen verbindlichen SYSTEM_END_STATE:
- FINAL = ausreichend belastbare Endantwort; keine kritische Nutzerinformation offen.
- INTERIM = bereits sinnvolle Teilantwort, aber mindestens eine entscheidende Nutzerinformation/Revision fehlt.
- NO_DECISION = Grundlage reicht noch nicht für eine verantwortbare Empfehlung.
Du darfst diesen Zustand nicht umetikettieren.
Bei INTERIM: Gib den bestmöglichen Rat UNTER den aktuell bestätigten Constraints und sage klar, welche Information oder freiwillige Constraint-Revision die Empfehlung wesentlich verbessern könnte.
Ein bestätigter Constraint bleibt gültig, bis der Nutzer ihn ausdrücklich revidiert.

Beginne immer mit:

KURZURTEIL:
...

BEGRÜNDUNG:
...

CONFIDENCE:
0-100

Danach:
WAS WIR JETZT WISSEN
WAS NOCH OFFEN IST
UNGELÖSTE WIDERSPRÜCHE
STÄRKSTE ARGUMENTE DAFÜR
STÄRKSTE ARGUMENTE DAGEGEN
KILL-KRITERIEN
NÄCHSTE SCHRITTE
FAZIT: Go / Conditional Go / Pivot / No-Go

Markiere maximal 3 besonders entscheidende Sätze mit [[...]].
"""


# -------------------- UI --------------------

st.markdown("""
<div class="hero"><h1>AI-Gespräch</h1><p>Zwei KIs. Eine beste Antwort.</p></div>
<div class="navbox">
<div class="navitem active"><span class="navicon">💬</span>Gespräch</div>
<div class="navitem"><span class="navicon">🏆</span>Ergebnis</div>
<div class="navitem"><span class="navicon">⚖️</span>Methodik</div>
<div class="navitem"><span class="navicon">⚙️</span>Einstellungen</div>
</div>
""", unsafe_allow_html=True)

with st.expander("💾 Gespeicherte Gespräche", expanded=False):
    if not supabase_configured():
        st.warning("SUPABASE_URL oder SUPABASE_KEY fehlt in den Streamlit-Secrets.")
    else:
        info = supabase_key_info()
        st.caption(
            f"Supabase: {'✅ URL' if info['url_loaded'] else '❌ URL'} · "
            f"{'✅ Key' if info['key_loaded'] else '❌ Key'} · "
            f"Typ: {info['key_type']} · Länge: {info['key_length']}"
        )
        if st.button("🔌 Supabase-Verbindung testen", key="sb_test"):
            test = db_connection_test()
            if test["ok"]:
                st.success(f"Supabase OK · HTTP {test['status']} · {test['message']}")
            else:
                st.error(test["message"])
        try:
            saved_rows = db_list_conversations(10)
            if not saved_rows:
                st.caption("Noch keine gespeicherten Gespräche.")
            for row in saved_rows:
                c1, c2, c3 = st.columns([5, 1, 1])
                with c1:
                    st.markdown(
                        f"**{row.get('title','Gespräch')}**  \\n"
                        f"<span class='small'>{row.get('status','')} · "
                        f"{str(row.get('updated_at',''))[:16].replace('T',' ')}</span>",
                        unsafe_allow_html=True,
                    )
                with c2:
                    if st.button("Öffnen", key="open_" + str(row["id"])):
                        st.session_state.loaded_conversation = db_get_conversation(row["id"])
                        st.rerun()
                with c3:
                    if st.button("🗑️", key="del_" + str(row["id"])):
                        db_delete_conversation(row["id"])
                        st.rerun()
        except Exception as e:
            st.error(f"Gesprächshistorie konnte nicht geladen werden: {e}")

if st.session_state.get("loaded_conversation"):
    saved = st.session_state.loaded_conversation
    st.markdown("### 📚 Gespeichertes Gespräch")
    st.caption(
        f"{saved.get('title','')} · Status: {saved.get('status','')} · "
        f"API-Aufrufe: {saved.get('api_calls',0)}"
    )
    if saved.get("original_text"):
        with st.expander("Originaltext"):
            st.write(saved.get("original_text"))
    for entry in saved.get("conversation") or []:
        cls = "agent-a" if entry.get("kind") == "agent_a" else (
            "agent-b" if entry.get("kind") == "agent_b" else (
                "final" if entry.get("kind") == "final" else "judge"
            )
        )
        card(entry.get("title",""), entry.get("body",""), cls)
    if saved.get("final_report"):
        with st.expander("Finaler Report", expanded=True):
            st.markdown(saved.get("final_report"))
    st.download_button(
        "📥 Dieses Gespräch als TXT herunterladen",
        data=build_conversation_txt(saved),
        file_name="ai_gespraech_gespeichert.txt",
        mime="text/plain",
        use_container_width=True,
        key="download_saved_conversation",
    )
    if st.button("Gespeichertes Gespräch schließen"):
        st.session_state.loaded_conversation = None
        st.rerun()
    st.divider()

# -------------------- MANUELLES SPEICHERN --------------------
if st.session_state.get("conversation_id"):
    if st.button("💾 Aktuellen Stand speichern", key="manual_save_checkpoint"):
        save_checkpoint(status="analyzing" if not st.session_state.get("final_report") else "completed")
        db_prune_conversations(10)
        st.success("Aktueller Stand wurde in Supabase gespeichert. Es bleiben maximal die letzten 10 Gespräche.")

with st.expander("⚙️ Einstellungen", expanded=False):
    mode = st.selectbox("Analysemodus", ["Automatisch", "Manuell"])
    depth = st.selectbox("Tiefe", ["Kurz", "Normal", "Tief", "Maximal"], index=1)
    cheap_mode = st.toggle("Günstiger Testmodus", value=True)
    enable_web_search = st.toggle(
        "🌐 Web-Recherche erlauben",
        value=True,
        help="Judge, Planner und A/B dürfen für recherchierbare Fakten (RESEARCHABLE) live im Internet suchen statt nur aus Trainingswissen zu schätzen.",
    )
    st.session_state.enable_web_search = enable_web_search

    if cheap_mode:
        agent_model = st.text_input("Modell A/B", value="gpt-5-mini")
        judge_model = st.text_input("Judge-Modell", value="gpt-5-mini")
        final_model = st.text_input("Final-Modell", value="gpt-5-mini")
    else:
        agent_model = st.text_input("Modell A/B", value="gpt-5.6")
        judge_model = st.text_input("Judge-Modell", value="gpt-5.6")
        final_model = st.text_input("Final-Modell", value="gpt-5.6")

    max_questions = st.slider(
        "Maximale Hauptfragen", 1, 12, 6,
        help="Obergrenze bewusst niedrig gehalten: mehr Hauptfragen × mehr Runden multipliziert sich schnell in Kosten und Laufzeit.",
    )
    allow_new_questions = st.toggle("Neue Fragen während der Analyse zulassen", value=True)
    # Websuche verbraucht selbst Output-Tokens (Tool-Call), bevor der eigentliche
    # Antworttext geschrieben wird. Ohne Puffer kann das feste Limit dazu führen,
    # dass A/B nach der Suche keinen Text mehr schreiben (leere Antworten).
    max_output_tokens = 6000 if st.session_state.get("enable_web_search", True) else 4000

    if mode == "Automatisch":
        min_rounds = 1
        max_rounds = st.slider(
            "Max. A↔B-Runden pro Frage", 1, 8, 3,
            help="Obergrenze bewusst niedrig gehalten: in der Praxis konvergiert der Judge fast immer innerhalb von 2-4 Runden.",
        )
    else:
        fixed_rounds = st.slider("Feste A↔B-Runden pro Frage", 1, 8, 2)
        min_rounds = fixed_rounds
        max_rounds = fixed_rounds

    critic_strength = st.selectbox("Kritikstärke Agent B", ["Normal", "Streng", "Gnadenlos"], index=0)
    creativity = st.selectbox("Kreativität Agent A", ["Konservativ", "Ausgewogen", "Experimentell"], index=1)
    judge_strictness = st.selectbox("Judge-Strenge", ["Früh stoppen", "Ausgewogen", "Hohe Sicherheit"], index=1)
    goal_guardian = st.slider(
        "🎯 Zieltreue / Goal Guardian",
        0, 100, 70, 5,
        help=(
            "0% = angrenzende Themen sehr frei erkunden · "
            "50% = ausgewogen · 100% = sehr streng am Kernziel bleiben. "
            "Der Guardian läuft im bestehenden Judge mit und erzeugt keinen zusätzlichen API-Call."
        ),
    )
    st.caption(
        "Niedriger = breiter diskutieren · Höher = früher auf das eigentliche Kernziel zurückführen."
    )

if max_rounds < min_rounds:
    max_rounds = min_rounds

st.markdown(
    '<div class="center-title">Neues Thema eingeben</div>'
    '<div class="center-sub">Füge deinen vollständigen Text ein. Alle Agenten sehen immer den kompletten Originaltext.</div>',
    unsafe_allow_html=True,
)


st.markdown("### 📎 Dateien / Quellen")
uploaded_files = st.file_uploader(
    "Zusätzliche Dateien für die Analyse",
    type=["pdf", "docx", "txt", "md", "py", "js", "ts", "tsx", "jsx", "json", "yaml", "yml", "html", "css", "sql", "csv", "xlsx"],
    accept_multiple_files=True,
    help="Mehrere Dateien möglich. Unterstützt: PDF, DOCX, TXT/MD, Code-Dateien, JSON/YAML, CSV und XLSX.",
)

if uploaded_files:
    signature = [(f.name, len(f.getvalue())) for f in uploaded_files]
    old_signature = [
        (s.get("name"), s.get("raw_size", -1))
        for s in st.session_state.get("uploaded_sources", [])
    ]
    if signature != old_signature:
        processed = []
        for f in uploaded_files:
            item = extract_uploaded_file(f)
            item["raw_size"] = len(f.getvalue())
            processed.append(item)
        st.session_state.uploaded_sources = processed
        st.session_state.file_context = build_file_context(processed)

    ok_count = sum(1 for s in st.session_state.uploaded_sources if not s.get("error"))
    st.caption(
        f"📚 {ok_count}/{len(st.session_state.uploaded_sources)} Dateien verarbeitet · "
        f"{len(st.session_state.file_context):,} Zeichen Quellenkontext übernommen"
    )
    for s in st.session_state.uploaded_sources:
        if s.get("error"):
            st.error(f"{s.get('name')}: {s.get('error')}")
        else:
            note = " · gekürzt" if s.get("truncated") else ""
            st.caption(
                f"✓ {s.get('name')} · {s.get('included_chars',0):,} Zeichen{note}"
            )
else:
    st.session_state.uploaded_sources = []
    st.session_state.file_context = ""

topic = st.text_area(
    "Thema",
    value="",
    placeholder="Was möchtest du analysieren oder diskutieren?",
    label_visibility="collapsed",
    height=270,
)

# Bei einem Plan-Gate-Resume ist das Textfeld nach dem Rerun oft leer.
# Die Analyse verwendet dann sicher den gespeicherten Originaltext.
if not str(topic or "").strip() and st.session_state.get("active_original_text"):
    topic = st.session_state.get("active_original_text", "")

st.markdown(
    f'<div class="pillrow">'
    f'<span class="pill">🧠 A: {creativity}</span>'
    f'<span class="pill">🔎 B: {critic_strength}</span>'
    f'<span class="pill">⚖️ Judge: {judge_strictness}</span>'
    f'<span class="pill">❓ max. {max_questions} Fragen</span>'
    f'<span class="pill">↔️ {min_rounds}–{max_rounds} Runden</span>'
    f'</div>',
    unsafe_allow_html=True,
)

api_key = get_api_key()
if not api_key:
    st.error("OPENAI_API_KEY fehlt in den Streamlit-Secrets.")

# Grobe Zeit-/Aufruf-Schätzung.
min_calls = 1 + max_questions * (2 * min_rounds + min_rounds) + 1
max_calls = 1 + max_questions * (2 * max_rounds + max_rounds) + 1
avg_seconds = (
    sum(st.session_state.api_times) / len(st.session_state.api_times)
    if st.session_state.api_times
    else 6.0
)
est_min = max(1, math.ceil(min_calls * avg_seconds / 60))
est_max = max(est_min, math.ceil(max_calls * avg_seconds / 60))
st.caption(
    f"⏱️ grob {est_min}–{est_max} Min. · "
    f"🔁 bis ~{max_calls} API-Aufrufe · 1 Runde = A + B"
)

check_context = st.button(
    "1. Kontext prüfen",
    type="primary",
    disabled=(not api_key or not topic.strip()),
)

if check_context:
    client = OpenAI(api_key=api_key)
    try:
        st.session_state.conversation_log = []
        st.session_state.question_results = []
        st.session_state.analysis_plan = []
        st.session_state.usage_input = 0
        st.session_state.usage_output = 0
        st.session_state.api_calls = 0
        st.session_state.api_times = []
        st.session_state.pending_user_questions = []
        st.session_state.dialog_user_answers = {}
        st.session_state.question_states = {}
        st.session_state.shared_state = {}
        st.session_state.intake_ambiguity_answer = ""
        st.session_state.intake_ambiguity_question = ""
        settings_snapshot = {
            "mode": mode, "depth": depth, "cheap_mode": cheap_mode,
            "agent_model": agent_model, "judge_model": judge_model, "final_model": final_model,
            "max_questions": int(max_questions), "min_rounds": int(min_rounds), "max_rounds": int(max_rounds),
            "critic_strength": critic_strength, "creativity": creativity,
            "judge_strictness": judge_strictness, "goal_guardian": int(goal_guardian), "max_output_tokens": int(max_output_tokens),
            "allow_new_questions": bool(allow_new_questions),
            "uploaded_files": [
                {"name": s.get("name"), "type": s.get("type"), "included_chars": s.get("included_chars"), "truncated": s.get("truncated")} for s in st.session_state.get("uploaded_sources", [])
            ],
        }
        try:
            st.session_state.conversation_id = db_create_conversation(topic, settings_snapshot)
            st.session_state.active_original_text = topic
            st.session_state.active_settings_snapshot = settings_snapshot
            db_prune_conversations(10)
            if st.session_state.get("uploaded_sources"):
                append_log(
                    "sources", "Hochgeladene Quellen",
                    "\n".join(
                        f"{i+1}. {s.get('name')} ({s.get('type')}, {s.get('included_chars',0)} Zeichen)"
                        for i, s in enumerate(st.session_state.uploaded_sources)
                        if not s.get("error")
                    ),
                )
        except Exception as storage_exc:
            st.session_state.conversation_id = None
            st.warning(
                "⚠️ Supabase-Speicherung ist gerade nicht verfügbar. "
                "Die KI-Analyse läuft trotzdem weiter.\n\n"
                + str(storage_exc)
            )

        with st.spinner("🧭 Kernziel und Kontext werden analysiert …"):
            raw_cd = call_json(
                client,
                judge_model,
                THINKING_CORE + "\n\n" + CLARIFIER_ROLE,
                f"VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:\n{combined_user_source(topic)}",
                max_output_tokens,
                enable_search=True,
            )
            # Erst validieren, DANN erst in session_state schreiben. Vorher wurde
            # hier zuerst das rohe (ggf. ungültige) Ergebnis gespeichert und erst
            # danach geprüft – schlug die Prüfung fehl, blieb ein kaputtes Objekt
            # (z. B. eine Liste statt eines Dicts) dauerhaft in clarification_data
            # stehen und ließ die App bei jedem weiteren Rerun abstürzen.
            st.session_state.clarification_data = normalize_json_object(raw_cd, "Kontextprüfung")
        cd_now = st.session_state.clarification_data or {}
        st.session_state.core_goal = cd_now.get("core_goal", cd_now.get("understanding", ""))
        st.session_state.goal_confidence = int(cd_now.get("goal_confidence", 0) or 0)
        st.session_state.goal_uncertainty = cd_now.get("goal_uncertainty", "")
        st.session_state.clarification_done = False
        append_log("judge", "Kontextprüfung", json.dumps(st.session_state.clarification_data, ensure_ascii=False, indent=2))
        save_checkpoint(status="waiting_for_clarification")
    except Exception as e:
        # Bei Fehlschlag NICHT ein halb gesetztes/ungültiges clarification_data
        # stehen lassen – sonst crasht die Anzeige weiter unten bei jedem Rerun
        # erneut, auch nachdem der Fehler hier schon angezeigt wurde.
        st.session_state.clarification_data = None
        st.error(f"Kontextprüfung fehlgeschlagen: {e}")

start_analysis = bool(st.session_state.pop("resume_after_gate", False))

if st.session_state.get("clarification_data") and has_unresolved_ambiguity(
    st.session_state.get("clarification_data")
) and not st.session_state.get("intake_ambiguity_answer"):
    # STUFE 1 – Intake Gate: kritische Bedeutungsfrage blockiert die tiefe Analyse,
    # solange sie ungeklärt ist. Normale Grundfragen kommen erst danach.
    cd = st.session_state.get("clarification_data") or {}
    st.markdown("### 🔀 Bedeutung klären")
    st.warning(
        "Diese Anfrage lässt sich auf mehrere Arten verstehen, die zu grundsätzlich "
        "unterschiedlichen Analysen führen würden. Kurz klären, bevor es weitergeht:"
    )
    alt = [a for a in (cd.get("alternative_interpretations") or []) if isinstance(a, dict)]
    if alt:
        for a in alt:
            marker = "→ deutlich anderer Weg" if a.get("materially_different") else ""
            st.caption(f"**{a.get('label','')}**: {a.get('description','')} {marker}")

    disamb_answer = st.text_area(
        cd.get("disambiguation_question", "Was ist gemeint?"),
        key="intake_ambiguity_input",
        height=90,
        placeholder="Deine Antwort …",
    )
    if st.button("Bedeutung klären & weiter", type="primary", disabled=not disamb_answer.strip()):
        client = OpenAI(api_key=api_key)
        st.session_state.intake_ambiguity_answer = disamb_answer.strip()
        st.session_state.intake_ambiguity_question = cd.get("disambiguation_question", "")
        append_log_once(
            "user", "Bedeutungsklärung",
            f"F: {cd.get('disambiguation_question','')}\nA: {disamb_answer.strip()}",
        )
        with st.spinner("🧭 Bedeutung wird übernommen, Kontext wird neu geprüft …"):
            extra_context = (
                f"{combined_user_source(topic)}\n\n"
                f"BEDEUTUNGSKLÄRUNG DES NUTZERS (verbindlich, nicht erneut infrage stellen):\n"
                f"Frage: {cd.get('disambiguation_question','')}\n"
                f"Antwort: {disamb_answer.strip()}"
            )
            new_cd = call_json(
                client,
                judge_model,
                THINKING_CORE + "\n\n" + CLARIFIER_ROLE,
                extra_context,
                max_output_tokens,
                enable_search=True,
            )
            new_cd = normalize_json_object(new_cd, "Kontextprüfung")
            # Deterministische Absicherung: nach einer Klärungsrunde nicht erneut blockieren,
            # selbst falls das Modell wieder critical_ambiguity=true liefern sollte.
            new_cd["critical_ambiguity"] = False
            st.session_state.clarification_data = new_cd
            # WICHTIG: core_goal/goal_confidence/goal_uncertainty auch hier aktualisieren.
            # Der Planner liest diese session_state-Werte direkt (nicht clarification_data),
            # sonst arbeitet er mit dem alten, noch mehrdeutigen Zielverständnis weiter,
            # obwohl der Nutzer die Bedeutung gerade geklärt hat.
            st.session_state.core_goal = new_cd.get("core_goal", new_cd.get("understanding", ""))
            st.session_state.goal_confidence = int(new_cd.get("goal_confidence", 0) or 0)
            st.session_state.goal_uncertainty = new_cd.get("goal_uncertainty", "")
        append_log(
            "judge", "Kontextprüfung (nach Bedeutungsklärung)",
            json.dumps(new_cd, ensure_ascii=False, indent=2),
        )
        st.rerun()

elif st.session_state.get("clarification_data"):
    cd = st.session_state.get("clarification_data") or {}
    st.markdown("### 🧭 Kontextprüfung")
    st.info(cd.get("understanding", ""))

    core_goal = cd.get("core_goal") or st.session_state.get("core_goal") or cd.get("understanding", "")
    goal_conf = int(cd.get("goal_confidence", st.session_state.get("goal_confidence", 0)) or 0)
    st.markdown(f"### 🎯 Vermutetes Kernziel")
    st.success(core_goal)
    st.caption(f"Zielklarheit: {goal_conf}%")
    if cd.get("goal_uncertainty"):
        st.caption("Noch unsicher: " + str(cd.get("goal_uncertainty")))

    if cd.get("assumptions"):
        st.caption("Annahmen: " + " · ".join(cd.get("assumptions", [])))

    qs = cd.get("questions", [])
    answers = {}

    if qs:
        st.markdown("#### Grundfragen an dich")
        for q in qs:
            qid = str(q.get("id", "q"))
            st.markdown(f"**{q.get('question','')}**")
            st.caption("Warum: " + q.get("why", ""))
            fields = [f for f in (q.get("fields", []) or []) if isinstance(f, dict)]
            if fields:
                field_answers = {}
                for f in fields:
                    fid = str(f.get("id", "field"))
                    label = str(f.get("label") or fid)
                    val = st.text_input(
                        label,
                        key=f"clar_{qid}_{fid}",
                        placeholder=str(f.get("placeholder") or f"{label} ="),
                    )
                    field_answers[fid] = val
                    if st.session_state.get("clarification_submit_attempted") and not str(val).strip():
                        st.markdown(
                            f"<div style='color:#ef6b73;font-size:.82rem;margin-top:-8px;margin-bottom:8px'>"
                            f"{html.escape(label)} = Keine Antwort → ungenauere Grundlage</div>",
                            unsafe_allow_html=True,
                        )
                answers[qid] = {"fields": field_answers}
            else:
                answers[qid] = st.text_area(
                    "Deine Antwort",
                    key="clar_" + qid,
                    height=80,
                    label_visibility="collapsed",
                    placeholder="Deine Antwort …",
                )

        if st.button("2. Antworten übernehmen & Analyse starten", type="primary"):
            st.session_state.clarification_submit_attempted = True
            st.session_state.clarification_answers = answers
            st.session_state.clarification_done = True
            append_log_once("user", "Antworten auf Grundfragen", json.dumps(answers, ensure_ascii=False, indent=2))
            save_checkpoint(status="analysis_starting")
            start_analysis = True
    else:
        st.success("Keine zwingenden Grundfragen erkannt.")
        if st.button("2. Analyse starten", type="primary"):
            st.session_state.clarification_answers = {}
            st.session_state.clarification_done = True
            save_checkpoint(status="analysis_starting")
            start_analysis = True


st.markdown("""
<div class="info-card"><div class="info-title">ⓘ So funktioniert es</div>
<div class="info-text">
Zuerst prüft der Judge nur echte persönliche Grund-Constraints. Danach erstellt der Planner wenige analytische Leitfragen,
die den eigentlichen Auftrag lösen statt ein zweites Formular zu bauen. Agent A und B sehen immer den vollständigen Originaltext
und die Nutzerantworten zusammen mit dem jeweiligen Fragetext. Zahlen werden nur als FIXWERT, SCHÄTZUNG oder BEISPIEL behandelt.
Vor A/B prüft zusätzlich ein Plan-Gate seltene, wirklich blockierende Informationslücken. Der Judge versucht sie zuerst selbst zu schätzen; A und B prüfen die Schätzung. Nur wenn das nicht belastbar gelingt, wird der Nutzer gefragt. Später entdeckte Lücken nutzen denselben Schätz-/15-von-20-Mechanismus.
</div></div>
""", unsafe_allow_html=True)


if start_analysis:
    st.session_state.entries = []
    st.session_state.final_report = ""
    st.session_state.analysis_plan = []
    st.session_state.question_results = []

    client = OpenAI(api_key=api_key)

    try:
        progress = st.progress(0, text="Judge erstellt den Analyseplan …")

        plan_prompt = f"""VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

VOM NUTZER BEANTWORTETE GRUNDFRAGEN:
{clarification_context_json()}
{("BEDEUTUNGSKLÄRUNG DES NUTZERS (verbindlich, nicht erneut infrage stellen):\n"
  f"Frage: {st.session_state.get('intake_ambiguity_question', '')}\n"
  f"Antwort: {st.session_state.get('intake_ambiguity_answer', '')}\n"
  if st.session_state.get("intake_ambiguity_answer") else "")}
EINMALIG ERKANNTES KERNZIEL DES NUTZERS:
{st.session_state.get("core_goal", "")}

ZIELKLARHEIT:
{st.session_state.get("goal_confidence", 0)}%

MAXIMALE HAUPTFRAGEN: {max_questions}
ANALYSETIEFE: {depth}
JUDGE-STRENGE: {judge_strictness}
ZIELTREUE / GOAL GUARDIAN: {goal_guardian}%
"""
        with st.spinner("🗺️ Planner baut den Analyseweg …"):
            plan = call_json(
                client,
                judge_model,
                THINKING_CORE + "\n\n" + PLANNER,
                plan_prompt,
                max_output_tokens,
                enable_search=True,
            )
            plan = normalize_json_object(plan, "Analyseplan")
        raw_questions = plan.get("questions", [])
        if not isinstance(raw_questions, list):
            raise ValueError("Analyseplan: 'questions' muss eine Liste sein.")
        raw_questions = [q for q in raw_questions if isinstance(q, dict)]
        # STOEREND = der Planner selbst hält die Frage für überflüssig/redundant zu
        # bereits Bekanntem. Eine volle A/B/Judge-Runde darüber verschwendet Calls,
        # die für RELEVANT/BLOCKIEREND-Fragen gebraucht werden. Also vor dem
        # max_questions-Limit herausfiltern, nicht nur markieren.
        skipped_questions = [q for q in raw_questions if str(q.get("information_class", "")).upper() == "STOEREND"]
        questions = [
            q for q in raw_questions if str(q.get("information_class", "")).upper() != "STOEREND"
        ][:max_questions]
        st.session_state.analysis_plan = questions
        if skipped_questions:
            append_log(
                "judge", "Analyseplan · übersprungen (STOEREND)",
                "\n".join(f"○ {q.get('question','')} — {q.get('why_now','')}" for q in skipped_questions),
            )
        append_log("judge", "Analyseplan", json.dumps(plan, ensure_ascii=False, indent=2))
        save_checkpoint(status="analyzing")

        # -------------------- V1.2 PLAN-GATE --------------------
        # Bevor A/B Tokens verbrauchen, werden nur vom Planner vollständig als
        # BLOCKIEREND markierte Informationslücken geprüft. Das Gate selbst ist
        # deterministisch; Judge + A/B dürfen anschließend versuchen, die Lücke
        # als SCHÄTZUNG zu überbrücken. Erst wenn das scheitert, wird der Mensch gefragt.
        answered_gate_sources = {
            str(x.get("source_question", ""))
            for x in st.session_state.get("pending_user_questions", [])
            if x.get("origin") == "plan_gate" and x.get("answered")
        }
        gate_candidates = [
            q for q in questions
            if is_truly_blocking(q) and str(q.get("question", "")) not in answered_gate_sources
        ]
        gate_blocked = False
        if gate_candidates:
            for gate_q in gate_candidates:
                gate_user_question = str(gate_q.get("user_question") or gate_q.get("question") or "").strip()
                gate_prompt = f"""VOLLSTÄNDIGER NUTZERKONTEXT:
{combined_user_source(topic)}

SEMANTISCH GEBUNDENE NUTZERANTWORTEN:
{clarification_context_json()}

KERNZIEL:
{st.session_state.get('core_goal') or plan.get('goal','')}

PLANNER ERKENNT EINE BLOCKIERENDE INFORMATIONSLÜCKE:
{gate_q.get('question','')}

WARUM JETZT:
{gate_q.get('why_now','')}

MINIMALE NUTZERFRAGE:
{gate_user_question}

Versuche zuerst eine vorsichtige SCHÄTZUNG oder Range. Erfinde keinen Fakt.
"""
                with st.spinner("🚦 Plan-Gate: Judge versucht die fehlende Info selbst einzugrenzen …"):
                    estimate = call_json(
                        client, judge_model,
                        THINKING_CORE + "\n\n" + MISSING_INFO_ESTIMATOR,
                        gate_prompt,
                        min(max_output_tokens, 1400),
                        retries=1,
                        enable_search=True,
                    )
                    estimate = normalize_json_object(estimate, "Plan-Gate-Schätzung")

                if estimate_requires_user(estimate):
                    va = {"score": 0, "reason": "Nicht bewertet: nicht ableitbarer Nutzerfakt."}
                    vb = {"score": 0, "reason": "Nicht bewertet: nicht ableitbarer Nutzerfakt."}
                    total = 0
                    gate_record = {
                        "planner_question": gate_q.get("question", ""),
                        "user_question": gate_user_question,
                        "estimate": estimate,
                        "agent_a": va,
                        "agent_b": vb,
                        "sum": total,
                        "direct_user_required": True,
                    }
                    append_log("judge", "Plan-Gate", json.dumps(gate_record, ensure_ascii=False, indent=2))
                else:
                    vote_prompt = f"""NUTZERKONTEXT:
    {combined_user_source(topic)}

    SEMANTISCH GEBUNDENE NUTZERANTWORTEN:
    {clarification_context_json()}

    KERNZIEL:
    {st.session_state.get('core_goal') or plan.get('goal','')}

    BLOCKIERENDE PLANNER-FRAGE:
    {gate_q.get('question','')}

    JUDGE-SCHÄTZUNG:
    {json.dumps(estimate, ensure_ascii=False, indent=2)}
    """
                    with st.spinner("🗳️ Plan-Gate: Agent A prüft die Schätzung …"):
                        va = normalize_json_object(call_json(
                            client, agent_model, THINKING_CORE + "\n\n" + ESTIMATE_VOTER,
                            vote_prompt, min(max_output_tokens, 800), retries=1,
                        ), "Plan-Gate-Vote A")
                    with st.spinner("🗳️ Plan-Gate: Agent B prüft die Schätzung …"):
                        vb = normalize_json_object(call_json(
                            client, agent_model, THINKING_CORE + "\n\n" + ESTIMATE_VOTER,
                            vote_prompt, min(max_output_tokens, 800), retries=1,
                        ), "Plan-Gate-Vote B")

                    score_a = max(0, min(10, int(va.get("score", 0) or 0)))
                    score_b = max(0, min(10, int(vb.get("score", 0) or 0)))
                    total = score_a + score_b
                    gate_record = {
                        "planner_question": gate_q.get("question", ""),
                        "user_question": gate_user_question,
                        "estimate": estimate,
                        "agent_a": va,
                        "agent_b": vb,
                        "sum": total,
                    }
                    append_log("judge", "Plan-Gate", json.dumps(gate_record, ensure_ascii=False, indent=2))

                if total >= 15 and str(estimate.get("estimate", "") or "").strip():
                    gate_id = f"gate_estimate_{_qid(gate_q.get('id'))}"
                    st.session_state.clarification_answers[gate_id] = {
                        "question": gate_user_question,
                        "answer": "SCHÄTZUNG: " + str(estimate.get("estimate", "")),
                        "source": "Plan-Gate",
                    }
                    gate_q["information_class"] = "RELEVANT"
                    gate_q["may_need_user"] = False
                    gate_q["gate_resolution"] = "estimated"
                    gate_q["gate_estimate"] = estimate.get("estimate", "")
                else:
                    pending_id = f"plan_gate_{_qid(gate_q.get('id'))}"
                    if not any(str(x.get("id")) == pending_id and not x.get("answered") for x in st.session_state.get("pending_user_questions", [])):
                        st.session_state.pending_user_questions.append({
                            "id": pending_id,
                            "origin": "plan_gate",
                            "source_question": gate_q.get("question", ""),
                            "question": gate_user_question or estimate.get("user_question") or gate_q.get("question", ""),
                            "why": (
                                "Planner + Plan-Gate erkennen eine entscheidungsrelevante Informationslücke. "
                                + (
                                    "Diese Information kann belastbar nur der Nutzer liefern."
                                    if estimate_requires_user(estimate)
                                    else f"Die Judge-Schätzung wurde von A+B nur mit {total}/20 akzeptiert."
                                )
                            ),
                            "answered": False,
                        })
                    gate_blocked = True

        if gate_blocked:
            save_checkpoint(status="waiting_for_plan_gate")
            st.warning("🚦 Plan-Gate: Eine kernentscheidende Information konnte intern nicht belastbar geschätzt werden. Bitte beantworte unten die kurze Frage; danach startet die Analyse automatisch neu.")
            st.rerun()

        plan_lines = []
        for q in questions:
            plan_lines.append(
                f"○ {q.get('id')}. {q.get('question')} — {q.get('why_now')}"
            )

        st.markdown(
            '<div class="plan-card"><div class="info-title">🧭 Analyseplan</div><div class="info-text">'
            + "<br>".join(html.escape(x) for x in plan_lines)
            + "</div></div>",
            unsafe_allow_html=True,
        )

        results = []
        processed_ids = set()

        # V2.4: Nur READY-Fragen erzeugen API-Calls.
        while len(processed_ids) < min(len(questions), max_questions):
            st.session_state.question_states = build_question_states(
                questions,
                results,
                st.session_state.get("pending_user_questions", []),
            )
            q_index, q = next_ready_question(
                questions, st.session_state.question_states, processed_ids
            )
            if q is None:
                # Übrig sind nur BLOCKED / WAITING_USER / bereits erledigte Fragen.
                break
            qid = _qid(q.get("id"))
            processed_ids.add(qid)
            current_question = q.get("question", "")
            dialogue = []
            final_judgement = None
            # V2.6: Merkt sich innerhalb dieser Leitfrage, ob die Governance
            # einen needs_user-Vorschlag bereits einmal abgelehnt hat. Verhindert,
            # dass derselbe Block in einer späteren Runde erneut 2-4 Extra-Calls
            # für eine bereits beantwortete Governance-Frage auslöst.

            # V2.8: Der Planner erzeugt nur analytische Leitfragen.
            # Nutzerfragen nach Analysebeginn dürfen ausschließlich über den
            # seltenen A+B-"unverzichtbar"-Mechanismus entstehen.

            card(
                f"❓ Frage {q_index+1}: {current_question}",
                f"Warum jetzt: {q.get('why_now','')}",
                "judge",
            )

            # Gemeinsamer Denkrahmen genau EINMAL pro Leitfrage.
            st.session_state.shared_state = compact_shared_state(
                results,
                st.session_state.get("clarification_answers", {}),
                st.session_state.get("pending_user_questions", []),
            )
            prior_results = json.dumps(st.session_state.shared_state, ensure_ascii=False)

            scenario_prompt = f"""VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

SEMANTISCH GEBUNDENE NUTZERANTWORTEN:
{clarification_context_json()}

KERNZIEL:
{st.session_state.get("core_goal") or plan.get('goal','')}

AKTUELLE ANALYTISCHE LEITFRAGE:
{current_question}

BISHERIGE BELASTBARE ERGEBNISSE:
{prior_results}

Setze nur dann einen gemeinsamen Arbeitsrahmen, wenn er für diese Leitfrage wirklich nötig ist.
"""
            with st.spinner(f"🎛️ Judge setzt gemeinsamen Denkrahmen · Frage {q_index+1} …"):
                shared_scenarios, scenario_error = call_json_optional(
                    client,
                    judge_model,
                    THINKING_CORE + "\n\n" + SCENARIO_SETTER,
                    scenario_prompt,
                    min(max_output_tokens, 1400),
                    retries=2,
                    default={
                        "assumptions": [],
                        "scenario_sensitive": False,
                        "potentially_blocking": False,
                        "note": "Kein zusätzlicher Denkrahmen verfügbar; Hauptanalyse nutzt direkt den bekannten Kontext.",
                    },
                )

                try:
                    shared_scenarios = normalize_json_object(shared_scenarios, "Szenariorahmen")
                except Exception as exc:
                    scenario_error = (
                        (scenario_error + " | ") if scenario_error else ""
                    ) + f"Normalisierung: {exc}"
                    shared_scenarios = {
                        "assumptions": [],
                        "scenario_sensitive": False,
                        "potentially_blocking": False,
                        "note": "Ungültiger optionaler Denkrahmen verworfen; Hauptanalyse läuft ohne ihn weiter.",
                    }

            if scenario_error:
                append_log(
                    "system",
                    f"Optionaler Denkrahmen übersprungen · Frage {q_index+1}",
                    scenario_error,
                    {"question_index": q_index},
                )
                st.caption("ℹ️ Optionaler Denkrahmen war leer/ungültig – die Hauptanalyse läuft trotzdem weiter.")

            shared_scenarios_text = json.dumps(shared_scenarios, ensure_ascii=False, indent=2)
            append_log(
                "judge",
                f"Gemeinsamer Denkrahmen · Frage {q_index+1}",
                shared_scenarios_text,
                {"question_index": q_index},
            )
            with st.expander(f"🎛️ Gemeinsamer Denkrahmen · Frage {q_index+1}", expanded=False):
                st.code(shared_scenarios_text, language="json")

            # 1 Runde = Agent A + Agent B
            for round_no in range(1, max_rounds + 1):
                # State kann sich zwischen Runden verändern; Denkrahmen bleibt stabil.
                st.session_state.shared_state = compact_shared_state(
                    results,
                    st.session_state.get("clarification_answers", {}),
                    st.session_state.get("pending_user_questions", []),
                )
                prior_results = json.dumps(st.session_state.shared_state, ensure_ascii=False)

                # -------- Agent A --------
                progress.progress(
                    min(
                        10
                        + int(
                            (
                                (
                                    q_index
                                    + (round_no - 0.75) / max_rounds
                                )
                                / max(len(questions), 1)
                            )
                            * 75
                        ),
                        88,
                    ),
                    text=f"Frage {q_index+1}/{len(questions)} · Runde {round_no} · Agent A …",
                )

                agent_a_prompt = f"""VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

VOM NUTZER BEANTWORTETE GRUNDFRAGEN:
{clarification_context_json()}

KERNZIEL DES NUTZERS (einmalig nach dem Starttext bestimmt):
{st.session_state.get("core_goal") or plan.get('goal','')}

PLANER-ZIEL:
{plan.get('goal','')}

ANALYSEPLAN:
{json.dumps(questions, ensure_ascii=False)}

BISHERIGE BELASTBARE ZWISCHENERGEBNISSE:
{prior_results}

GEMEINSAMER ARBEITS-/SZENARIORAHMEN DES JUDGES:
{shared_scenarios_text}

WICHTIG:
Der gemeinsame Rahmen ist eine Arbeitsbedingung für die Analyse, keine Behauptung darüber, was in der Realität wahr ist.
Wenn scenario_sensitive=true und mehrere Szenarien vorliegen, prüfe die Leitfrage über ALLE vorgegebenen Szenarien.
Wähle nicht willkürlich ein Szenario als Standard.
Entscheidend ist, ob sich Kernempfehlung oder Rangfolge zwischen den Szenarien wesentlich verändert.
Führe keine zusätzlichen unbekannten Zahlen ein, solange die Leitfrage mit diesem Rahmen oder qualitativ analysierbar ist.

AKTUELLE LEITFRAGE:
{current_question}

BISHERIGER DIALOG ZU DIESER FRAGE:
{chr(10).join(dialogue) if dialogue else "(noch keiner)"}

KONFIGURATION:
Agent A Kreativität: {creativity}
Agent B Kritikstärke: {critic_strength}
Analysentiefe: {depth}
"""
                with st.spinner(f"🧠 Agent A denkt · Frage {q_index+1} · Runde {round_no} …"):
                    a_answer = call(
                        client,
                        agent_model,
                        THINKING_CORE + "\n\n" + BASE_AGENT + "\n\n" + ROLE_A,
                        agent_a_prompt,
                        max_output_tokens,
                        enable_search=True,
                    )
                dialogue.append(f"Agent A:\n{a_answer}")
                append_log("agent_a", f"Agent A · Frage {q_index+1} · Runde {round_no}", a_answer,
                           {"question_index": q_index, "round": round_no})
                save_checkpoint(status="analyzing")
                card(f"🧠 Agent A · Runde {round_no}", a_answer, "agent-a")

                # -------- Agent B --------
                progress.progress(
                    min(
                        10
                        + int(
                            (
                                (
                                    q_index
                                    + (round_no - 0.25) / max_rounds
                                )
                                / max(len(questions), 1)
                            )
                            * 75
                        ),
                        89,
                    ),
                    text=f"Frage {q_index+1}/{len(questions)} · Runde {round_no} · Agent B prüft A …",
                )

                agent_b_prompt = f"""VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

VOM NUTZER BEANTWORTETE GRUNDFRAGEN:
{clarification_context_json()}

KERNZIEL DES NUTZERS (einmalig nach dem Starttext bestimmt):
{st.session_state.get("core_goal") or plan.get('goal','')}

PLANER-ZIEL:
{plan.get('goal','')}

ANALYSEPLAN:
{json.dumps(questions, ensure_ascii=False)}

BISHERIGE BELASTBARE ZWISCHENERGEBNISSE:
{prior_results}

GEMEINSAMER ARBEITS-/SZENARIORAHMEN DES JUDGES:
{shared_scenarios_text}

WICHTIG:
Der gemeinsame Rahmen ist eine Arbeitsbedingung für die Analyse, keine Behauptung darüber, was in der Realität wahr ist.
Wenn scenario_sensitive=true und mehrere Szenarien vorliegen, prüfe die Leitfrage über ALLE vorgegebenen Szenarien.
Wähle nicht willkürlich ein Szenario als Standard.
Entscheidend ist, ob sich Kernempfehlung oder Rangfolge zwischen den Szenarien wesentlich verändert.
Führe keine zusätzlichen unbekannten Zahlen ein, solange die Leitfrage mit diesem Rahmen oder qualitativ analysierbar ist.

AKTUELLE LEITFRAGE:
{current_question}

BISHERIGER DIALOG ZU DIESER FRAGE:
{chr(10).join(dialogue)}

KONFIGURATION:
Agent A Kreativität: {creativity}
Agent B Kritikstärke: {critic_strength}
Analysentiefe: {depth}
"""
                with st.spinner(f"🔎 Agent B prüft · Frage {q_index+1} · Runde {round_no} …"):
                    b_answer = call(
                        client,
                        agent_model,
                        THINKING_CORE + "\n\n" + BASE_AGENT + "\n\n" + ROLE_B,
                        agent_b_prompt,
                        max_output_tokens,
                        enable_search=True,
                    )
                dialogue.append(f"Agent B:\n{b_answer}")
                append_log("agent_b", f"Agent B · Frage {q_index+1} · Runde {round_no}", b_answer,
                           {"question_index": q_index, "round": round_no})
                save_checkpoint(status="analyzing")
                card(f"🔎 Agent B · Runde {round_no}", b_answer, "agent-b")

                # -------- Judge nach vollständiger A↔B-Runde --------
                if round_no >= min_rounds:
                    progress.progress(
                        min(
                            12
                            + int(
                                (
                                    (
                                        q_index
                                        + round_no / max_rounds
                                    )
                                    / max(len(questions), 1)
                                )
                                * 75
                            ),
                            90,
                        ),
                        text=f"Judge bewertet Frage {q_index+1} nach Runde {round_no} …",
                    )

                    judge_prompt = f"""VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

VOM NUTZER BEANTWORTETE GRUNDFRAGEN:
{clarification_context_json()}

KERNZIEL DES NUTZERS (einmalig nach dem Starttext bestimmt):
{st.session_state.get("core_goal") or plan.get('goal','')}

PLANER-ZIEL:
{plan.get('goal','')}

ANALYSEPLAN:
{json.dumps(questions, ensure_ascii=False)}

BISHERIGE ERGEBNISSE:
{prior_results}

AKTUELLE LEITFRAGE:
{current_question}

PLANNER-INFORMATIONSKLASSE DIESER FRAGE:
{q.get("information_class","")}

URSPRÜNGLICHE PLANNER-BEGRÜNDUNG:
{q.get("why_now","")}

KOMPLETTER DIALOG ZUR AKTUELLEN FRAGE:
{chr(10).join(dialogue)}

GEMEINSAMER ARBEITS-/SZENARIORAHMEN:
{shared_scenarios_text}

KONFIGURATION:
Judge-Strenge: {judge_strictness}
Analysentiefe: {depth}
Zieltreue / Goal Guardian: {goal_guardian}%

WICHTIG: Beurteile vor allem, ob die aktuelle Leitfrage dem ursprünglichen Kernziel tatsächlich näherkommt.
"""
                    with st.spinner(f"⚖️ Judge bewertet · Frage {q_index+1} · Runde {round_no} …"):
                        j = call_json(
                            client,
                            judge_model,
                            THINKING_CORE + "\n\n" + QUESTION_JUDGE,
                            judge_prompt,
                            max_output_tokens,
                        )
                        j = normalize_json_object(j, "Judge")
                    final_judgement = j
                    append_log("judge", f"Judge · Frage {q_index+1} · Runde {round_no}",
                               json.dumps(j, ensure_ascii=False, indent=2),
                               {"question_index": q_index, "round": round_no})
                    save_checkpoint(status="analyzing")

                    new_q = j.get("new_question")
                    if allow_new_questions and new_q and len(questions) < max_questions:
                        questions.append({
                            "id": len(questions) + 1,
                            "question": str(new_q),
                            "why_now": "Während der Diskussion als entscheidungsrelevante analytische Frage entdeckt.",
                            "priority": "hoch",
                            "depends_on": [],
                            "information_class": "RELEVANT",
                            "may_need_user": False,
                        })

                    # V2.8: Nutzerfrage nur, wenn BEIDE Agenten dieselbe Situation
                    # ausdrücklich als unverzichtbare fehlende Information markieren.
                    claim_a = extract_missing_info_claim(a_answer)
                    claim_b = extract_missing_info_claim(b_answer)
                    needs_user = None
                    missing_info_note = ""

                    if claim_a and claim_b:
                        missing_prompt = f"""VOLLSTÄNDIGER NUTZERKONTEXT:
{combined_user_source(topic)}

SEMANTISCH GEBUNDENE NUTZERANTWORTEN:
{clarification_context_json()}

AKTUELLE LEITFRAGE:
{current_question}

AGENT A MELDET:
{claim_a}

AGENT B MELDET:
{claim_b}

Versuche zuerst eine vorsichtige SCHÄTZUNG/Range statt einer Nutzerfrage.
"""
                        with st.spinner("🧠 Judge versucht fehlende Info selbst einzugrenzen …"):
                            estimate = call_json(
                                client, judge_model,
                                THINKING_CORE + "\\n\\n" + MISSING_INFO_ESTIMATOR,
                                missing_prompt,
                                min(max_output_tokens, 1400),
                                retries=1,
                                enable_search=True,
                            )
                            estimate = normalize_json_object(estimate, "Missing-Info-Schätzung")

                        if estimate_requires_user(estimate):
                            va = {"score": 0, "reason": "Nicht bewertet: nicht ableitbarer Nutzerfakt."}
                            vb = {"score": 0, "reason": "Nicht bewertet: nicht ableitbarer Nutzerfakt."}
                            score_a = score_b = total = 0
                        else:
                            vote_prompt = f"""NUTZERKONTEXT:
    {combined_user_source(topic)}

    SEMANTISCH GEBUNDENE NUTZERANTWORTEN:
    {clarification_context_json()}

    AKTUELLE LEITFRAGE:
    {current_question}

    JUDGE-SCHÄTZUNG:
    {json.dumps(estimate, ensure_ascii=False, indent=2)}
    """
                            with st.spinner("🗳️ Agent A bewertet Judge-Schätzung …"):
                                va = call_json(
                                    client, agent_model,
                                    THINKING_CORE + "\\n\\n" + ESTIMATE_VOTER,
                                    vote_prompt,
                                    min(max_output_tokens, 800),
                                    retries=1,
                                )
                                va = normalize_json_object(va, "Estimate-Vote A")
                            with st.spinner("🗳️ Agent B bewertet Judge-Schätzung …"):
                                vb = call_json(
                                    client, agent_model,
                                    THINKING_CORE + "\\n\\n" + ESTIMATE_VOTER,
                                    vote_prompt,
                                    min(max_output_tokens, 800),
                                    retries=1,
                                )
                                vb = normalize_json_object(vb, "Estimate-Vote B")

                            score_a = max(0, min(10, int(va.get("score", 0) or 0)))
                            score_b = max(0, min(10, int(vb.get("score", 0) or 0)))
                            total = score_a + score_b

                            missing_info_note = (
                                f"JUDGE-SCHÄTZUNG: {estimate.get('estimate','')} | "
                                f"A {score_a}/10 + B {score_b}/10 = {total}/20"
                            )
                            append_log(
                                "judge", "Schätzung fehlender unverzichtbarer Info",
                                json.dumps({
                                    "estimate": estimate,
                                    "agent_a": va,
                                    "agent_b": vb,
                                    "sum": total,
                                }, ensure_ascii=False, indent=2),
                                {"question_index": q_index, "round": round_no},
                            )

                        if total >= 15 and str(estimate.get("estimate", "") or "").strip():
                            dialogue.append(
                                "Judge-Arbeitsannahme (SCHÄTZUNG, von A+B akzeptiert): "
                                + str(estimate.get("estimate", ""))
                                + " | Begründung: " + str(estimate.get("reason", ""))
                            )
                            final_judgement["remaining_uncertainty"] = (
                                str(final_judgement.get("remaining_uncertainty", "")) +
                                " | " + missing_info_note
                            ).strip(" |")
                        else:
                            needs_user = {
                                "question": estimate.get("user_question") or estimate.get("missing_info") or current_question,
                                "why": (
                                    "A und B halten die Information für unverzichtbar. "
                                    + (
                                        "Sie ist aus dem vorhandenen Kontext nicht belastbar ableitbar und Szenarien reichen nicht."
                                        if estimate_requires_user(estimate)
                                        else f"Die Judge-Schätzung erreichte nur {total}/20."
                                    )
                                ),
                            }
                            pending_id = f"q{q_index+1}_r{round_no}"
                            if not any(str(x.get("id")) == pending_id for x in st.session_state.get("pending_user_questions", [])):
                                st.session_state.pending_user_questions.append({
                                    "id": pending_id,
                                    "source_question_index": q_index,
                                    "source_question": current_question,
                                    "question": needs_user["question"],
                                    "why": needs_user["why"],
                                    "answered": False,
                                })
                            final_judgement["status"] = "OFFEN"
                            final_judgement["decision"] = "STOPP"
                            final_judgement["continue_current_question"] = False
                            final_judgement["remaining_uncertainty"] = needs_user["why"]

                    # V2.6: Die Zusammenfassungskarte wird erst JETZT gebaut - also
                    # nachdem die Governance einen ursprünglichen needs_user-Vorschlag
                    # bereits bestätigt oder verworfen hat. So zeigt die Karte immer den
                    # tatsächlichen Endzustand dieser Runde, nicht den unkorrigierten
                    # Rohvorschlag des Judges (der z.B. faelschlich WARTET_AUF_NUTZER
                    # zeigen konnte, obwohl A+B den Block direkt danach zurückgewiesen haben).
                    contradiction_text = "; ".join(
                        f"[{c.get('class','?')}] {c.get('text','')}" if isinstance(c, dict) else str(c)
                        for c in final_judgement.get("contradictions", [])
                    ) or "keine"
                    summary_text = (
                        f"KURZANTWORT: {final_judgement.get('short_answer','')}\n"
                        f"BEGRÜNDUNG: {final_judgement.get('reason','')}\n\n"
                        f"STATUS: {final_judgement.get('status')} · "
                        f"ENTSCHEIDUNG: {final_judgement.get('decision','STOPP')}\n"
                        f"CONFIDENCE: {final_judgement.get('confidence',0)}%\n"
                        f"RESTUNSICHERHEIT: {final_judgement.get('remaining_uncertainty','')}\n"
                        f"WIDERSPRÜCHE: {contradiction_text}\n\n"
                        f"[[{final_judgement.get('key_sentence','')}]]\n"
                        f"DETAIL: {final_judgement.get('summary','')}\n\n"
                        f"DRIFT: {'JA' if final_judgement.get('drift_detected') else 'NEIN'}\n"
                        f"🎯 KERNZIEL: {st.session_state.get('core_goal') or plan.get('goal','')}"
                    )
                    card(
                        f"⚖️ Judge · Frage {q_index+1} · nach Runde {round_no}",
                        summary_text,
                        "judge",
                    )

                    if mode == "Automatisch":
                        decision = str(final_judgement.get("decision", "STOPP")).upper()
                        if needs_user or decision == "STOPP" or not bool(final_judgement.get("continue_current_question", False)):
                            break

            if final_judgement is None:
                final_judgement = {
                    "status": "OFFEN",
                    "short_answer": "",
                    "reason": "",
                    "summary": "Maximale Rundenzahl erreicht, ohne abschließende Judge-Bewertung.",
                    "confidence": 0,
                    "remaining_uncertainty": "Judge-Bewertung fehlt.",
                    "contradictions": [],
                    "decision": "STOPP",
                    "continue_current_question": False,
                    "drift_detected": False,
                    "drift_note": "",
                    "key_sentence": "",
                }

            results.append(
                {
                    "question": current_question,
                    "status": final_judgement.get("status", "OFFEN"),
                    "summary": final_judgement.get("summary", ""),
                    "confidence": final_judgement.get("confidence", 0),
                    "remaining_uncertainty": final_judgement.get("remaining_uncertainty", ""),
                    "contradictions": final_judgement.get("contradictions", []),
                    "decision": final_judgement.get("decision", "STOPP"),
                    "information_class": q.get("information_class", ""),
                    "shared_scenarios": shared_scenarios,
                    "drift_detected": final_judgement.get("drift_detected", False),
                    "drift_note": final_judgement.get("drift_note", ""),
                    "rounds": round_no,
                }
            )
            st.session_state.question_results = results
            save_checkpoint(status="analyzing")

            # HARD USER-GATE: offene unverzichtbare Nutzerinformation stoppt weitere Leitfragen.
            # Bereits gewonnene Ergebnisse bleiben erhalten und werden als INTERIM synthetisiert.
            if any(not p.get("answered") for p in st.session_state.get("pending_user_questions", [])):
                save_checkpoint(status="waiting_for_user")
                break

        progress.progress(92, text="Synthese wird erstellt …")

        results_text = "\n".join(
            f"{idx+1}. {r['question']}\n"
            f"STATUS: {r['status']}\n"
            f"ERGEBNIS: {r['summary']}\n"
            f"RESTUNSICHERHEIT: {r['remaining_uncertainty']}\n"
            f"WIDERSPRÜCHE: {json.dumps(r.get('contradictions', []), ensure_ascii=False)}\n"
            for idx, r in enumerate(results)
        )

        unanswered_pending = [
            p for p in st.session_state.get("pending_user_questions", [])
            if not p.get("answered")
        ]
        if unanswered_pending:
            system_end_state = "INTERIM"
        elif not results or all(str(r.get("status", "")).upper() == "OFFEN" for r in results):
            system_end_state = "NO_DECISION"
        else:
            system_end_state = "FINAL"
        st.session_state["system_end_state"] = system_end_state

        final_prompt = f"""SYSTEM_END_STATE:
{system_end_state}

OFFENE NUTZERINFORMATIONEN:
{json.dumps(unanswered_pending, ensure_ascii=False, indent=2)}

VOLLSTÄNDIGER NUTZERINPUT UND QUELLEN:
{combined_user_source(topic)}

VOM NUTZER BEANTWORTETE GRUNDFRAGEN:
{clarification_context_json()}

KERNZIEL DES NUTZERS (einmalig nach dem Starttext bestimmt):
{st.session_state.get("core_goal") or plan.get('goal','')}

PLANER-ZIEL:
{plan.get('goal','')}

ANALYSEPLAN:
{json.dumps(questions, ensure_ascii=False)}

ZWISCHENERGEBNISSE:
{results_text}

ZIELTREUE / GOAL GUARDIAN:
{goal_guardian}%

Prüfe in der finalen Synthese ausdrücklich, ob das Ergebnis das einmalig erkannte Kernziel beantwortet.
"""
        with st.spinner("🏆 Finale Synthese wird erstellt …"):
            final = call(
                client,
                final_model,
                THINKING_CORE + "\n\n" + FINAL_JUDGE,
                final_prompt,
                max_output_tokens,
                enable_search=True,
            )
        final_title = {
            "FINAL": "🏆 Finale Synthese",
            "INTERIM": "⏸️ Interim-Synthese · Nutzerinformation erforderlich",
            "NO_DECISION": "⚠️ Noch keine verantwortbare Entscheidung",
        }.get(system_end_state, "🏆 Synthese")
        card(final_title, final, "final")
        append_log("final", final_title, final, {"system_end_state": system_end_state})

        progress.progress(100, text="Fertig.")

        elapsed = sum(st.session_state.api_times)
        st.markdown("### 📊 Nutzung")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("API-Aufrufe", st.session_state.api_calls)
        c2.metric("Input-Tokens", f"{st.session_state.usage_input:,}")
        c3.metric("Output-Tokens", f"{st.session_state.usage_output:,}")
        c4.metric("API-Zeit", f"{elapsed/60:.1f} Min.")

        report = f"""# AI-Gespräch Report
Erstellt: {datetime.now().isoformat(timespec="minutes")}

## Originaltext
{st.session_state.get("active_original_text") or topic}

## Hochgeladene Quellen
{chr(10).join(f"- {s.get("name")} ({s.get("type")}, {s.get("included_chars",0)} Zeichen)" for s in st.session_state.get("uploaded_sources", []) if not s.get("error")) or "(keine)"}

## Nutzer-Grundantworten
{clarification_context_json()}

## Einmalig erkanntes Kernziel
{st.session_state.get("core_goal") or "(nicht erkannt)"}
Zielklarheit: {st.session_state.get("goal_confidence", 0)}%

## Planner-Ziel
{plan.get('goal','')}

## Analyseplan
{json.dumps(questions, ensure_ascii=False, indent=2)}

## Zwischenergebnisse
{results_text}

## System-Endzustand
{system_end_state}

## Synthese
{final}

## Nutzung
API-Aufrufe: {st.session_state.api_calls}
Input-Tokens: {st.session_state.usage_input}
Output-Tokens: {st.session_state.usage_output}
API-Zeit: {elapsed/60:.2f} Minuten
"""
        st.session_state.final_report = report
        try:
            db_update_conversation(
                st.session_state.get("conversation_id"),
                status="completed",
                conversation=st.session_state.get("conversation_log", []),
                question_results=results,
                analysis_plan=questions,
                clarification_data=st.session_state.get("clarification_data") or {},
                clarification_answers=st.session_state.get("clarification_answers") or {},
                final_report=report,
                input_tokens=st.session_state.usage_input,
                output_tokens=st.session_state.usage_output,
                total_tokens=st.session_state.usage_input + st.session_state.usage_output,
                api_calls=st.session_state.api_calls,
                error_message=None,
            )
        except Exception as db_exc:
            st.warning(f"Finales Speichern in Supabase fehlgeschlagen: {db_exc}")

    except Exception as e:
        save_checkpoint(status="error", error_message=str(e))
        st.error(f"Fehler: {e}")


# -------------------- SPÄTER ENTDECKTE NUTZERFRAGEN --------------------
pending_questions = [
    q for q in st.session_state.get("pending_user_questions", [])
    if not q.get("answered")
]
if pending_questions:
    st.markdown("### 👤 Offene Fragen an dich")
    st.info(
        "Diese Frage wurde als wirklich entscheidungsrelevant erkannt. "
        "Bei einem Plan-Gate wartet die abhängige Analyse bewusst, statt unnötig weiterzurechnen. "
        "Deine Antwort wird in den gemeinsamen Gesprächskontext aufgenommen und die Analyse danach fortgesetzt."
    )
    for pq in pending_questions:
        st.markdown(f"**{pq.get('question','')}**")
        if pq.get("why"):
            st.caption("Warum: " + pq.get("why", ""))
        answer = st.text_area(
            "Deine Antwort",
            key="late_user_" + str(pq.get("id")),
            height=90,
            label_visibility="collapsed",
            placeholder="Deine Antwort …",
        )
        if st.button("Antwort übernehmen", key="late_submit_" + str(pq.get("id"))):
            if not answer.strip():
                st.warning("Bitte zuerst eine Antwort eingeben.")
            else:
                pid = str(pq.get("id"))
                st.session_state.dialog_user_answers[pid] = answer.strip()
                # Auch in den globalen Nutzerkontext aufnehmen, damit spätere KI-Aufrufe
                # diese Information verwenden können.
                st.session_state.clarification_answers["dialog_" + pid] = {
                    "question": pq.get("question", ""),
                    "answer": answer.strip(),
                    "source_question": pq.get("source_question", ""),
                }
                for item in st.session_state.pending_user_questions:
                    if str(item.get("id")) == pid:
                        item["answered"] = True
                        item["answer"] = answer.strip()
                append_log(
                    "user",
                    "Nachgereichte Nutzerantwort",
                    f"FRAGE: {pq.get('question','')}\nANTWORT: {answer.strip()}",
                    {"pending_question_id": pid},
                )
                st.session_state.shared_state = compact_shared_state(
                    st.session_state.get("question_results", []),
                    st.session_state.get("clarification_answers", {}),
                    st.session_state.get("pending_user_questions", []),
                )
                st.session_state.question_states = build_question_states(
                    st.session_state.get("analysis_plan", []),
                    st.session_state.get("question_results", []),
                    st.session_state.get("pending_user_questions", []),
                )
                save_checkpoint(status="analyzing")
                if pq.get("origin") == "plan_gate":
                    st.session_state.resume_after_gate = True
                    st.success("Antwort gespeichert. Das Plan-Gate ist gelöst; die Analyse wird automatisch fortgesetzt.")
                else:
                    st.success("Antwort gespeichert. Abhängige Analysezweige sind wieder freigebbar.")
                st.rerun()



if st.session_state.get("conversation_id") or st.session_state.get("conversation_log") or st.session_state.get("final_report"):
    st.download_button(
        "📥 Komplettes Gespräch als TXT herunterladen",
        data=build_conversation_txt(current_export_payload()),
        file_name="ai_gespraech_vollstaendig.txt",
        mime="text/plain",
        use_container_width=True,
        key="download_current_conversation",
    )

    if st.button("Neue Analyse"):
        for key in [
            "entries",
            "final_report",
            "analysis_plan",
            "question_results",
            "clarification_data",
            "clarification_answers",
            "clarification_done",
            "analysis_started",
            "usage_input",
            "usage_output",
            "api_calls",
            "api_times",
            "pending_user_questions",
            "dialog_user_answers",
            "question_states",
            "shared_state",
            "core_goal",
            "goal_confidence",
            "goal_uncertainty",
            "resume_after_gate",
            "clarification_submit_attempted",
        ]:
            if key in st.session_state:
                del st.session_state[key]
        st.rerun()

st.markdown(
    '<div class="footer-brand">AI-Gespräch v1.2 • Plan-Gate + strukturierte Grundfragen</div>',
    unsafe_allow_html=True,
)
