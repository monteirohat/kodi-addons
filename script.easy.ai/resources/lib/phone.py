"""The page of the conversation on a phone, at /phone/<key>, which Phone on the TV opens by a QR code: the same
conversation as Assistant on the TV, as it goes, a field to type or dictate the next message, Stop, a button to talk
by voice where the browser can hear, and one to read the answers aloud. Free of Kodi imports.

Browsers hear through speech recognition only on a secure connection: Safari offers none elsewhere, from Safari 26, and
Chrome refuses to start it. So the QR code opens first the page of trust(), on HTTP, which goes on to the page on HTTPS
when the phone trusts the certificate of the TV (see tls.py), and else says how to install it, or goes on without, on
HTTP. There the microphone of the keyboard dictates into the field on any phone.

On HTTPS, where the browser offers speech recognition, the button to talk opens voice mode: a circle that listens and
sends what was said when the person stops, until the person ends it or says a word to stop. By default it gives commands
only: it listens again at once, sends the next commands in order, one at a time, as the TV takes them, and shows the
last answer under the circle, with the TV at work on the last command, without a sound, as iOS may start its microphone
without sound for a while after the page spoke; it waits for a tap after a minute without words. Read answers, on that
screen, kept on the phone, takes turns as the voice mode of ChatGPT: it waits for the answer, reads it aloud with the
best voice of the phone for the language, its Premium or Enhanced one where installed, and listens again; a tap on the
circle interrupts it; after silence twice it waits for a tap; and a microphone that started too quickly, or soon after
the page spoke, and hears nothing a while tries once more, then asks for a tap. It says Listening only once the
microphone runs, and grows when it hears; each turn is one session of the recognition, which ends after a pause in what
was said, as a new session loses the words said while it starts. Where the phone does not listen again by itself, as iOS
may not without a tap, it asks for a tap each turn. What is said by voice is asked short. What the recognition and the
speech did, by name, time and count, never words, goes to the TV at /trace. The button goes when the browser cannot
hear, for good when the person refused the microphone. Answers to typed messages are read aloud when chosen, once the
person tapped the button, as iOS asks.

It asks the state every second while the assistant answers and every two seconds otherwise, while it shows, and gets
the conversation again only when it changed. It writes everything with textContent, so nothing of the conversation
is read as HTML."""

import html
import json


STYLE = """
:root { color-scheme: dark; --bg: #0E0F11; --surface: #17181B; --raised: #222328; --text: #F4F4F5; --text2: #9C9EA6;
  --accent: #3B8BFF; --ok: #46C26B; --failed: #E5484D; }
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); color: var(--text); }
body { font: 17px/1.45 -apple-system, system-ui, "Segoe UI", Roboto, sans-serif; min-height: 100vh; min-height: 100dvh;
  display: flex; flex-direction: column; -webkit-text-size-adjust: 100%; }
header { position: sticky; top: 0; z-index: 2; background: var(--bg); padding: calc(.7rem + env(safe-area-inset-top))
  1.1rem .6rem; border-bottom: 1px solid var(--raised); }
.mark { margin: 0; color: var(--accent); font-weight: 600; font-size: .9rem; letter-spacing: .02em; }
#status { margin: .1rem 0 0; color: var(--text2); font-size: .95rem; }
#status.busy::after { content: ""; display: inline-block; width: .45rem; height: .45rem; margin-left: .5rem;
  border-radius: 50%; background: var(--accent); vertical-align: middle; animation: pulse 1s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: .25; } }
main { flex: 1; padding: .8rem 1.1rem 1rem; max-width: 46rem; width: 100%; margin: 0 auto; }
.row { margin: .35rem 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.user { display: flex; flex-direction: column; align-items: flex-end; margin-top: 1.1rem; }
.user:first-child { margin-top: 0; }
.user p { margin: 0; max-width: 85%; padding: .55rem .85rem; border-radius: 16px 16px 4px 16px; background: var(--accent);
  color: #fff; }
.tag { font-size: .75rem; color: var(--text2); margin: 0 .3rem .2rem 0; }
.step { display: flex; gap: .55rem; align-items: baseline; color: var(--text2); font-size: .88rem; }
.step i { flex: none; width: .55rem; height: .55rem; border-radius: 50%; background: var(--accent);
  animation: pulse 1s ease-in-out infinite; }
.step.ok i { background: var(--ok); animation: none; }
.step.failed i { background: var(--failed); animation: none; }
.error { color: var(--failed); }
.note { color: var(--text2); }
.empty { color: var(--text2); text-align: center; margin: 2.5rem 1.5rem; }
.tip { background: var(--surface); border-radius: 14px; padding: .9rem 1rem; margin: 0 0 1rem; }
.tip p { margin: 0 0 .6rem; }
.tip .private { color: var(--text2); font-size: .85rem; }
footer { position: sticky; bottom: 0; z-index: 2; background: var(--bg); border-top: 1px solid var(--raised);
  padding: .6rem .8rem calc(.6rem + env(safe-area-inset-bottom)); }
#note { margin: 0 auto .5rem; max-width: 46rem; color: var(--text2); font-size: .88rem; text-align: center; }
form { display: flex; gap: .5rem; align-items: center; max-width: 46rem; margin: 0 auto; }
input { flex: 1; min-width: 0; padding: .75rem .9rem; border-radius: 22px; border: 1px solid #2C2D33;
  background: var(--surface); color: var(--text); font: inherit; }
button { flex: none; border: 0; border-radius: 22px; padding: .75rem 1.05rem; background: var(--accent); color: #fff;
  font: inherit; font-weight: 600; }
button:disabled { opacity: .5; }
button.icon { width: 2.9rem; height: 2.9rem; padding: 0; background: var(--raised); color: var(--text2);
  display: flex; align-items: center; justify-content: center; }
button.icon svg { width: 1.35rem; height: 1.35rem; }
button.icon.on { background: var(--accent); color: #fff; }
#stop { background: var(--raised); color: var(--text); }
button.icon.talk { color: var(--accent); }
[hidden] { display: none !important; }
body.talking { overflow: hidden; }
.voice { position: fixed; inset: 0; z-index: 10; display: flex; flex-direction: column; align-items: center;
  padding: calc(.9rem + env(safe-area-inset-top)) 1.4rem calc(1.4rem + env(safe-area-inset-bottom)); text-align: center;
  background: radial-gradient(130% 75% at 50% 38%, #15233A 0%, var(--bg) 62%); }
.voice-top { display: flex; align-items: center; justify-content: space-between; gap: .8rem; width: 100%; }
.read { display: flex; align-items: center; gap: .4rem; padding: .45rem .85rem; border-radius: 999px;
  background: var(--raised); color: var(--text2); font-size: .85rem; }
.read svg { width: 1.1rem; height: 1.1rem; }
.read.on { color: var(--accent); box-shadow: inset 0 0 0 1px rgba(59, 139, 255, .5); }
.voice-read-hint { margin: .6rem 0 0; color: var(--text2); font-size: .8rem; max-width: 30rem; }
.stage { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1rem;
  width: 100%; max-width: 30rem; min-height: 0; }
.orb { position: relative; width: 11rem; height: 11rem; margin-bottom: 1.4rem; padding: 0; border-radius: 50%;
  background: radial-gradient(circle at 34% 28%, #B4D4FF 0%, #5E9FFF 30%, #3B8BFF 55%, #1B4FB5 100%);
  box-shadow: 0 0 70px rgba(59, 139, 255, .45), inset 0 -12px 30px rgba(0, 0, 0, .25);
  transition: transform .5s ease, filter .5s ease, box-shadow .5s ease; -webkit-tap-highlight-color: transparent; }
.orb::before, .orb::after { content: ""; position: absolute; inset: -14px; border-radius: 50%;
  border: 2px solid rgba(94, 159, 255, .45); opacity: 0; }
.voice[data-state="starting"] .orb { transform: scale(.8); filter: saturate(.6) brightness(.75);
  box-shadow: 0 0 30px rgba(59, 139, 255, .2); animation: wait 1.1s ease-in-out infinite; }
.voice[data-state="listening"] .orb { animation: breathe 1.8s ease-in-out infinite; }
.voice[data-state="listening"][data-sound] .orb { animation: talk .3s ease-in-out infinite alternate;
  box-shadow: 0 0 110px rgba(94, 159, 255, .75), inset 0 -12px 30px rgba(0, 0, 0, .2); }
.voice[data-state="listening"][data-sound] .orb::before,
.voice[data-state="listening"][data-sound] .orb::after { animation-duration: .9s; }
.voice[data-state="listening"] .orb::before { animation: ripple 1.8s ease-out infinite; }
.voice[data-state="listening"] .orb::after { animation: ripple 1.8s ease-out .9s infinite; }
.voice[data-state="thinking"] .orb { background: conic-gradient(from 0deg, #1B4FB5, #3B8BFF, #B4D4FF, #3B8BFF, #1B4FB5);
  animation: spin 1.6s linear infinite; transform: scale(.9); box-shadow: 0 0 40px rgba(59, 139, 255, .3); }
.voice[data-state="speaking"] .orb { animation: talk .45s ease-in-out infinite alternate;
  box-shadow: 0 0 90px rgba(59, 139, 255, .6), inset 0 -12px 30px rgba(0, 0, 0, .2); }
.voice[data-state="paused"] .orb { transform: scale(.86); filter: saturate(.35) brightness(.7);
  box-shadow: 0 0 30px rgba(59, 139, 255, .15); }
@keyframes breathe { 50% { transform: scale(1.06); } }
@keyframes wait { 50% { opacity: .55; } }
@keyframes ripple { 0% { transform: scale(.92); opacity: .9; } 100% { transform: scale(1.35); opacity: 0; } }
@keyframes spin { to { transform: scale(.9) rotate(360deg); } }
@keyframes talk { from { transform: scale(.97); } to { transform: scale(1.1); } }
@media (prefers-reduced-motion: reduce) { .orb, .orb::before, .orb::after, .voice-work::before {
  animation: none !important; } }
.voice-status { margin: 0; font-size: 1.35rem; font-weight: 600; min-height: 1.6em; }
.voice-hint { margin: 0; color: var(--text2); font-size: .85rem; min-height: 1.2em; }
.voice-heard { margin: 0; font-size: 1.05rem; min-height: 1.4em; max-height: 4.4em; overflow: hidden;
  overflow-wrap: anywhere; }
.voice-answer { margin: 0; color: var(--text2); font-size: .92rem; max-height: 7.5em; overflow-y: auto;
  white-space: pre-wrap; overflow-wrap: anywhere; }
.voice[data-mode="commands"] .voice-answer { color: var(--text); font-size: 1.1rem; line-height: 1.45;
  max-height: 11em; }
.voice-work, .voice-queue { margin: 0; color: var(--text2); font-size: .9rem; white-space: pre-line;
  overflow-wrap: anywhere; }
.voice-work::before { content: ""; display: inline-block; width: .8em; height: .8em; margin-right: .5em;
  vertical-align: -.08em; border: 2px solid var(--accent); border-right-color: transparent; border-radius: 50%;
  animation: turn 1s linear infinite; }
.voice-queue { color: var(--accent); }
.voice[data-working] .orb { box-shadow: 0 0 70px rgba(59, 139, 255, .45), 0 0 0 3px rgba(94, 159, 255, .35),
  inset 0 -12px 30px rgba(0, 0, 0, .25); }
@keyframes turn { to { transform: rotate(360deg); } }
.end { display: flex; align-items: center; gap: .5rem; padding: .9rem 1.7rem; border-radius: 999px;
  background: var(--raised); color: var(--text); font-size: 1.05rem; }
.end svg { width: 1.25rem; height: 1.25rem; }
"""

