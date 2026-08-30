
import streamlit as st
from openai import OpenAI
from datetime import datetime

st.set_page_config(
    page_title="AI Deliberation",
    page_icon="⚖️",
    layout="centered",
    initial_sidebar_state="collapsed",
)

MOBILE_CSS = """
<style>
    .block-container {
        max-width: 860px;
        padding-top: 1rem;
        padding-bottom: 4rem;
    }
    [data-testid="stSidebar"] { display: none; }
    .stTextArea textarea {
        min-height: 330px !important;
        font-size: 16px !important;
        line-height: 1.4 !important;
        border-radius: 16px !important;
    }
    .stButton > button {
        width: 100%;
        min-height: 52px;
        border-radius: 14px;
        font-weight: 700;
        font-size: 16px;
    }
    .hero {
        padding: 18px 4px 8px 4px;
    }
    .hero h1 {
        margin: 0;
        font-size: 2rem;
        line-height: 1.05;
    }
    .hero p {
        margin-top: 10px;
        opacity: .72;
        font-size: 0.98rem;
    }
    .pillrow {
        display:flex;
        gap:8px;
        flex-wrap:wrap;
        margin: 8px 0 18px 0;
    }
    .pill {
        border:1px solid rgba(128,128,128,.28);
        padding:6px 10px;
        border-radius:999px;
        font-size:.8rem;
        opacity:.85;
    }
    .card {
        border: 1px solid rgba(128,128,128,.20);
        border-radius: 18px;
        padding: 16px;
        margin: 12px 0;
        background: rgba(128,128,128,.055);
    }
    .card h4 {
        margin: 0 0 8px 0;
    }
    .judge {
        background: rgba(128,128,128,.09);
    }
    .final {
        border-width: 2px;
        background: rgba(128,128,128,.12);
    }
    .muted { opacity:.68; }
    .tiny { font-size:.78rem; opacity:.65; }
    @media (max-width: 640px) {
        .block-container {
            padding-left: .8rem;
            padding-right: .8rem;
            padding-top: .4rem;
        }
        .hero h1 { font-size: 1.75rem; }
    }
</style>
"""
st.markdown(MOBILE_CSS, unsafe_allow_html=True)

DEFAULT_TOPIC = """BALKONIUM – Premium-Outdoor-Growbox für Balkone.

POSITIONIERUNG
Premium, kein billiges Growzelt. Optisch wie ein hochwertiges Balkonprodukt, nicht wie ein schwarzes Indoor-Zelt. Kernversprechen: leise, geruchsarm, wettergeschützt, automatisiert, unauffällig, Plug-&-Grow.

FRAGEN
Hat das Projekt Berechtigung?
Kann es Erfolg haben?
"""

BASE_RULES = """Du bist Teil eines strukturierten Zwei-Agenten-Dialogs.
Gemeinsames Ziel: die bestmögliche, praktisch umsetzbare und ehrliche Antwort auf das Thema des Nutzers finden.

JEDER Beitrag MUSS diese Struktur haben:
ANTWORT: Beantworte zuerst direkt die letzte Frage des anderen Agenten (in Runde 1: die Kernfrage des Nutzers).
WARUM: Begründe die Antwort. Prüfe Annahmen, Gegenargumente, Risiken und fehlende Evidenz.
WEITERENTWICKLUNG: Liefere eine konkrete Verbesserung, Hypothese, Prüfung oder nächste Entscheidung.
FRAGE AN DEN ANDEREN: Beende mit genau einer scharfen Frage, die die wichtigste verbleibende Unsicherheit adressiert.

Regeln:
- Keine bloße Zustimmung.
- Keine Wiederholung ohne Erkenntnisgewinn.
- Trenne Fakten, Annahmen und Spekulation.
- Korrigiere den anderen Agenten ausdrücklich, wenn nötig.
- Optimiere auf Wahrheit und Zielerreichung, nicht auf Harmonie.
- Sei konkret, präzise und entscheidungsorientiert.
"""

A_ROLE = """Du bist AGENT A – STRATEGE & ENTWICKLER.
Suche Chancen, Lösungen, Produkt-Markt-Fit, technische Wege und Hebel.
Sei konstruktiv, aber nicht optimistisch um jeden Preis."""

B_ROLE = """Du bist AGENT B – KRITIKER & RED TEAM.
Suche systematisch nach falschen Annahmen, technischen Failure Modes, Marktproblemen,
Kostenfallen, Compliance-Risiken und Gründen, warum die Idee scheitern könnte.
Kritik muss zu einer besseren Entscheidung führen."""

