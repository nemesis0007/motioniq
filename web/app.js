const $ = (selector) => document.querySelector(selector);
const all = (selector) => document.querySelectorAll(selector);
const read = async (name) => {
  const res = await fetch('/assets/' + name);
  if (!res.ok) throw new Error('Could not load ' + name);
  return res.json();
};
const [observations, tracking, rules] = await Promise.all([
  read('wheel-observations.json'), read('assembly101-wheel-metrics.json'), read('rules.json')
]);
const replay = $('#replay');
const uploadPlayer = $('#upload-player');
const notes = [];
let source = { name: 'Assembly101 wheel study', duration: 25 };
let uploadUrl;

function page(name) {
  for (const node of all('main > section')) node.hidden = node.id !== name;
  for (const button of all('[data-page]')) {
    if (button.dataset.page === name) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  if (name !== 'workstation') replay.pause();
  if (name !== 'videos') uploadPlayer.pause();
}
for (const button of all('[data-page], [data-go]'))
  button.onclick = () => page(button.dataset.page || button.dataset.go);
for (const button of all('[data-result]')) {
  button.onclick = () => {
    for (const tab of all('[data-result]')) tab.setAttribute('aria-pressed', String(tab === button));
    for (const panel of all('.result')) panel.hidden = panel.id !== button.dataset.result;
  };
}
function updateReplay() {
  const time = replay.currentTime;
  const phase = observations.phases.find(({end}) => time < end) ?? observations.phases.at(-1);
  const event = observations.counts.findLast(({start}) => time >= start);
  $('#live-count').textContent = event.wheels;
  $('#live-left').textContent = phase.left;
  $('#live-right').textContent = phase.right;
}
replay.addEventListener('timeupdate', updateReplay);
replay.addEventListener('seeked', updateReplay);
for (const button of all('[data-seek]')) button.onclick = () => { replay.currentTime = Number(button.dataset.seek); };
$('#overlay').onchange = ({target}) => {
  const time = replay.currentTime;
  const wasPlaying = !replay.paused;
  replay.src = '/assets/assembly101-wheel-' + (target.checked ? 'play-by-play' : 'demo') + '.webm';
  replay.addEventListener('loadedmetadata', () => {
    replay.currentTime = time;
    if (wasPlaying) replay.play().catch(() => {});
  }, {once: true});
};
function appendText(container, text) {
  const row = document.createElement('p');
  row.className = 'phase';
  row.textContent = text;
  container.append(row);
}
for (const phase of observations.phases)
  appendText($('#phases'), `${phase.start}–${phase.end} s · Left: ${phase.left} · Right: ${phase.right}`);
for (const hand of ['Left', 'Right']) {
  const handRate = Math.round(100 * tracking.hand_frames[hand] / tracking.frames);
  const forearmRate = Math.round(100 * tracking.forearm_frames[hand] / tracking.frames);
  appendText($('#coverage'), `${hand}: hand ${handRate}%, forearm ${forearmRate}%, wrist path ${tracking.wrist_travel_px[hand]} px`);
}
$('#upload').onchange = ({target}) => {
  if (!target.files[0]) return;
  if (uploadUrl) URL.revokeObjectURL(uploadUrl);
  const file = target.files[0];
  uploadUrl = URL.createObjectURL(file);
  source = {name: file.name, duration: null};
  $('#review-source').textContent = 'Source: ' + source.name;
  uploadPlayer.src = uploadUrl;
  uploadPlayer.hidden = false;
  uploadPlayer.onloadedmetadata = () => { if (Number.isFinite(uploadPlayer.duration)) source.duration = uploadPlayer.duration; };
};
$('#annotation').onsubmit = (event) => {
  event.preventDefault();
  const fields = Object.fromEntries(new FormData(event.target));
  const start = Number(fields.start), end = Number(fields.end);
  if (end <= start || (source.duration !== null && end > source.duration)) {
    $('#review-status').textContent = 'Enter a valid start and end within the clip.';
    return;
  }
  notes.push({...fields, start, end, source: source.name});
  appendText($('#notes'), `${start}–${end} s · ${fields.hand} hand · ${fields.action} · ${source.name}${fields.note ? ' · ' + fields.note : ''}`);
  $('#review-status').textContent = 'Motion added to the review record.';
  event.target.reset();
};
const distanceInput = $('#distance');
function timeFor(distance) {
  const rule = distance <= rules.reach_threshold_cm ? rules.reach.at_or_below : rules.reach.above;
  return {distance, tmu: rule.tmu, seconds: rule.tmu * rules.seconds_per_tmu, rule: rule.id};
}
const baseline = timeFor(40);
let candidate = baseline;
function updateLayout() {
  candidate = timeFor(Number(distanceInput.value));
  const delta = candidate.seconds - baseline.seconds;
  $('#reach-label').textContent = `${candidate.distance} cm`;
  $('#baseline').textContent = baseline.seconds.toFixed(3) + ' s';
  $('#candidate').textContent = candidate.seconds.toFixed(3) + ' s';
  $('#layout-rule').textContent = `${candidate.distance} cm uses ${candidate.rule} · ${candidate.tmu} TMU · ${delta === 0 ? 'same timing band' : Math.abs(delta).toFixed(3) + ' s less than baseline'}.`;
  const x = 136 + 4 * candidate.distance;
  $('#bin').setAttribute('transform', `translate(${x},0)`);
  $('#reach-line').setAttribute('d', `M136 81H${x}`);
}
distanceInput.oninput = updateLayout;
for (const button of all('[data-distance]')) button.onclick = () => {
  distanceInput.value = button.dataset.distance;
  updateLayout();
};
$('#export').onclick = () => {
  const record = {source: 'Assembly101 · Sener et al. · CC BY-NC 4.0', observations, tracking, notes, layout: {baseline, candidate, rules}};
  const url = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2)], {type: 'application/json'}));
  const download = document.createElement('a');
  download.href = url; download.download = 'motioniq-evidence.json'; download.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
updateLayout();