# A sound wave, for talking by voice, an X, to end it, and a speaker, drawn in the color of the text.
WAVE = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
        'aria-hidden="true"><path d="M4 10v4M8 6.5v11M12 3.5v17M16 7.5v9M20 10v4"/></svg>')
CLOSE = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
         'aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>')
SPEAKER = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
           'stroke-linejoin="round" aria-hidden="true"><path d="M4 9h4l5-4v14l-5-4H4z"/>'
           '<path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg>')

SCRIPT = r"""
(function () {
  var W = WORDS;
  var base = location.pathname.replace(/\/+$/, '');
  function $(id) { return document.getElementById(id); }
  var log = $('log'), empty = $('empty'), status = $('status'), note = $('note'), form = $('ask'), field = $('text'),
      send = $('send'), stop = $('stop'), talk = $('talk'), aloud = $('aloud'), tip = $('tip');
  var revision = '', running = false, sending = false, ended = false, failures = 0, timer = null, heard = null,
      shown = 0, primed = false, lines = [], voice = null;

  function make(tag, kind, text) {
    var found = document.createElement(tag);
    if (kind) found.className = kind;
    if (text !== undefined) found.textContent = text;
    return found;
  }
  function atEnd() {
    return window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 120;
  }
  function tell(text) {
    note.textContent = text || '';
    note.hidden = !text;
  }

  // The conversation, written again when it changed, following its end while it is seen.
  function render(rows) {
    var follow = atEnd() || !shown;
    log.textContent = '';
    rows.forEach(function (row) {
      if (row.kind === 'user') {
        var asked = make('div', 'row user');
        if (row.via !== 'phone') asked.appendChild(make('span', 'tag', row.via === 'voice' ? W.siri : W.tv));
        asked.appendChild(make('p', '', row.text));
        log.appendChild(asked);
      } else if (row.kind === 'step') {
        var step = make('div', 'row step ' + (row.state || 'running'));
        step.appendChild(make('i'));
        step.appendChild(make('span', '', row.text));
        log.appendChild(step);
      } else if (row.kind === 'answer' || row.kind === 'error' || row.kind === 'note') {
        log.appendChild(make('p', 'row ' + row.kind, row.text));
      }
    });
    empty.hidden = rows.length > 0;
    shown = rows.length;
    lines = rows;
    if (follow) window.scrollTo(0, document.documentElement.scrollHeight);
    readAloud(rows);
  }

  // Answers to what was asked on a phone, read aloud as they come, when chosen.
  var speech = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;
  var reading = false;
  try { reading = speech && localStorage.getItem('easyai.aloud') === '1'; } catch (e) {}
  // When the speech of the phone was last cut short, and last ended by itself, the silent word too; and when an answer
  // read aloud last stopped: for a while after the page spoke, iOS may start the microphone without its sound.
  var cancelledAt = 0, endedAt = 0, spokeAt = 0;

  // The best voice of the phone for the language of the page: of its very language before another of the same one,
  // then Premium, Enhanced, and the voice the phone has for it. Its kind is traced, never its name.
  var chosen = null, quality = 'none';
  var RANK = { novelty: 0, compact: 1, 'default': 2, enhanced: 3, premium: 4 };
  function kindOf(item) {
    var id = (item.voiceURI || '') + ' ' + (item.name || '');
    if (/eloquence|speech\.synthesis/i.test(id)) return 'novelty';
    if (/premium/i.test(id)) return 'premium';
    if (/enhanced/i.test(id)) return 'enhanced';
    return /compact/i.test(id) ? 'compact' : 'default';
  }
  function pickVoice() {
    var wanted = (document.documentElement.lang || '').toLowerCase().replace(/_/g, '-'), best = null, top = -1;
    var all = [];
    try { all = speechSynthesis.getVoices() || []; } catch (e) {}
    for (var index = 0; index < all.length; index++) {
      var item = all[index], tongue = (item.lang || '').toLowerCase().replace(/_/g, '-');
      var near = tongue === wanted ? 2 : tongue.split('-')[0] === wanted.split('-')[0] ? 1 : 0;
      if (!near) continue;
      var value = near * 100 + RANK[kindOf(item)] * 10 + (item['default'] ? 2 : 0) + (item.localService ? 1 : 0);
      if (value > top) { top = value; best = item; }
    }
    chosen = best;
    quality = best ? kindOf(best) : 'none';
  }
  function voiced(utterance) {
    if (!chosen) pickVoice();
    if (chosen) utterance.voice = chosen;
    utterance.lang = document.documentElement.lang;
    return utterance;
  }
  // Cuts what the phone says, noting when, only while it says something: iOS otherwise reports a cut of the piece
  // that just ended.
  function cancelSpeech() {
    if (!speech) return;
    try {
      if (!speechSynthesis.speaking && !speechSynthesis.pending) return;
      cancelledAt = spokeAt = Date.now();
      trace('cancel');
      speechSynthesis.cancel();
    } catch (e) {}
  }
  if (speech) {
    pickVoice();
    try {
      speechSynthesis.addEventListener('voiceschanged', pickVoice);
    } catch (e) {
      speechSynthesis.onvoiceschanged = pickVoice;
    }
  }

  function prime() {
    if (!reading || primed) return;
    primed = true;
    try { speechSynthesis.speak(new SpeechSynthesisUtterance(' ')); } catch (e) {}
  }
  function readAloud(rows) {
    var newest = heard || 0, via = '';
    rows.forEach(function (row) {
      if (row.kind === 'user') via = row.via;
      if (heard !== null && row.time > heard && row.kind === 'answer' && via === 'phone' && reading && !voice) {
        try {
          var spoken = voiced(new SpeechSynthesisUtterance(row.text));
          spoken.onend = function () { endedAt = spokeAt = Date.now(); };
          speechSynthesis.speak(spoken);
        } catch (e) {}
      }
      newest = Math.max(newest, row.time || 0);
    });
    heard = newest;
  }
  function showAloud() {
    aloud.classList.toggle('on', reading);
    aloud.setAttribute('aria-pressed', reading ? 'true' : 'false');
  }
  if (speech) {
    aloud.hidden = false;
    showAloud();
    aloud.addEventListener('click', function () {
      reading = !reading;
      try { localStorage.setItem('easyai.aloud', reading ? '1' : '0'); } catch (e) {}
      if (reading) { primed = false; prime(); } else { cancelSpeech(); }
      showAloud();
    });
  }

  function update(state) {
    if (state.rows) {
      revision = state.revision;
      render(state.rows);
    }
    running = !!state.running;
    status.textContent = state.status || '';
    status.className = running ? 'busy' : '';
    stop.hidden = !running;
    send.hidden = running;
    send.disabled = sending || !state.ready;
    if (voice && readAnswers) follow();
    else if (voice) showWork();
  }
  function gone() {
    ended = true;
    closeVoice();
    clearTimeout(timer);
    form.hidden = true;
    status.textContent = '';
    status.className = '';
    tell(W.gone);
  }
  function poll() {
    clearTimeout(timer);
    if (ended || document.hidden) return;
    fetch(base + '/state' + (revision ? '/' + encodeURIComponent(revision) : ''), { cache: 'no-store' })
      .then(function (answer) {
        if (answer.status === 404 || answer.status === 403) { gone(); throw null; }
        if (!answer.ok) throw answer.status;
        return answer.json();
      })
      .then(function (state) {
        if (failures) tell('');
        failures = 0;
        if (voice && voice.offline) {
          voice.offline = false;
          if (voice.pending && voice.state === 'paused') show('thinking');
        }
        update(state);
        timer = setTimeout(poll, running || (voice && voice.pending) ? 1000 : 2000);
      })
      .catch(function (error) {
        if (ended) return;
        failures += 1;
        if (voice && voice.pending && failures > 1) {
          voice.offline = true;
          pause(W.offline);
        }
        if (failures > 1 || error === 429) tell(W.offline);
        timer = setTimeout(poll, error === 429 ? 30000 : Math.min(2000 * failures, 10000));
      });
  }

  // A message, sent as it is in the field, which stays there until the TV took it.
  function ask() {
    var text = field.value.trim();
    if (!text || running || sending || ended) return;
    sending = true;
    send.disabled = true;
    prime();
    fetch(base + '/send', { method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ text: text }) })
      .then(function (answer) {
        return answer.json().catch(function () { return {}; }).then(function (body) { return [answer.status, body]; });
      })
      .then(function (result) {
        sending = false;
        send.disabled = false;
        if (result[0] === 404 || result[0] === 403) return gone();
        if (result[0] !== 202) return tell(result[1].error || W.offline);
        tell('');
        if (field.value.trim() === text) field.value = '';
        running = true;
        update({ running: true, status: status.textContent, ready: true });
        poll();
      })
      .catch(function () {
        sending = false;
        send.disabled = false;
        tell(W.offline);
      });
  }
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    // Within the tap, so the keyboard stays, ready for the next message.
    field.focus();
    ask();
  });
  // A tap on a button does not take the focus from the field, nor the keyboard away.
  [send, stop].forEach(function (button) {
    button.addEventListener('mousedown', function (event) { event.preventDefault(); });
  });
  stop.addEventListener('click', function () {
    field.focus();
    fetch(base + '/stop', { method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
                            body: '{}' }).then(poll, poll);
  });

  // Talking by voice, where the browser offers speech recognition on this page: a circle that listens, sends what was
  // said, waits for the answer, reads it aloud, and listens again. The button goes when it cannot hear, for good when
  // the person refused the microphone.
  var Recognition = window.isSecureContext !== false && (window.SpeechRecognition || window.webkitSpeechRecognition);
  try { if (localStorage.getItem('easyai.mic') === 'no') Recognition = null; } catch (e) {}
  var panel = $('voice'), orb = $('orb'), line = $('voice-status'), hint = $('voice-hint'), words = $('voice-heard'),
      answer = $('voice-answer'), work = $('voice-work'), queued = $('voice-queue'), readButton = $('voice-read'),
      readHint = $('voice-read-hint');
  // Said alone, these end the conversation by voice, as with the shortcut of Siri.
  var ENOUGH = new RegExp('^\\W*(' + ['n[aã]o', 'no', 'nope', 'pare', 'parar', 'para', 'chega', 'stop',
    'obrigad[oa]', 'valeu', 'tchau', 'nada', 's[oó] isso', 'pronto', 'cancelar', 'thanks', 'thank you', 'bye', 'nothing',
    "that'?s all", 'done', 'cancel'].join('|') + ')\\W*$', 'i');
  // Milliseconds: the pause that ends what was said, the silence before a first word, the wait for the microphone,
  // the longest message, and how soon an end with nothing heard means the phone ended it by itself.
  var PAUSE = 1300, FIRST = 8000, READY = 5000, LONGEST = 25000, EARLY = 5000;
  // Silences, and ends at once with nothing, before it waits for a tap; tries while the TV is busy.
  var MISSES = 2, DUDS = 2, BUSY_TRIES = 30;
  // Once the phone did not listen without a tap, each turn starts with one while the page is open. Once the page
  // spoke in a tap, it speaks without another.
  var tapEach = false, unlocked = false;
  // Milliseconds: a start of the microphone this quick while answers are read aloud, or this soon after the page
  // spoke, may be without sound; how long it then waits for a first word, before it tries once more after a pause; and
  // the moment after the speech of the phone stopped before the microphone starts.
  var FAST = 150, RECENT = 25000, CHECK = 4000, AGAIN = 600, SETTLE = 250;
  // Voice mode gives commands only, unless the person chose to hear the answers: what is said goes to the TV, which
  // answers in writing under the circle, while the page listens again at once and sends the next commands in order.
  // Without speech, iOS keeps its microphone: after the page spoke it may start it without sound for a while. In
  // commands only, it stops listening after IDLE milliseconds without words.
  var readAnswers = false, IDLE = 60000;
  try { readAnswers = speech && localStorage.getItem('easyai.voice-read') === '1'; } catch (e) {}

  // What the recognition and the speech did, by name, time and count, never words: the TV keeps the last ones, to see
  // why a phone misses a voice.
  var trail = [], visit = Math.floor(Math.random() * 1e9);
  function trace(name, more) {
    var event = { t: Math.round(window.performance && performance.now ? performance.now() : Date.now()), e: name };
    for (var key in more) event[key] = more[key];
    trail.push(event);
    if (trail.length > 100) trail.shift();
  }
  function sendTrace() {
    if (!trail.length) return;
    var events = trail.splice(0, trail.length), body = JSON.stringify({ page: visit, events: events });
    while (body.length > 16000 && events.length > 1) {
      events.splice(0, Math.ceil(events.length / 4));
      body = JSON.stringify({ page: visit, events: events });
    }
    try {
      fetch(base + '/trace', { method: 'POST', cache: 'no-store', keepalive: true,
                               headers: { 'Content-Type': 'application/json' }, body: body }).catch(function () {});
    } catch (e) {}
  }

  function cannotHear(refused) {
    closeVoice();
    talk.hidden = true;
    Recognition = null;
    if (refused) try { localStorage.setItem('easyai.mic', 'no'); } catch (e) {}
    tell(W.keyboard_mic);
    field.focus();
  }
  function eachTurnTap() {
    if (!tapEach) trace('tapeach');
    tapEach = true;
  }
  // What the circle shows: starting, listening, thinking, speaking or paused, and the line under it.
  function show(state, text) {
    if (!voice) return;
    voice.state = state;
    panel.setAttribute('data-state', state);
    if (state !== 'listening') panel.removeAttribute('data-sound');
    line.textContent = text || { starting: W.voice_ready, listening: W.listening, thinking: W.thinking,
                                 speaking: W.answering, paused: W.tap_to_talk }[state];
    hint.textContent = state === 'speaking' ? W.interrupt : '';
    orb.setAttribute('aria-label', line.textContent);
  }
  function keepAwake() {
    if (!voice || voice.awake || !navigator.wakeLock || document.hidden) return;
    var current = voice;
    current.awake = true;
    navigator.wakeLock.request('screen').then(function (lock) {
      if (voice === current) current.lock = lock; else lock.release().catch(function () {});
    }, function () { current.awake = false; });
  }
  function letSleep(current) {
    if (current.lock) current.lock.release().catch(function () {});
    current.lock = null;
    current.awake = false;
  }
  function stopHearing() {
    if (!voice) return;
    // A turn still waiting for the speech to end does not start.
    voice.turn = null;
    clearTimeout(voice.wait);
    var recognition = voice.recognition;
    if (!recognition) return;
    voice.recognition = null;
    clearTimeout(voice.silence);
    try { recognition.abort(); } catch (e) {}
  }
  function stopSpeaking() {
    if (voice) voice.speech = null;
    cancelSpeech();
  }
  function pause(text) {
    if (!voice) return;
    stopHearing();
    stopSpeaking();
    clearTimeout(voice.timer);
    show('paused', text);
  }

  function openVoice() {
    if (voice || ended) return;
    // queue: the commands not yet taken by the TV; heardAt: when words were last heard; from: the newest line of the
    // conversation, as the answers shown are those that come after it.
    voice = { misses: 0, duds: 0, busy: 0, pending: false, heardOnce: false, queue: [], heardAt: Date.now(),
              from: lines.reduce(function (newest, row) { return Math.max(newest, row.time || 0); }, 0) };
    voice.tracing = setInterval(sendTrace, 30000);
    trace('open', { read: readAnswers });
    field.blur();
    tell('');
    panel.hidden = false;
    document.body.classList.add('talking');
    words.textContent = '';
    answer.textContent = '';
    keepAwake();
    showMode();
    showWork();
    // To read the answers, the first time, a silent word within the tap, before the microphone: see whenQuiet.
    listen(readAnswers && speech && !unlocked ? 'open' : 'tap');
  }
  function closeVoice() {
    if (!voice) return;
    var current = voice;
    stopHearing();
    stopSpeaking();
    clearTimeout(current.timer);
    clearTimeout(current.sendTimer);
    clearInterval(current.tracing);
    voice = null;
    // Commands the TV did not take yet stay in the field, to send.
    if (current.queue.length && !field.value.trim()) field.value = current.queue.join('. ');
    letSleep(current);
    panel.hidden = true;
    panel.removeAttribute('data-state');
    panel.removeAttribute('data-sound');
    document.body.classList.remove('talking');
    trace('close');
    sendTrace();
  }

  // One turn of listening, started by a tap ('tap'), by the tap that opened the conversation ('open'), by itself,
  // after an answer or a silence ('auto'), or once more, when the microphone started without sound ('retry').
  function listen(how) {
    if (!voice || ended) return;
    stopHearing();
    stopSpeaking();
    clearTimeout(voice.timer);
    if (how === 'auto' && tapEach) return show('paused');
    // A new turn: an answer still awaited is only written in the conversation. A tap counts as words, for the pause
    // after a minute without any.
    voice.pending = false;
    if (how === 'tap' || how === 'open') voice.heardAt = Date.now();
    keepAwake();
    // In commands only, the last command stays, until other words.
    if (readAnswers) words.textContent = '';
    show('starting');
    var turn = voice.turn = {}, now = true;
    whenQuiet(turn, how === 'retry', function () { begin(how, now); });
    now = false;
  }
  function micFailed() {
    trace('mic-failed');
    show('paused', W.voice_mic);
  }

  // Before the microphone: the speech of the phone over, then a moment. To read the answers, a silent word first,
  // the first time, within a tap, as iOS speaks later only once the page spoke in a tap. Another try waits a moment.
  // With nothing to wait for, it starts at once, within the tap; on a phone that wants a tap each turn, always.
  function whenQuiet(turn, again, then) {
    var waited = 0;
    function mine() { return voice && voice.turn === turn; }
    function settle() {
      if (!mine()) return;
      var rest = Math.max(endedAt, cancelledAt) + SETTLE - Date.now();
      if (rest <= 0) return then();
      trace('settle', { ms: rest });
      voice.wait = setTimeout(function () { if (mine()) then(); }, rest);
    }
    function quiet() {
      if (!mine()) return;
      var busy = false;
      try { busy = speech && (speechSynthesis.speaking || speechSynthesis.pending); } catch (e) {}
      if (busy && waited < 1500) {
        waited += 100;
        voice.wait = setTimeout(quiet, 100);
        return;
      }
      settle();
    }
    if (tapEach) return then();
    if (readAnswers && speech && !unlocked) return silentWord(turn, settle);
    if (!again) return quiet();
    trace('retry');
    voice.wait = setTimeout(quiet, AGAIN);
  }
  // A word said without volume, within a tap, so the page may speak later.
  function unlock() {
    if (!speech || unlocked) return null;
    unlocked = true;
    trace('prime');
    try {
      var silent = new SpeechSynthesisUtterance(' ');
      silent.volume = 0;
      speechSynthesis.speak(silent);
      return silent;
    } catch (e) {
      return null;
    }
  }
  // The silent word, then what comes next, once it ended, or a moment later where its end never comes, as on iOS.
  function silentWord(turn, then) {
    var went = false, since = Date.now(), silent = unlock();
    function go(natural) {
      if (went) return;
      went = true;
      if (natural) endedAt = Date.now();
      if (!voice || voice.turn !== turn) return;
      trace('primed', { ms: Date.now() - since, natural: natural });
      then();
    }
    if (silent) {
      silent.onend = function () { go(true); };
      silent.onerror = function () { go(false); };
    }
    voice.wait = setTimeout(function () { go(false); }, 300);
  }

  // The session of the recognition of a turn, inTap when it starts within a tap. One for the whole turn, as each new
  // one takes a moment to start the microphone, and loses the words said meanwhile: it ends after a pause in what was
  // said, or a long silence before a first word.
  function begin(how, inTap) {
    var again = how === 'retry', tap = how === 'tap' && inTap;
    var recognition, caught = '', failed = '', began = 0, first = 0, timedOut = false, ending = false, tapped = false,
        settled = false, count = -1, final = null, startedAt = 0, lost = false;
    try { recognition = new Recognition(); } catch (e) { return cannotHear(); }
    recognition.lang = document.documentElement.lang;
    recognition.interimResults = true;
    recognition.continuous = true;
    function mine() { return voice && voice.recognition === recognition; }
    function later(milliseconds, then) {
      clearTimeout(voice.silence);
      voice.silence = setTimeout(function () { if (mine()) then(); }, milliseconds);
    }
    // Ends the session: its end says what came of it, or, where it never comes, a moment later. byTap: the person
    // tapped the circle.
    function finish(byTap) {
      if (byTap) tapped = true;
      if (!mine() || ending) return;
      ending = true;
      try { recognition.stop(); } catch (e) {}
      later(1500, function () {
        try { recognition.abort(); } catch (e) {}
        later(600, over);
      });
    }
    // The microphone runs: only now it listens, and waits a while for a first word. Started this quick while the
    // answers are read, or soon after the page spoke, it may run without sound: words prove it hears, and without them
    // a while, it tries once more.
    function hearing() {
      if (began) return;
      began = Date.now();
      if (voice.state === 'starting') show('listening');
      if (caught) return;
      var since = spokeAt ? began - spokeAt : -1;
      if ((readAnswers && began - startedAt < FAST) || (since >= 0 && since < RECENT)) {
        trace('suspect', since >= 0 ? { ms: began - startedAt, since: since } : { ms: began - startedAt });
        return later(CHECK, function () { lost = true; trace('dead'); finish(); });
      }
      later(FIRST, function () { timedOut = true; trace('nothing'); finish(); });
    }
    function sound(on) {
      if (on) panel.setAttribute('data-sound', ''); else panel.removeAttribute('data-sound');
    }
    recognition.onaudiostart = function () { if (mine()) { trace('audiostart'); hearing(); } };
    recognition.onsoundstart = function () { if (mine()) { trace('soundstart'); hearing(); sound(true); } };
    recognition.onspeechstart = function () { if (mine()) { trace('speechstart'); hearing(); sound(true); } };
    recognition.onspeechend = function () { if (mine()) trace('speechend'); };
    recognition.onsoundend = function () { if (mine()) { trace('soundend'); sound(false); } };
    recognition.onaudioend = function () { if (mine()) trace('audioend'); };
    recognition.onnomatch = function () { if (mine()) trace('nomatch'); };
    recognition.onerror = function (event) {
      if (!mine()) return;
      failed = event.error || 'failed';
      trace('error', { code: failed });
    };
    recognition.onresult = function (event) {
      if (!mine()) return;
      hearing();
      var text = '', done = true;
      for (var index = 0; index < event.results.length; index++) {
        var piece = event.results[index][0].transcript, before = text.trim(), whole = piece.trim();
        // Some browsers repeat in each result the ones before it.
        if (before && whole.length > before.length && whole.toLowerCase().indexOf(before.toLowerCase()) === 0) {
          text = piece;
        } else {
          text += piece;
        }
        done = done && event.results[index].isFinal;
      }
      text = text.trim();
      var counted = text ? text.split(/\s+/).length : 0;
      if (counted !== count || done !== final) trace('result', { final: done, words: counted });
      count = counted;
      final = done;
      // Nothing new: the pause goes on.
      if (!text || text === caught) return;
      caught = text;
      // It hears: the speech before no longer matters.
      spokeAt = 0;
      words.textContent = caught;
      sound(true);
      first = first || Date.now();
      if (Date.now() - first > LONGEST) return finish();
      later(PAUSE, function () { trace('silence'); finish(); });
    };
    recognition.onend = function () { if (mine()) over(); };
    // What came of the session: words to send, a word to stop, a silence, or a phone that does not listen without a
    // tap.
    function over() {
      if (settled || !mine()) return;
      settled = true;
      voice.recognition = null;
      clearTimeout(voice.silence);
      sound(false);
      trace('end', { words: Math.max(count, 0), audio: !!began });
      if (failed === 'not-allowed' || failed === 'service-not-allowed') {
        // Refused in a tap: the person said no. Otherwise the phone wants a tap.
        if (tap) return cannotHear(true);
        if (how === 'auto') eachTurnTap();
        return again ? micFailed() : show('paused');
      }
      if (failed === 'audio-capture' || failed === 'language-not-supported') return cannotHear();
      if (failed === 'network') return pause(W.voice_offline);
      if (caught) {
        voice.misses = 0;
        voice.duds = 0;
        voice.heardOnce = true;
        voice.heardAt = Date.now();
        if (ENOUGH.test(caught)) return farewell();
        return readAnswers ? askByVoice(caught) : command(caught);
      }
      // Stopped by a tap with nothing said: it waits for the next.
      if (tapped) return show('paused');
      // Started without sound: once more, with a new session after a silent word, then it asks for a tap.
      if (lost) return again || tapEach ? micFailed() : listen('retry');
      // The microphone never started: without a tap, the phone wants one each turn.
      if (!began) {
        if (again) return micFailed();
        if (how === 'auto') eachTurnTap();
        return show('paused');
      }
      // A silence: it listened and nobody spoke. In commands only, it listens on, until a minute without words;
      // reading the answers, twice, it waits for a tap.
      if (timedOut || Date.now() - began >= EARLY) {
        voice.duds = 0;
        if (!readAnswers) {
          if (Date.now() - voice.heardAt < IDLE) return listen('auto');
          trace('idle');
          return show('paused');
        }
        voice.misses += 1;
        return voice.misses >= MISSES ? show('paused') : listen('auto');
      }
      // Ended at once with nothing: twice in a row, the phone does not listen without a tap.
      voice.duds += 1;
      if (voice.duds >= DUDS) {
        eachTurnTap();
        return show('paused');
      }
      listen('auto');
    }
    startedAt = Date.now();
    try {
      recognition.start();
    } catch (e) {
      trace('throw', { how: how });
      // Refused to start: in a tap, the phone cannot hear; otherwise it wants a tap.
      if (tap && !voice.heardOnce) return cannotHear();
      if (how === 'auto') eachTurnTap();
      return again ? micFailed() : show('paused');
    }
    // since: how long ago the page last spoke.
    trace('start', spokeAt ? { how: how, since: startedAt - spokeAt } : { how: how });
    voice.recognition = recognition;
    voice.finish = finish;
    if (readAnswers) words.textContent = '';
    show('starting');
    later(READY, function () { trace('ready-timeout'); finish(); });
  }

  // A word to stop: goodbye, said only where the answers are read, then voice mode closes.
  function farewell() {
    trace('bye');
    if (!readAnswers) return closeVoice();
    show('speaking');
    answer.textContent = '';
    say(W.bye, closeVoice);
  }

  // In commands only: what was said joins the commands to send, in order, and the page listens again at once.
  function command(text) {
    voice.queue.push(text.slice(0, 2000));
    trace('queue', { count: voice.queue.length });
    sendNext();
    listen('auto');
    showWork();
  }
  // The first command waiting, sent once the TV is free, as it takes one message at a time; when it is taken, the
  // next one. A command the TV refused waits with the rest for a tap, never lost.
  function sendNext() {
    if (!voice || voice.sending || !voice.queue.length) return;
    clearTimeout(voice.sendTimer);
    if (running) {
      voice.sendTimer = setTimeout(sendNext, 1000);
      return showWork();
    }
    var text = voice.queue[0], current = voice;
    voice.sending = true;
    fetch(base + '/send', { method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ text: text, voice: true }) })
      .then(function (reply) {
        return reply.json().catch(function () { return {}; }).then(function (body) { return [reply.status, body]; });
      })
      .then(function (result) {
        if (voice !== current) return;
        voice.sending = false;
        if (result[0] === 202 && voice.queue[0] === text) voice.queue.shift();
        trace('send', { status: result[0], count: voice.queue.length });
        if (result[0] === 404 || result[0] === 403) return gone();
        if (result[0] === 409) {
          voice.busy += 1;
          if (voice.busy > BUSY_TRIES) {
            voice.busy = 0;
            return pause(result[1].error || W.voice_busy);
          }
          voice.sendTimer = setTimeout(sendNext, 2000);
          return showWork();
        }
        voice.busy = 0;
        if (result[0] !== 202) return pause(result[1].error || W.voice_offline);
        running = true;
        update({ running: true, status: status.textContent, ready: true });
        poll();
        if (voice.queue.length) voice.sendTimer = setTimeout(sendNext, 1000);
      })
      .catch(function () {
        if (voice !== current) return;
        voice.sending = false;
        trace('send', { status: 0, count: voice.queue.length });
        pause(W.voice_offline);
      });
  }
  // Under the circle, in commands only: the last answer since voice mode opened, which the next one replaces; whether
  // the TV works on the last command, with its last step; and the commands waiting.
  function showWork() {
    if (!voice || readAnswers) {
      work.hidden = queued.hidden = true;
      panel.removeAttribute('data-working');
      return;
    }
    var latest = '', told = [], step = '', counted = false;
    lines.forEach(function (row) {
      if (row.kind === 'user') {
        if (counted && told.length) latest = told.join('\n\n');
        counted = row.time > voice.from;
        told = [];
        step = '';
      } else if (counted && row.kind === 'step') {
        step = row.text;
      } else if (counted && (row.kind === 'answer' || row.kind === 'error' || row.kind === 'note')) {
        told.push(row.text);
      }
    });
    if (counted && told.length) latest = told.join('\n\n');
    latest = plain(latest);
    if (latest !== voice.shown) {
      voice.shown = latest;
      answer.textContent = latest;
      if (latest) trace('answer');
    }
    var busy = running && counted;
    if (busy) panel.setAttribute('data-working', ''); else panel.removeAttribute('data-working');
    work.hidden = !busy;
    work.textContent = busy ? W.voice_working + (step ? '\n' + plain(step) : '') : '';
    queued.hidden = !voice.queue.length;
    queued.textContent = voice.queue.length ? W.voice_queued + ' ' + voice.queue.join(' · ') : '';
  }
  // Whether the answers are read: the switch, its hint, and the look of the screen.
  function showMode() {
    panel.setAttribute('data-mode', readAnswers ? 'read' : 'commands');
    readButton.setAttribute('aria-pressed', readAnswers ? 'true' : 'false');
    readButton.classList.toggle('on', readAnswers);
    readHint.hidden = !readAnswers;
  }

  // What was said, sent as a message of the phone; the TV may be busy, then it waits.
  function askByVoice(text) {
    if (!voice) return;
    // As the TV keeps it, to find it in the conversation.
    text = text.slice(0, 2000);
    voice.text = text;
    if (!voice.busy) voice.since = lines.reduce(function (newest, row) { return Math.max(newest, row.time || 0); }, 0);
    show('thinking', voice.busy ? W.voice_busy : '');
    answer.textContent = '';
    fetch(base + '/send', { method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ text: text, voice: true }) })
      .then(function (reply) {
        return reply.json().catch(function () { return {}; }).then(function (body) { return [reply.status, body]; });
      })
      .then(function (result) {
        if (!voice) return;
        trace('send', { status: result[0] });
        if (result[0] === 404 || result[0] === 403) return gone();
        if (result[0] === 409) {
          voice.busy += 1;
          if (voice.busy > BUSY_TRIES) {
            voice.busy = 0;
            return pause(result[1].error || W.voice_busy);
          }
          show('thinking', W.voice_busy);
          voice.timer = setTimeout(function () { askByVoice(text); }, 2000);
          return;
        }
        voice.busy = 0;
        if (result[0] !== 202) return pause(result[1].error || W.voice_offline);
        voice.pending = true;
        voice.sent = Date.now();
        voice.quiet = 0;
        running = true;
        update({ running: true, status: status.textContent, ready: true });
        poll();
      })
      .catch(function () {
        if (!voice) return;
        trace('send', { status: 0 });
        voice.busy = 0;
        pause(W.voice_offline);
      });
  }

  // The answer of the turn, once the TV is done with it: its answers, errors and notes after the message, read aloud.
  // The message is the first of a phone with its words since it went, as another phone may talk to the TV too.
  function follow() {
    if (!voice || !voice.pending) return;
    var asked = -1, index;
    for (index = 0; index < lines.length; index++) {
      var row = lines[index];
      if (row.kind === 'user' && row.via === 'phone' && row.time > voice.since && row.text === voice.text) {
        asked = index;
        break;
      }
    }
    if (asked < 0) {
      // The TV never took it, as when it failed before writing it.
      if (!running && Date.now() - voice.sent > 20000) {
        voice.pending = false;
        listen('auto');
      }
      return;
    }
    var after = [];
    for (index = asked + 1; index < lines.length && lines[index].kind !== 'user'; index++) after.push(lines[index]);
    // Another message after it: its turn ended, even if the TV now answers that one.
    var over = asked + 1 + after.length < lines.length;
    var told = after.filter(function (row) {
      return row.kind === 'answer' || row.kind === 'error' || row.kind === 'note';
    });
    var steps = after.filter(function (row) { return row.kind === 'step'; });
    if (running && !over) {
      voice.quiet = 0;
      if (steps.length && voice.state === 'thinking') answer.textContent = plain(steps[steps.length - 1].text);
      return;
    }
    // The message is written a moment before the TV says it is answering: a little patience when nothing came yet.
    if (!told.length && !over) {
      voice.quiet = voice.quiet || Date.now();
      if (Date.now() - voice.quiet < 3000) return;
    }
    voice.pending = false;
    var text = told.map(function (row) { return row.text; }).join('\n\n');
    answer.textContent = plain(text);
    if (!text) return listen('auto');
    show('speaking');
    say(text, function () { listen('auto'); });
  }

  // Reading aloud, in pieces, which some browsers cut when they are long. The next turn starts only when it is done,
  // and only once recognition ended, so iOS plays it on the speaker.
  function plain(text) {
    return (text || '').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/\*\*|__|`/g, '').replace(/^\s*[#>]+\s*/gm, '')
      .trim();
  }
  function speakable(text) {
    return plain(text).replace(/^\s*[-•*]\s+/gm, '').replace(/[*_#|]+/g, '').replace(/\s+/g, ' ').trim();
  }
  function pieces(text) {
    var found = [], rest = text;
    while (rest.length > 180) {
      var cut = Math.max(rest.lastIndexOf('. ', 180), rest.lastIndexOf('! ', 180), rest.lastIndexOf('? ', 180));
      if (cut < 60) cut = rest.lastIndexOf(', ', 180);
      if (cut < 60) cut = rest.lastIndexOf(' ', 180);
      if (cut < 1) cut = 180;
      found.push(rest.slice(0, cut + 1).trim());
      rest = rest.slice(cut + 1).trim();
    }
    if (rest) found.push(rest);
    return found;
  }
  function say(text, then) {
    if (!voice) return;
    var parts = speech ? pieces(speakable(text)) : [], index = 0, token = {}, current = null, idle = 0, watch = null;
    stopSpeaking();
    voice.speech = token;
    if (speech && !chosen) pickVoice();
    trace('speak', { parts: parts.length, quality: quality });
    function next() {
      if (!voice || voice.speech !== token) return clearInterval(watch);
      if (index >= parts.length) {
        clearInterval(watch);
        voice.speech = null;
        endedAt = spokeAt = Date.now();
        trace('spoken');
        return then();
      }
      var done = false, utterance = voiced(new SpeechSynthesisUtterance(parts[index++]));
      current = function () { if (!done) { done = true; next(); } };
      utterance.onend = current;
      utterance.onerror = function (event) {
        // A piece that already ended may report a cut later, as on iOS: only the piece being said counts.
        if (done) return;
        trace('speak-error', { code: event && event.error });
        current();
      };
      try { speechSynthesis.speak(utterance); } catch (e) { current(); }
    }
    // Some browsers miss the end of a piece: two quiet seconds also end it.
    watch = setInterval(function () {
      if (!voice || voice.speech !== token) return clearInterval(watch);
      idle = speechSynthesis.speaking || speechSynthesis.pending ? 0 : idle + 1;
      if (idle >= 2 && current) { idle = 0; current(); }
    }, 1000);
    next();
  }

  if (Recognition) {
    talk.hidden = false;
    talk.addEventListener('click', openVoice);
    orb.addEventListener('click', function () {
      if (!voice) return;
      if (voice.state === 'listening' && voice.recognition) {
        // Done speaking: what was heard goes now.
        trace('tap');
        voice.finish(true);
      } else if (voice.state === 'speaking' || voice.state === 'paused') {
        trace('tap');
        voice.offline = false;
        listen('tap');
        sendNext();
      }
    });
    // Whether the answers are read aloud, kept on the phone. Turned on within this tap, the page may speak later.
    readButton.hidden = !speech;
    readButton.addEventListener('click', function () {
      readAnswers = !readAnswers;
      try { localStorage.setItem('easyai.voice-read', readAnswers ? '1' : '0'); } catch (e) {}
      trace('read', { read: readAnswers });
      showMode();
      if (!voice) return;
      if (readAnswers) {
        // The silent word never while it listens: the session starts again after it.
        if (unlocked || voice.state === 'paused') unlock(); else listen('open');
      } else if (voice.state === 'speaking' || voice.state === 'thinking') {
        // No answer to wait for or read any more: it listens.
        listen('tap');
      }
      showWork();
    });
    $('voice-end').addEventListener('click', closeVoice);
    // Hidden, it stops listening and speaking; a tap goes on. An answer awaited is read when seen again.
    document.addEventListener('visibilitychange', function () {
      if (!voice) return;
      if (document.hidden) {
        trace('hidden');
        pause();
        letSleep(voice);
      } else {
        trace('shown');
        keepAwake();
        if (voice.pending) show('thinking');
      }
    });
    window.addEventListener('pagehide', closeVoice);
  }

  // Once, from the QR code of the TV: how to keep the page on the Home Screen.
  var standalone = navigator.standalone || (window.matchMedia && matchMedia('(display-mode: standalone)').matches);
  if (location.hash === '#new') {
    if (!standalone) tip.hidden = false;
    try { history.replaceState(null, '', location.pathname); } catch (e) {}
  }
  $('tip-ok').addEventListener('click', function () { tip.hidden = true; field.focus(); });

  document.addEventListener('visibilitychange', function () { if (!document.hidden) poll(); });
  window.addEventListener('pageshow', function (event) { if (event.persisted) poll(); });
  field.focus();
  poll();
})();
"""