JUDGE_ROLE = """Du bist der unabhängige JUDGE.
Du bist nicht Agent A oder B. Bewerte den bisherigen Dialog streng nach:
1. Zielerreichung
2. Evidenz/Faktenbasis
3. technische Machbarkeit
4. wirtschaftliche Plausibilität
5. erkannte Risiken
6. verbleibende Unsicherheit
7. zusätzlicher Erkenntnisgewinn

Gib aus:
FORTSCHRITT: 0-100
BESTE BISHERIGE ERKENNTNIS:
SCHWÄCHSTE ANNAHME:
WICHTIGSTE OFFENE FRAGE:
ENTSCHEIDUNG: WEITER oder STOPP

STOPP nur, wenn weitere A/B-Runden voraussichtlich kaum neuen Erkenntnisgewinn liefern."""

FINAL_ROLE = """Du bist der finale Synthese-Agent. Nutze den gesamten Dialog und die Judge-Bewertungen.
Erstelle keine Kompromiss-Zusammenfassung, sondern die bestmögliche Entscheidung.

Struktur:
URTEIL
- klare Antwort auf die Nutzerfrage
- Confidence 0-100

WARUM
- stärkste Argumente dafür
- stärkste Argumente dagegen

KRITISCHE UNBEKANNTE
- was noch nicht behauptet werden darf

KILL-KRITERIEN
- welche Ergebnisse das Projekt stoppen oder fundamental ändern sollten

VALIDIERUNGSPLAN
- die nächsten Schritte in sinnvoller Reihenfolge

FAZIT
- Go / Conditional Go / Pivot / No-Go
- kurze Begründung
"""

def get_api_key():
    try:
        if "OPENAI_API_KEY" in st.secrets:
            return st.secrets["OPENAI_API_KEY"]
    except Exception:
        pass
    return ""

def call(client, model, instructions, prompt):
    r = client.responses.create(
        model=model,
        instructions=instructions,
        input=prompt,
    )
    return r.output_text


def check_access():
    try:
        expected = st.secrets.get("APP_PASSWORD", "")
    except Exception:
        expected = ""

    if not expected:
        st.error("APP_PASSWORD fehlt in den Streamlit-Secrets.")
        st.stop()

    if st.session_state.get("authenticated", False):
        return

    st.markdown("""
    <div class="hero">
      <h1>🔒 Private AI Deliberation</h1>
      <p>Diese App ist passwortgeschützt.</p>
    </div>
    """, unsafe_allow_html=True)

    password = st.text_input("Passwort", type="password")
    if st.button("Entsperren", type="primary"):
        if password == expected:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Falsches Passwort.")
    st.stop()

check_access()

if "entries" not in st.session_state:
    st.session_state.entries = []
if "final_report" not in st.session_state:
    st.session_state.final_report = ""
if "running" not in st.session_state:
    st.session_state.running = False

st.markdown("""
<div class="hero">
<h1>⚖️ AI Deliberation</h1>
<p>Zwei KI-Agenten hinterfragen sich gegenseitig. Ein Judge misst, ob die Diskussion wirklich besser wird.</p>
</div>
""", unsafe_allow_html=True)

with st.expander("⚙️ Einstellungen", expanded=False):
    model = st.text_input("OpenAI-Modell", value="gpt-5.6")
    c1, c2 = st.columns(2)
    with c1:
        rounds = st.slider("Max. Runden", 2, 12, 6)
    with c2:
        judge_every = st.slider("Judge alle", 1, 4, 2)
    st.caption("Der API-Key wird nicht in der App angezeigt. Auf Streamlit Community Cloud kommt er in die geschützten Secrets.")

if st.session_state.entries:
    if st.button("＋ Neue Analyse"):
        st.session_state.entries = []
        st.session_state.final_report = ""
        st.rerun()

topic = st.text_area("Starttext / Thema", value=DEFAULT_TOPIC, height=360)

st.markdown(
    f'<div class="pillrow"><span class="pill">🧠 Agent A</span><span class="pill">🔎 Red Team</span>'
    f'<span class="pill">⚖️ Judge / {judge_every}</span><span class="pill">🔁 max. {rounds} Runden</span></div>',
    unsafe_allow_html=True
)

api_key = get_api_key()
if not api_key:
    st.warning("Noch kein OPENAI_API_KEY in den Streamlit-Secrets hinterlegt.")

start = st.button("Analyse starten", type="primary", disabled=not api_key or st.session_state.running)

