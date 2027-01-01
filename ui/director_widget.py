"""Componente flotante del Director Virtual mediante Streamlit Custom Components V2."""
import streamlit as st

HTML = """
<div id="ep-director-root">
  <div class="ep-director-toast" id="ep-director-toast" aria-live="polite">
    <span class="ep-toast-label">DIRECTOR VIRTUAL</span><span id="ep-toast-message"></span>
    <button class="ep-toast-close" id="ep-toast-close" aria-label="Cerrar">×</button>
  </div>
  <section class="ep-director-panel" id="ep-director-panel" aria-label="Director Virtual" hidden>
    <header class="ep-director-header" id="ep-director-drag">
      <div class="ep-brand-mark"><span></span><span></span><span></span></div>
      <div class="ep-director-heading"><strong>Director Virtual</strong><small id="ep-director-subtitle">Estrategia en contexto</small></div>
      <button class="ep-icon-button" id="ep-director-minimize" aria-label="Minimizar">−</button>
    </header>
    <div class="ep-director-context" id="ep-director-context"></div>
    <details class="ep-director-memory" id="ep-director-memory">
      <summary id="ep-director-memory-summary">Continuidad de trabajo · sesión</summary>
      <div class="ep-director-memory-list" id="ep-director-memory-list"></div>
      <div class="ep-director-memory-links" id="ep-director-memory-links"></div>
      <div class="ep-director-memory-evidence" id="ep-director-memory-evidence"></div>
      <p>Registra: <code>guardar objetivo: …</code>, <code>guardar decisión: …</code> o <code>guardar pendiente: …</code>. Vincula: <code>vincular memoria: ID a actividad: …</code>. Estado: <code>marcar en progreso: ID</code> o <code>marcar atendido: ID</code>. Consulta: <code>ver seguimiento</code>. El cierre es declarado, no verificado. Elimina: <code>cerrar memoria: ID</code>; borra todo: <code>limpiar memoria</code>.</p>
    </details>
    <div class="ep-director-messages" id="ep-director-messages" role="log" aria-live="polite"></div>
    <div class="ep-director-suggestions" id="ep-director-suggestions"></div>
    <div class="ep-director-pending" id="ep-director-pending" hidden></div>
    <form class="ep-director-compose" id="ep-director-form">
      <textarea id="ep-director-input" rows="1" maxlength="3000" placeholder="Pregunta sobre esta pantalla…" aria-label="Consulta al Director"></textarea>
      <button type="submit" aria-label="Enviar consulta">↑</button>
    </form>
    <footer class="ep-director-footer"><span>Las acciones requieren aprobación</span><button id="ep-director-clear">Limpiar chat</button></footer>
  </section>
  <button class="ep-director-orb" id="ep-director-orb" aria-label="Abrir Director Virtual" aria-expanded="false" aria-controls="ep-director-panel">
    <span class="ep-orb-mark"><i></i><i></i><i></i></span><span class="ep-orb-pulse"></span>
  </button>
</div>
"""