def page(words, language, base, nonce):
    """The page. words are its words in the language of Kodi, by name; base its path, /phone/<key>, for its manifest
    and icon."""
    text = {key: html.escape(value) for key, value in words.items()}
    link = html.escape(base)
    script = SCRIPT.replace("WORDS", json.dumps(words, ensure_ascii=False).replace("</", "<\\/"))
    return ("<!DOCTYPE html><html lang=\"%(language)s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover, "
            "interactive-widget=resizes-content\">"
            "<meta name=\"referrer\" content=\"same-origin\"><meta name=\"theme-color\" content=\"#0E0F11\">"
            "<meta name=\"apple-mobile-web-app-capable\" content=\"yes\">"
            "<meta name=\"mobile-web-app-capable\" content=\"yes\">"
            "<meta name=\"apple-mobile-web-app-title\" content=\"Easy AI\">"
            "<meta name=\"apple-mobile-web-app-status-bar-style\" content=\"black\">"
            "<link rel=\"manifest\" href=\"%(link)s/manifest.webmanifest\">"
            "<link rel=\"apple-touch-icon\" href=\"%(link)s/icon.png\"><link rel=\"icon\" href=\"%(link)s/icon.png\">"
            "<title>Easy AI</title><style>%(style)s</style></head><body>"
            "<header><p class=\"mark\">Easy AI</p><p id=\"status\"></p></header>"
            "<main><div id=\"tip\" class=\"tip\" hidden><p>%(home)s</p><p class=\"private\">%(private)s</p>"
            "<button type=\"button\" id=\"tip-ok\">%(ok)s</button></div>"
            "<div id=\"log\"></div><p id=\"empty\" class=\"empty\" hidden>%(empty)s</p></main>"
            "<footer><p id=\"note\" role=\"status\" hidden></p><form id=\"ask\" autocomplete=\"off\">"
            "<button type=\"button\" id=\"aloud\" class=\"icon\" hidden aria-pressed=\"false\" aria-label=\"%(aloud)s\" "
            "title=\"%(aloud)s\">%(speaker)s</button>"
            "<input id=\"text\" name=\"text\" maxlength=\"2000\" enterkeyhint=\"send\" autocomplete=\"off\" "
            "autocapitalize=\"sentences\" placeholder=\"%(placeholder)s\" aria-label=\"%(placeholder)s\">"
            "<button type=\"button\" id=\"talk\" class=\"icon talk\" hidden aria-label=\"%(voice)s\" "
            "title=\"%(voice)s\">%(wave)s</button><button type=\"submit\" id=\"send\">%(send)s</button>"
            "<button type=\"button\" id=\"stop\" hidden>%(stop)s</button></form></footer>"
            "<div id=\"voice\" class=\"voice\" hidden role=\"dialog\" aria-modal=\"true\" aria-label=\"%(voice)s\">"
            "<div class=\"voice-top\"><p class=\"mark\">Easy AI</p>"
            "<button type=\"button\" id=\"voice-read\" class=\"read\" hidden aria-pressed=\"false\">%(speaker)s"
            "<span>%(read_answers)s</span></button></div>"
            "<p id=\"voice-read-hint\" class=\"voice-read-hint\" hidden>%(read_hint)s</p><div class=\"stage\">"
            "<button type=\"button\" id=\"orb\" class=\"orb\" aria-label=\"%(listening)s\"></button>"
            "<p id=\"voice-status\" class=\"voice-status\" role=\"status\" aria-live=\"polite\"></p>"
            "<p id=\"voice-hint\" class=\"voice-hint\"></p><p id=\"voice-heard\" class=\"voice-heard\"></p>"
            "<p id=\"voice-work\" class=\"voice-work\" role=\"status\" hidden></p>"
            "<p id=\"voice-queue\" class=\"voice-queue\" hidden></p>"
            "<p id=\"voice-answer\" class=\"voice-answer\" aria-live=\"polite\"></p></div>"
            "<button type=\"button\" id=\"voice-end\" class=\"end\">%(close)s<span>%(end)s</span></button></div>"
            "<script nonce=\"%(nonce)s\">%(script)s</script></body></html>") % dict(
        text, language=html.escape(language), link=link, style=STYLE, speaker=SPEAKER, wave=WAVE, close=CLOSE,
        nonce=html.escape(nonce), script=script)