if start:
    st.session_state.entries = []
    st.session_state.final_report = ""
    st.session_state.running = True
    client = OpenAI(api_key=api_key)
    transcript = []
    judge_notes = []

    try:
        progress = st.progress(0, text="Analyse startet …")
        output_box = st.container()

        for i in range(1, rounds + 1):
            is_a = i % 2 == 1
            name = "Agent A – Stratege" if is_a else "Agent B – Red Team"
            role = A_ROLE if is_a else B_ROLE

            progress.progress(
                min(int((i - 1) / (rounds + 1) * 100), 90),
                text=f"{name} analysiert …"
            )

            history = "\n\n".join(transcript) if transcript else "(noch keiner)"
            prompt = f"""ORIGINALTHEMA:
{topic}

BISHERIGER DIALOG:
{history}

AUFGABE DIESER RUNDE:
{"Beantworte die Kernfragen des Nutzers." if i == 1 else "Beantworte zuerst die am Ende des unmittelbar vorherigen Beitrags gestellte Frage."}
Führe den Dialog gemäß Protokoll weiter."""

            answer = call(client, model, BASE_RULES + "\n\n" + role, prompt)
            transcript.append(f"RUNDE {i} – {name}\n{answer}")
            st.session_state.entries.append(("agentA" if is_a else "agentB", f"Runde {i} · {name}", answer))

            with output_box:
                st.markdown(
                    f'<div class="card"><h4>{"🧠" if is_a else "🔎"} Runde {i} · {name}</h4>'
                    f'<div>{answer.replace(chr(10), "<br>")}</div></div>',
                    unsafe_allow_html=True
                )

            if i % judge_every == 0:
                progress.progress(
                    min(int((i - .5) / (rounds + 1) * 100), 92),
                    text="Judge bewertet Erkenntnisgewinn …"
                )
                judge_prompt = f"""ORIGINALTHEMA:
{topic}

DIALOG:
{chr(10).join(transcript)}

Vorherige Judge-Notizen:
{chr(10).join(judge_notes) if judge_notes else "(keine)"}
"""
                judge = call(client, model, JUDGE_ROLE, judge_prompt)
                judge_notes.append(f"NACH RUNDE {i}\n{judge}")
                st.session_state.entries.append(("judge", f"Judge nach Runde {i}", judge))

                with output_box:
                    st.markdown(
                        f'<div class="card judge"><h4>⚖️ Judge nach Runde {i}</h4>'
                        f'<div>{judge.replace(chr(10), "<br>")}</div></div>',
                        unsafe_allow_html=True
                    )

                if "ENTSCHEIDUNG: STOPP" in judge.upper():
                    break

        progress.progress(94, text="Finale Synthese wird erstellt …")
        final_prompt = f"""ORIGINALTHEMA:
{topic}

VOLLSTÄNDIGER DIALOG:
{chr(10).join(transcript)}

JUDGE-BEWERTUNGEN:
{chr(10).join(judge_notes)}
"""
        final = call(client, model, FINAL_ROLE, final_prompt)
        st.session_state.entries.append(("final", "Finale Synthese", final))

        report = f"""# AI Deliberation Report
Erstellt: {datetime.now().isoformat(timespec="minutes")}

## Originalthema
{topic}

## Dialog
{chr(10).join(transcript)}

## Judge
{chr(10).join(judge_notes)}

## Finale Synthese
{final}
"""
        st.session_state.final_report = report

        with output_box:
            st.markdown(
                f'<div class="card final"><h4>✅ Finale Synthese</h4>'
                f'<div>{final.replace(chr(10), "<br>")}</div></div>',
                unsafe_allow_html=True
            )

        progress.progress(100, text="Fertig.")
    except Exception as e:
        st.error(f"Fehler: {e}")
    finally:
        st.session_state.running = False

elif st.session_state.entries:
    st.divider()
    st.subheader("Letzte Analyse")
    for kind, title, body in st.session_state.entries:
        css = "card final" if kind == "final" else ("card judge" if kind == "judge" else "card")
        icon = "✅" if kind == "final" else ("⚖️" if kind == "judge" else ("🧠" if kind == "agentA" else "🔎"))
        st.markdown(
            f'<div class="{css}"><h4>{icon} {title}</h4>'
            f'<div>{body.replace(chr(10), "<br>")}</div></div>',
            unsafe_allow_html=True
        )

if st.session_state.final_report:
    st.download_button(
        "Report speichern",
        st.session_state.final_report,
        file_name="ai_deliberation_report.md",
        mime="text/markdown",
        use_container_width=True,
    )

st.markdown(
    '<div class="tiny">iPhone-Tipp: In Safari öffnen → Teilen → „Zum Home-Bildschirm“.</div>',
    unsafe_allow_html=True
)