CSS = """
:host { display:block; width:100%; height:1px; overflow:visible !important; }
#ep-director-root { font-family:var(--st-font,Inter,sans-serif); color:#17343a; }
#ep-director-root * { box-sizing:border-box; }
.ep-director-orb { position:fixed;z-index:999990;width:62px;height:62px;border:1px solid rgba(255,255,255,.72);border-radius:22px;background:linear-gradient(145deg,#123b43,#176b68 58%,#16a394);box-shadow:0 12px 34px rgba(13,55,58,.27),inset 0 1px 0 rgba(255,255,255,.3);display:grid;place-items:center;cursor:grab;touch-action:none;transition:box-shadow .2s,transform .2s; }
.ep-director-orb:hover { box-shadow:0 16px 38px rgba(13,55,58,.32); }
/* Evita parpadeos de opacidad al actualizar el componente V2 de Streamlit. */
.ep-director-orb,.ep-orb-pulse,.ep-director-toast,.ep-director-panel { animation:none !important;transition:none !important; }
.ep-orb-pulse { opacity:0 !important; }
.ep-director-orb:focus-visible,.ep-director-toast button:focus-visible,.ep-director-panel button:focus-visible,.ep-director-compose textarea:focus-visible { outline:3px solid #80d8c4;outline-offset:3px; }
.ep-director-orb:active { cursor:grabbing; }
.ep-orb-mark,.ep-brand-mark { position:relative;width:29px;height:29px;display:block; }
.ep-orb-mark i,.ep-brand-mark span { position:absolute;display:block;width:18px;height:18px;border:2px solid #c7e8a2;border-radius:6px;transform:rotate(45deg); }
.ep-orb-mark i:nth-child(1),.ep-brand-mark span:nth-child(1){left:0;top:5px;opacity:.8}
.ep-orb-mark i:nth-child(2),.ep-brand-mark span:nth-child(2){left:7px;top:0;border-color:#fff}
.ep-orb-mark i:nth-child(3),.ep-brand-mark span:nth-child(3){left:12px;top:10px;border-color:#16d6b2}
.ep-orb-pulse { position:absolute;inset:-5px;border:1px solid rgba(22,163,148,.38);border-radius:26px;animation:ep-pulse 3s ease-out infinite;pointer-events:none; }
@keyframes ep-pulse { 0%{transform:scale(.92);opacity:.65}75%,100%{transform:scale(1.18);opacity:0} }
.ep-director-toast { position:fixed;z-index:999989;display:flex;flex-direction:column;gap:4px;width:min(270px,calc(100vw - 100px));padding:13px 34px 13px 15px;border:1px solid #dbe9e3;border-radius:16px;background:linear-gradient(145deg,#fff 0%,#f4faf7 100%);box-shadow:0 12px 32px rgba(16,43,53,.16);color:#315157;font-size:12px;line-height:1.5;animation:ep-toast-in .22s ease-out; }
.ep-director-toast:after { content:"";position:absolute;right:19px;bottom:-7px;width:12px;height:12px;transform:rotate(45deg);background:#f7fbf9;border-right:1px solid #dbe9e3;border-bottom:1px solid #dbe9e3; }
@keyframes ep-toast-in { from{opacity:0;transform:translateY(5px) scale(.98)}to{opacity:1;transform:translateY(0) scale(1)} }
.ep-toast-label { font-size:9px;letter-spacing:.12em;font-weight:800;color:#16877c; }
.ep-toast-close { position:absolute;right:7px;top:6px;border:0;background:transparent;color:#829492;font-size:17px;cursor:pointer; }
.ep-director-panel { position:fixed;z-index:999991;width:min(390px,calc(100vw - 28px));height:min(590px,calc(100dvh - 110px));display:flex;flex-direction:column;overflow:hidden;border:1px solid #dce9e4;border-radius:22px;background:#fbfdfc;box-shadow:0 24px 70px rgba(12,43,48,.24);color:#17343a; }
.ep-director-panel:not([hidden]) { animation:ep-panel-in .2s ease-out; }
@keyframes ep-panel-in { from{opacity:0;transform:translateY(8px) scale(.985)}to{opacity:1;transform:translateY(0) scale(1)} }
.ep-director-panel[hidden],.ep-director-toast[hidden] { display:none!important; }
.ep-director-header { min-height:68px;display:flex;align-items:center;gap:12px;padding:13px 16px;color:#fff;background:linear-gradient(120deg,#102b35,#176b68);cursor:grab;touch-action:none; }
.ep-brand-mark { flex:0 0 31px; }
.ep-brand-mark span { width:15px;height:15px;border-radius:5px; }
.ep-brand-mark span:nth-child(1){left:0;top:7px}.ep-brand-mark span:nth-child(2){left:7px;top:0}.ep-brand-mark span:nth-child(3){left:14px;top:11px}
.ep-director-heading { display:flex;flex-direction:column;gap:3px;flex:1; }
.ep-director-heading strong { font-size:14px; }
.ep-director-heading small { font-size:10px;color:#c7e8e2; }
.ep-icon-button { width:30px;height:30px;border:1px solid rgba(255,255,255,.25);border-radius:9px;background:rgba(255,255,255,.1);color:#fff;font-size:20px;cursor:pointer; }
.ep-director-context { padding:10px 16px;background:#f0f7f3;border-bottom:1px solid #e1ece6;font-size:10px;color:#58736f; }
.ep-director-memory { padding:8px 14px;border-bottom:1px solid #e6eee9;background:#fbfdfc;font-size:10px;color:#58736f; }
.ep-director-memory summary { cursor:pointer;font-weight:700;color:#176b68; }
.ep-director-memory-list { display:grid;gap:5px;padding-top:8px; }
.ep-director-memory-links,.ep-director-memory-evidence { display:grid;gap:5px;padding-top:8px; }
.ep-memory-evidence { padding:7px 9px;border:1px solid #d7e8df;border-radius:8px;background:#f7fbf8;color:#45605d;line-height:1.4; }
.ep-memory-evidence strong { display:block;color:#176b68;font-size:9px;margin-bottom:3px; }
.ep-memory-evidence small { display:block;color:#829492;font-size:9px;margin-top:3px; }
.ep-memory-link { padding:7px 9px;border-left:3px solid #80b9a5;border-radius:7px;background:#f1f7f3;color:#45605d;line-height:1.4; }
.ep-memory-link.is-unmatched { border-left-color:#c6b78b;background:#fbf8ef; }
.ep-memory-link strong { display:block;margin-bottom:3px;color:#176b68;font-size:9px; }
.ep-memory-link small { display:block;margin-top:3px;color:#829492;font-size:9px; }
.ep-memory-item { padding:7px 9px;border:1px solid #e2ece6;border-radius:9px;background:#fff; }
.ep-memory-item strong { display:block;margin-bottom:3px;color:#176b68;font-size:9px; }
.ep-memory-item span { display:block;color:#45605d;line-height:1.4;overflow-wrap:anywhere; }
.ep-director-memory p { margin:7px 0 0;color:#829492;font-size:9px;line-height:1.45; }
.ep-director-memory code { color:#176b68; }
.ep-director-messages { flex:1;overflow:auto;display:flex;flex-direction:column;gap:10px;padding:14px 14px 8px; }
.ep-message { max-width:92%;padding:10px 12px;border-radius:14px;font-size:12px;line-height:1.55;white-space:pre-wrap;overflow-wrap:anywhere; }
.ep-message.assistant { align-self:flex-start;background:#edf5f1;border:1px solid #e0ebe5;border-bottom-left-radius:5px;color:#29494b; }
.ep-message.user { align-self:flex-end;background:#176b68;color:#fff;border-bottom-right-radius:5px; }
.ep-director-suggestions { display:flex;gap:6px;flex-wrap:wrap;padding:7px 13px 10px; }
.ep-suggestion { border:1px solid #cfe2d9;border-radius:999px;background:#fff;color:#176b68;padding:7px 10px;font-size:10px;cursor:pointer; }
.ep-suggestion:hover { background:#edf7f2; }
.ep-director-pending { margin:0 13px 10px;padding:11px;border:1px solid #e8d9b5;border-radius:13px;background:#fffaf0;font-size:11px;color:#66512b; }
.ep-pending-title { font-weight:800;margin-bottom:4px; }
.ep-pending-actions { display:flex;gap:7px;margin-top:9px; }
.ep-pending-actions button { border:1px solid #d6c49a;border-radius:8px;background:#fff;padding:6px 10px;color:#66512b;font-size:10px;cursor:pointer; }
.ep-pending-actions button:first-child { background:#176b68;border-color:#176b68;color:white; }
.ep-director-compose { display:flex;align-items:flex-end;gap:8px;margin:0 12px;padding:8px;border:1px solid #dce8e2;border-radius:14px;background:#fff; }
.ep-director-compose textarea { flex:1;min-width:0;max-height:90px;resize:vertical;border:0;outline:0;background:transparent;color:#17343a;font:inherit;font-size:12px;padding:5px; }
.ep-director-compose button { width:32px;height:32px;border:0;border-radius:10px;background:#176b68;color:#fff;font-size:19px;cursor:pointer; }
.ep-director-footer { display:flex;justify-content:space-between;align-items:center;padding:9px 15px 11px;color:#829492;font-size:9px; }
.ep-director-footer button { border:0;background:transparent;color:#62817b;font-size:9px;cursor:pointer; }
@media(max-width:600px) { .ep-director-orb{width:56px;height:56px;border-radius:19px}.ep-director-panel{width:calc(100vw - 18px);height:min(72dvh,620px);border-radius:19px}.ep-director-toast{width:min(235px,calc(100vw - 82px))} }
@media(prefers-reduced-motion:reduce) { .ep-orb-pulse,.ep-director-toast,.ep-director-panel{animation:none!important;transition:none!important} }
"""