def manifest(base):
    """The manifest of the page, so it opens on its own, as an app, from the Home Screen."""
    return {"name": "Easy AI", "short_name": "Easy AI", "start_url": base, "scope": base, "display": "standalone",
            "background_color": "#0E0F11", "theme_color": "#0E0F11",
            "icons": [{"src": base + "/icon.png", "sizes": "512x512", "type": "image/png"}]}


# The names of the settings of the phone, in its own language, which may not be the one of the TV, as an iPhone in
# English beside Kodi in Portuguese: iOS 26 and Android.
SETTINGS = {
    "en": {"allow": "Allow", "install": "Install", "continue": "Continue",
           "profiles": "Settings → General → VPN & Device Management",
           "trust": "Settings → General → About → Certificate Trust Settings",
           "android": "Settings → Security → Encryption & credentials → Install a certificate → "
                      "CA certificate"},
    "pt": {"allow": "Permitir", "install": "Instalar", "continue": "Continuar",
           "profiles": "Ajustes → Geral → VPN e Gerenciamento de Dispositivo",
           "trust": "Ajustes → Geral → Sobre → Certificados Confiáveis",
           "android": "Configurações → Segurança → Criptografia e credenciais → "
                      "Instalar um certificado → Certificado de CA"},
}

TRUST_STYLE = """
h1 { font-size: 1.35rem; line-height: 1.25; margin: .2rem 0 .8rem; }
ol { padding-left: 1.3rem; margin: 1rem 0; }
li { margin: 0 0 .9rem; padding-left: .2rem; }
b { font-weight: 600; }
a.button { display: inline-block; margin-top: .5rem; border-radius: 22px; padding: .6rem 1.1rem;
  background: var(--accent); color: #fff; font-weight: 600; text-decoration: none; }
.actions { margin: 1.2rem 0; }
.actions button { width: 100%; }
.quiet { color: var(--accent); }
.other { border-top: 1px solid var(--raised); margin-top: 1.6rem; padding-top: .6rem; }
"""

