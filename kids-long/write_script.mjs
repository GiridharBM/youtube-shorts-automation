import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

const args = {};
for (let i = 2; i < process.argv.length; i += 2) {
  args[process.argv[i].replace(/^--/, '')] = process.argv[i + 1];
}
const dir = path.resolve(args.dir || '.');
const repoRoot = path.resolve(import.meta.dirname, '..');
const topic = (args.topic || 'auto').trim();
const length = String(args.length || '12');
const model = (args.model || 'opencode-go/subq-savant-1.4-free').trim();
const style = (args.style || 'inside-out').trim();

const STYLE_NOTES = {
  'inside-out': 'Flat 2D cutaway explainer. Show simple inner workings with bright labels and friendly arrows.',
  'stick-story': 'Simple stick-figure characters with bold outlines and expressive poses. Tell the story through clear actions.',
  'tall-tale': 'Playful exaggerated characters in a sunny, simple world. Big smiles, gentle humour, no scary moments.',
  'paper-atlas': 'Cut-paper shapes and simple maps/collages. Soft shadows, craft look, no photorealism.',
  'deep-dive': 'Clean bright diagrams with zoomed-in details and gentle infographic panels. No dark or technical clutter.',
  'night-file': 'Calm dusk palette with soft stars and lanterns. Keep it cosy and reassuring, never frightening.'
};

const minutes = Number(length);
if (!Number.isFinite(minutes) || minutes < 1 || minutes > 15) {
  throw new Error(`length must be between 1 and 15 minutes, got ${length}`);
}
const beatsTarget = Math.max(4, Math.round(minutes * 11.5));
const wordsTarget = beatsTarget * 12;

const basePrompt = fs.readFileSync(path.join(repoRoot, 'kids-long', 'prompt.md'), 'utf8');
const styleNote = STYLE_NOTES[style] || STYLE_NOTES['inside-out'];
const prompt = `${basePrompt}\n\nTASK:\nTopic: ${topic === 'auto' ? 'choose a fresh, original kids learning topic' : topic}\nLength: ${length} minutes\nStyle: ${style} — ${styleNote}\nBeat count: ${beatsTarget} (allow at most 2 either way)\nTotal narration words: about ${wordsTarget}\n`;

const models = [model, 'opencode-go/subq-savant-1.4-free', 'opencode-go/beam-contributor', 'opencode-go/iceman-contributor-free'];
const unique = [...new Set(models)];

function extractJson(raw) {
  const start = raw.indexOf('{');
  const end = raw.lastIndexOf('}');
  if (start < 0 || end <= start) return null;
  try {
    return JSON.parse(raw.slice(start, end + 1));
  } catch {
    return null;
  }
}

function validate(data) {
  const problems = [];
  for (const key of ['topic', 'title', 'description', 'beats']) {
    if (!data[key]) problems.push(`missing ${key}`);
  }
  if (problems.length) return problems;
  if (!Array.isArray(data.beats)) return ['beats must be an array'];
  if (Math.abs(data.beats.length - beatsTarget) > 2) {
    problems.push(`need ~${beatsTarget} beats, got ${data.beats.length}`);
  }
  let words = 0;
  for (const [i, beat] of data.beats.entries()) {
    if (!beat || typeof beat.text !== 'string' || !beat.text.trim()) problems.push(`beat ${i} has no text`);
    words += String(beat?.text || '').split(/\s+/).filter(Boolean).length;
    if (!String(beat?.overlay || '').trim()) beat.overlay = String(beat.text || '').split(/\s+/).slice(0, 2).join(' ').toUpperCase();
    if (!String(beat?.visual || '').trim()) beat.visual = 'bright simple 2D learning scene';
  }
  if (words < wordsTarget * 0.5 || words > wordsTarget * 1.7) {
    problems.push(`narration is ${words} words, target ${wordsTarget}`);
  }
  if (String(data.title).length > 100) problems.push('title too long');
  return problems;
}

let script = null;
for (const [i, currentModel] of unique.entries()) {
  if (i > 0) {
    console.log(`Retrying with free model ${currentModel}`);
    execFileSync('sleep', [String(Math.min(i, 8))], { stdio: 'inherit' });
  }
  console.log(`Writing kids script with ${currentModel}`);
  let raw = '';
  try {
    raw = execFileSync('opencode', [
      'run', '--standalone', '--model', currentModel,
      '--agent', 'build', '--auto', '--archived', prompt
    ], { cwd: dir, encoding: 'utf8', timeout: 30 * 60 * 1000, stdio: ['ignore', 'pipe', 'pipe'] });
  } catch (err) {
    console.error(`Model ${currentModel} failed: ${String(err.stderr || err.message || err).slice(-300)}`);
    script = null;
    continue;
  }
  script = extractJson(raw);
  const problems = script ? validate(script) : ['no JSON object found'];
  if (script && problems.length === 0) break;
  console.error(`Rejected: ${problems.join('; ')}`);
  script = null;
}
if (!script) {
  throw new Error('opencode never returned a usable kids script');
}

script.tags = Array.isArray(script.tags) ? script.tags.slice(0, 15).map(t => String(t).slice(0, 30)) : ['kids', 'learning'];
script.description = String(script.description || '').slice(0, 4900);
fs.mkdirSync(path.join(dir, 'build'), { recursive: true });
fs.writeFileSync(path.join(dir, 'build', 'script.json'), `${JSON.stringify(script, null, 2)}\n`);
console.log(`Script ready: ${script.beats.length} beats, ${script.title}`);