JS = r"""
export default function(component) {
  const {parentElement,data,setStateValue,setTriggerValue}=component;
  const root=parentElement.querySelector("#ep-director-root");
  const orb=root.querySelector("#ep-director-orb"),panel=root.querySelector("#ep-director-panel");
  const toast=root.querySelector("#ep-director-toast"),messages=root.querySelector("#ep-director-messages");
  const suggestions=root.querySelector("#ep-director-suggestions"),pending=root.querySelector("#ep-director-pending");
  const memoryList=root.querySelector("#ep-director-memory-list");
  const memoryLinks=root.querySelector("#ep-director-memory-links");
  const memoryEvidence=root.querySelector("#ep-director-memory-evidence");
  const memorySummary=root.querySelector("#ep-director-memory-summary");
  const input=root.querySelector("#ep-director-input"),context=root.querySelector("#ep-director-context");
  const subtitle=root.querySelector("#ep-director-subtitle"),listeners=[];
  const listen=(el,event,fn,opts)=>{el.addEventListener(event,fn,opts);listeners.push(()=>el.removeEventListener(event,fn,opts));};
  let opened=Boolean(data?.open),pos=(data?.position && data.position.x>0 && data.position.y>0)?data.position:{x:window.innerWidth-82,y:window.innerHeight-100};
  const clamp=()=>{pos.x=Math.max(8,Math.min(window.innerWidth-70,pos.x));pos.y=Math.max(8,Math.min(window.innerHeight-70,pos.y));};
  const place=()=>{clamp();orb.style.left=pos.x+"px";orb.style.top=pos.y+"px";panel.style.left=Math.max(8,Math.min(window.innerWidth-panel.offsetWidth-8,pos.x+62-panel.offsetWidth))+"px";panel.style.top=Math.max(8,Math.min(window.innerHeight-panel.offsetHeight-8,pos.y-panel.offsetHeight-12))+"px";toast.style.left=Math.max(8,Math.min(window.innerWidth-toast.offsetWidth-8,pos.x+68-toast.offsetWidth))+"px";toast.style.top=Math.max(8,Math.min(window.innerHeight-toast.offsetHeight-8,pos.y-toast.offsetHeight-10))+"px";};
  const setOpen=value=>{opened=value;panel.hidden=!opened;toast.hidden=opened||!data?.suggestion;orb.setAttribute("aria-expanded",String(opened));place();setStateValue("open",opened);if(opened)window.requestAnimationFrame(()=>input.focus());else orb.focus();};
  messages.replaceChildren();suggestions.replaceChildren();pending.replaceChildren();memoryList.replaceChildren();
  const workMemory=(data?.work_memory||[]).slice(-8);
  memorySummary.textContent="Continuidad de trabajo · sesión ("+workMemory.length+")";
  workMemory.forEach(item=>{
    const card=document.createElement("div"),label=document.createElement("strong"),body=document.createElement("span");
    card.className="ep-memory-item";
    label.textContent=(item.label||"Nota declarada")+" · "+(item.id||"");
    body.textContent=String(item.text||"");
    const status=document.createElement("small");
    const statusLabels={registrado:"Registrado",en_progreso:"En progreso",cierre_declarado:"Cierre declarado · no verificado"};
    status.textContent="Estado: "+(statusLabels[item.estado_seguimiento]||"Registrado");
    status.style.display="block";status.style.marginTop="4px";status.style.color="#829492";
    card.append(label,body,status);
    (item.actividades_vinculadas||[]).slice(0,5).forEach(activity=>{
      const linked=document.createElement("small");linked.textContent="Actividad: "+String(activity);
      linked.style.display="block";linked.style.marginTop="3px";linked.style.color="#58736f";card.appendChild(linked);
    });
    memoryList.appendChild(card);
  });
  if(!workMemory.length){
    const empty=document.createElement("div");empty.textContent="Aún no hay objetivos, decisiones ni pendientes guardados en esta sesión.";memoryList.appendChild(empty);
  }
  memoryLinks.replaceChildren();
  (data?.memory_links||[]).forEach(item=>{
    const card=document.createElement("div"),heading=document.createElement("strong"),body=document.createElement("div"),meta=document.createElement("small");
    const matches=item.coincidencias||[];
    card.className="ep-memory-link"+(matches.length?"":" is-unmatched");
    heading.textContent=(item.tipo||"nota").toUpperCase()+" · "+(item.id||"");
    body.textContent=matches.length
      ? "Coincide con: "+matches.map(match=>match.titulo+" ("+(match.modulo||"Plan")+")").join("; ")
      : "Sin coincidencia textual con las prioridades visibles de este diagnóstico.";
    meta.textContent=matches.length
      ? "Términos compartidos: "+[...new Set(matches.flatMap(match=>match.terminos||[]))].join(", ")+". Coincidencia orientativa, no causalidad."
      : "La nota se conserva; puede corresponder a otro módulo o no compartir palabras con los hallazgos.";
    card.append(heading,body,meta);memoryLinks.appendChild(card);
  });
  memoryEvidence.replaceChildren();
  (data?.memory_evidence||[]).forEach(item=>{
    (item.actividades||[]).forEach(evidence=>{
      const card=document.createElement("div"),heading=document.createElement("strong"),body=document.createElement("div"),meta=document.createElement("small");
      card.className="ep-memory-evidence";
      heading.textContent="EVIDENCIA DE ACTIVIDAD · "+(item.id||"");
      body.textContent=String(evidence.actividad||"")+" — "+String(evidence.mensaje||"");
      if(evidence.estado==="registrada_en_operativizacion"){
        meta.textContent="Responsable: "+(evidence.responsable_registrado?"registrado":"pendiente")+" · Plazo: "+(evidence.plazo_registrado?"registrado":"pendiente")+(evidence.responsable?" · "+evidence.responsable:"")+(evidence.plazo?" · "+evidence.plazo:"");
      }else{meta.textContent="Esta comprobación no acredita ejecución ni cumplimiento.";}
      card.append(heading,body,meta);memoryEvidence.appendChild(card);
    });
  });
  (data?.messages||[]).slice(-18).forEach(item=>{const n=document.createElement("div");n.className="ep-message "+(item.role==="user"?"user":"assistant");n.textContent=String(item.content||"");messages.appendChild(n);});
  context.textContent=(data?.module||"Centro Estratégico")+" · "+(data?.company||"Empresa")+" · "+(data?.route_label?"Ruta: "+data.route_label+" · ":"")+"Avance "+(data?.progress??0)+"% · "+(data?.diagnosis_status||"Estado no disponible");
  messages.scrollTop=messages.scrollHeight;
  subtitle.textContent=data?.module||"Estrategia en contexto";
  root.querySelector(".ep-toast-label").textContent=data?.priority_label||"DIRECTOR VIRTUAL";
  root.querySelector("#ep-toast-message").textContent=data?.suggestion||"Tengo una observación sobre esta pantalla.";
  panel.hidden=!opened;toast.hidden=opened||!data?.suggestion;
  let sending=false;
  const dispatchPrompt=prompt=>{
    const value=String(prompt||"").trim();
    if(!value||sending)return;
    sending=true;
    suggestions.querySelectorAll("button").forEach(button=>{button.disabled=true;button.setAttribute("aria-disabled","true");});
    const requestId=(window.crypto?.randomUUID?window.crypto.randomUUID():String(Date.now())+"-"+String(Math.random()).slice(2));
    setTriggerValue("send",{request_id:requestId,prompt:value});
  };
  (data?.suggestions||[]).slice(0,3).forEach(item=>{const b=document.createElement("button");b.className="ep-suggestion";b.type="button";b.textContent=item.label;listen(b,"click",()=>dispatchPrompt(item.prompt));suggestions.appendChild(b);});
  if(data?.pending){pending.hidden=false;const t=document.createElement("div");t.className="ep-pending-title";t.textContent=data.pending.title||"Propuesta pendiente";const d=document.createElement("div");d.textContent=data.pending.summary||"Revisa la propuesta antes de aplicarla.";pending.append(t,d);const details=document.createElement("details");const summary=document.createElement("summary");summary.textContent="Ver detalles de la propuesta";const pre=document.createElement("pre");pre.textContent=data.pending.details||"Sin detalles adicionales.";pre.style.whiteSpace="pre-wrap";pre.style.overflowWrap="anywhere";pre.style.fontSize="10px";details.append(summary,pre);pending.append(details);if(data.can_edit){const a=document.createElement("div");a.className="ep-pending-actions";const yes=document.createElement("button"),no=document.createElement("button");yes.type=no.type="button";yes.textContent="Aprobar propuesta";no.textContent="Descartar";listen(yes,"click",()=>setTriggerValue("approve",true));listen(no,"click",()=>setTriggerValue("reject",true));a.append(yes,no);pending.append(a);}else{const note=document.createElement("div");note.textContent="Tu permiso es de lectura; puedes revisar, pero no aprobar.";pending.append(note);}}else{pending.hidden=true;}
  listen(root.querySelector("#ep-director-minimize"),"click",()=>setOpen(false));
  listen(panel,"keydown",e=>{if(e.key==="Escape"){e.preventDefault();setOpen(false);}});
  listen(root.querySelector("#ep-toast-close"),"click",()=>{
    toast.hidden=true;
    // Siempre se comunica el cierre, incluso para el estado general del módulo.
    setTriggerValue("dismiss",String(data?.dismiss_id||"estado-modulo:general"));
  });
  listen(root.querySelector("#ep-director-clear"),"click",()=>setTriggerValue("clear",true));
  listen(root.querySelector("#ep-director-form"),"submit",e=>{
    e.preventDefault();
    const value=input.value.trim();
    if(value&&!sending){
      input.value="";
      dispatchPrompt(value);
    }
  });
  let dragging=false,moved=false,suppressOrbClick=false,sx=0,sy=0,ox=0,oy=0;
  const down=e=>{
    // El propio icono es un botón y sí debe poder arrastrarse; solo ignoramos
    // los controles internos de la cabecera del chat.
    if(e.target.closest("#ep-director-drag button"))return;
    dragging=true;moved=false;sx=e.clientX;sy=e.clientY;ox=pos.x;oy=pos.y;
    if(e.currentTarget.setPointerCapture)e.currentTarget.setPointerCapture(e.pointerId);
  };
  const move=e=>{
    if(!dragging)return;
    if(Math.abs(e.clientX-sx)+Math.abs(e.clientY-sy)>4)moved=true;
    pos={x:ox+e.clientX-sx,y:oy+e.clientY-sy};place();
  };
  const up=()=>{
    if(!dragging)return;
    dragging=false;place();setStateValue("position",pos);
    if(moved){suppressOrbClick=true;window.setTimeout(()=>{suppressOrbClick=false;},0);}
  };
  listen(orb,"click",()=>{if(suppressOrbClick){suppressOrbClick=false;return;}setOpen(true);});
  [orb,root.querySelector("#ep-director-drag")].forEach(el=>{listen(el,"pointerdown",down);listen(el,"pointermove",move);listen(el,"pointerup",up);listen(el,"pointercancel",up);});
  listen(window,"resize",()=>{
    const before={x:pos.x,y:pos.y};place();
    if(before.x!==pos.x||before.y!==pos.y)setStateValue("position",pos);
  });
  place();
  return ()=>listeners.forEach(fn=>fn());
}
"""

_DIRECTOR_COMPONENT = None


def render_director_component(data, key):
    """Monta una instancia flotante con estado de interfaz controlado por Streamlit."""
    global _DIRECTOR_COMPONENT
    if _DIRECTOR_COMPONENT is None:
        _DIRECTOR_COMPONENT = st.components.v2.component(
            "estratega_pro.director_virtual", html=HTML, css=CSS, js=JS, isolate_styles=True
        )
    return _DIRECTOR_COMPONENT(
        key=key,
        data=data,
        default={"open": bool(data.get("open", False)), "position": data.get("position", {"x": 0, "y": 0})},
        on_open_change=lambda: None,
        on_position_change=lambda: None,
        on_send_change=lambda: None,
        on_approve_change=lambda: None,
        on_reject_change=lambda: None,
        on_clear_change=lambda: None,
        on_dismiss_change=lambda: None,
        width="stretch",
        height=1,
    )