TRUST_SCRIPT = r"""
(function () {
  var W = WORDS, C = PLACES;
  function $(id) { return document.getElementById(id); }
  var language = (navigator.language || 'en').toLowerCase().slice(0, 2);
  var names = C.settings[language] || C.settings.en;
  names.name = C.name;
  // The words of the TV, with the names of the settings of the phone, in bold, in place of {allow}, {name} and others.
  function fill(element, words) {
    words.split(/(\{\w+\})/).forEach(function (part) {
      var key = /^\{(\w+)\}$/.exec(part);
      if (key && names[key[1]] !== undefined) {
        var bold = document.createElement('b');
        bold.textContent = names[key[1]];
        element.appendChild(bold);
      } else if (part) {
        element.appendChild(document.createTextNode(part));
      }
    });
  }
  Array.prototype.forEach.call(document.querySelectorAll('[data-words]'), function (element) {
    fill(element, W[element.getAttribute('data-words')]);
  });
  var agent = navigator.userAgent;
  var android = /Android/i.test(agent);
  var apple = /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && navigator.maxTouchPoints > 1);
  $('ios').hidden = android;
  $('android').hidden = apple;

  // A phone that trusts the certificate of the TV gets an answer from it, any; one that does not cannot connect.
  var secure = 'https://' + location.hostname + ':' + C.port, checking = false;
  function check(again) {
    if (checking) return;
    checking = true;
    $('checking').hidden = false;
    $('not-yet').hidden = true;
    var done = false, controller = window.AbortController ? new AbortController() : null;
    function finish(trusted) {
      if (done) return;
      done = true;
      checking = false;
      clearTimeout(timer);
      if (trusted) { location.replace(secure + C.base); return; }
      $('checking').hidden = true;
      $('steps').hidden = false;
      $('not-yet').hidden = !again;
    }
    var timer = setTimeout(function () { if (controller) controller.abort(); finish(false); }, 6000);
    fetch(secure + C.base + '/trusted', { mode: 'no-cors', cache: 'no-store', credentials: 'omit',
                          signal: controller ? controller.signal : undefined })
      .then(function () { finish(true); }, function () { finish(false); });
  }
  $('continue').addEventListener('click', function () { check(true); });
  // Back from the settings, it checks again by itself.
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && !$('steps').hidden) check(false);
  });
  check(false);
})();
"""


def trust(words, language, base, port, name, nonce):
    """The page that opens first from the QR code of Phone, at base, /pair/<token>, while the server has HTTPS on port:
    it goes on to the same address on HTTPS when the phone trusts the certificate of the TV, named name, and else says
    how to install it, from base/easy-ai-tv.pem on an iPhone and base/easy-ai-tv.cer on Android, or goes on without, to
    base/plain."""
    text = {key: html.escape(value) for key, value in words.items()}
    link = html.escape(base)
    places = {"port": port, "base": base, "name": name, "settings": SETTINGS}
    # PLACES first: the words of the TV, which translators write, could hold that word; PLACES holds no WORDS.
    script = TRUST_SCRIPT.replace("PLACES", json.dumps(places, ensure_ascii=False).replace("</", "<\\/")) \
        .replace("WORDS", json.dumps(words, ensure_ascii=False).replace("</", "<\\/"))
    return ("<!DOCTYPE html><html lang=\"%(language)s\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">"
            "<meta name=\"referrer\" content=\"same-origin\"><meta name=\"theme-color\" content=\"#0E0F11\">"
            "<title>Easy AI</title><style>%(style)s</style></head><body>"
            "<header><p class=\"mark\">Easy AI</p></header><main>"
            "<p id=\"checking\" class=\"note\" role=\"status\">%(checking)s</p>"
            "<div id=\"steps\" hidden><h1>%(title)s</h1><p>%(why)s</p>"
            "<ol id=\"ios\"><li><span data-words=\"ios_download\"></span><br>"
            "<a class=\"button\" href=\"%(link)s/easy-ai-tv.pem\">%(install)s</a></li>"
            "<li data-words=\"ios_install\"></li><li data-words=\"ios_trust\"></li><li>%(back)s</li></ol>"
            "<div id=\"android\"><p data-words=\"android\"></p>"
            "<a class=\"button\" href=\"%(link)s/easy-ai-tv.cer\" download=\"easy-ai-tv.cer\">%(download)s</a></div>"
            "<p id=\"not-yet\" class=\"error\" role=\"status\" hidden>%(not_yet)s</p>"
            "<div class=\"actions\"><button type=\"button\" id=\"continue\">%(continue)s</button></div>"
            "<div class=\"other\"><p class=\"note\">%(skip_detail)s</p>"
            "<a class=\"quiet\" id=\"skip\" href=\"%(link)s/plain\">%(skip)s</a></div></div></main>"
            "<script nonce=\"%(nonce)s\">%(script)s</script></body></html>") % dict(
        text, language=html.escape(language), link=link, style=STYLE + TRUST_STYLE, nonce=html.escape(nonce),
        script=script)
