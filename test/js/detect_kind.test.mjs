// Run: node --test test/js/detect_kind.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { detectKind, detectSettings } from '../../src/components/home_chat/detect_kind.js';

const CASES = [
  ['A perfume bottle on wet black stone, studio photo', 'image'],
  ['make an image of a cat astronaut', 'image'],
  ['poster for a summer sale', 'image'],
  ['logo for a coffee shop called Dune', 'image'],
  ['Slow dolly in on a barista pouring latte art', 'video'],
  ['a video of a photo shoot backstage', 'video'],
  ['animate image 1', 'video'],
  ['Drone shot over a desert road at sunrise', 'video'],
  ['film a dog surfing at sunset', 'video'],
  ['8 second clip of waves, 9:16', 'video'],
  ['Warm lo-fi beat with soft piano, 80 bpm', 'music'],
  ['compose a jingle for our bakery', 'music'],
  ['uplifting cinematic soundtrack for a launch', 'music'],
  ['write a song about the sea', 'music'],
  ['voice-over: Welcome to our store', 'voice'],
  ['narrate this: the city never sleeps', 'voice'],
  ['say welcome to the demo in a warm voice', 'voice'],
  ['read this aloud please', 'voice'],
  ['A 30-second ad for an electric bike in the city', 'film'],
  ['make a short film about a lighthouse keeper', 'film'],
  ['a commercial for our new sneakers', 'film'],
  ['trailer for a sci-fi movie', 'film'],
  ['a product photo, no music', 'image'],
  ['a video without voice', 'video'],
  ['how does the film feature work', null],
  ['what can you make?', null],
  ['why did the video fail?', null],
  ['can you make a video of a fox in the snow?', 'video'],
  ['hello', null],
  ['a red bicycle in the rain', null],
  ['thanks!', null],
  ['tell me a story', null],
  ['make me a story about a robot', 'film'],
  ['صورة لزجاجة عطر على حجر أسود', 'image'],
  ['فيديو لطائرة فوق الصحراء', 'video'],
  ['أغنية هادئة مع بيانو', 'music'],
  ['تعليق صوتي: أهلا بكم', 'voice'],
  ['فيلم قصير عن حارس منارة', 'film'],
  ['كيف تعمل ميزة الفيلم', null],
];

for (const [text, want] of CASES) {
  test(`${JSON.stringify(text)} -> ${want}`, () => {
    const got = detectKind(text);
    assert.equal(got ? got.kind : null, want);
  });
}

// ------------------------------------------------------------ detectSettings
// Field shapes as services/studio_options.py builds them (trimmed).

const opts = (list) => list.map((v) => (Array.isArray(v) ? { value: v[0], label: v[1] } : { value: v, label: v }));
const byModel = (map) => Object.fromEntries(Object.entries(map).map(([m, list]) => [m, { default: list[0], options: opts(list) }]));
const WIDE = ['1:1', '3:2', '2:3', '3:4', '4:3', '1:4', '4:1', '4:5', '5:4', '1:8', '8:1', '9:16', '16:9', '21:9'];
const IMAGE = [
  { name: 'model', default: 'gemini-nano-banana-2.1', options: opts([
    ['gemini-3-pro-image', 'Nano Banana Pro · Gemini 3 Pro Image'],
    ['gemini-3.1-flash-image', 'Nano Banana 2 · Gemini 3.1 Flash Image'],
    ['gemini-3.1-flash-lite-image', 'Nano Banana 2 Lite · Gemini 3.1 Flash-Lite Image'],
    ['gemini-nano-banana-2.1', 'Nano Banana 2.1'],
  ]) },
  { name: 'aspect', default: '1:1', options: [], by_model: byModel({
    'gemini-3-pro-image': ['1:1', '3:2', '2:3', '3:4', '4:3', '4:5', '5:4', '9:16', '16:9', '21:9'],
    'gemini-3.1-flash-image': WIDE, 'gemini-3.1-flash-lite-image': WIDE, 'gemini-nano-banana-2.1': WIDE,
  }) },
  { name: 'size', default: '1K', options: [], by_model: byModel({
    'gemini-3-pro-image': ['1K', '2K', '4K'], 'gemini-3.1-flash-image': ['512', '1K', '2K', '4K'],
    'gemini-3.1-flash-lite-image': ['1K'], 'gemini-nano-banana-2.1': ['1K', '2K', '4K'],
  }) },
];
const VIDEO = [
  { name: 'model', default: 'gemini-omni-1.2-flash', options: opts([
    ['gemini-omni-1.2-flash', 'Gemini Omni 1.2 Flash'], ['veo-3.1', 'Veo 3.1'], ['veo-3.1-fast', 'Veo 3.1 Fast'],
  ]) },
  { name: 'aspect', default: '16:9', options: [], by_model: byModel({ 'gemini-omni-1.2-flash': ['16:9', '9:16'], 'veo-3.1': ['16:9', '9:16'], 'veo-3.1-fast': ['16:9'] }) },
  { name: 'duration', default: '8', options: [], by_model: byModel({ 'gemini-omni-1.2-flash': ['4', '6', '8', '10'], 'veo-3.1': ['4', '6', '8'], 'veo-3.1-fast': ['8'] }) },
  { name: 'resolution', default: '720p', options: [], by_model: byModel({ 'gemini-omni-1.2-flash': ['360p', '720p', '1080p', '4k'], 'veo-3.1': ['720p', '1080p'], 'veo-3.1-fast': ['720p'] }) },
];
const MUSIC = [
  { name: 'model', default: 'lyria-3-pro-preview', options: opts([['lyria-002', 'Lyria 2'], ['lyria-3-clip-preview', 'Lyria 3 Clip'], ['lyria-3-pro-preview', 'Lyria 3 Pro']]) },
  { name: 'count', default: '1', options: [], by_model: byModel({ 'lyria-002': ['1', '2', '3', '4'], 'lyria-3-clip-preview': ['1'], 'lyria-3-pro-preview': ['1'] }) },
];

const SETTINGS = [
  // The audit's example: the model first, then what that model offers.
  [IMAGE, 'a 2k 16:9 image with nano banana pro', {}, { model: 'gemini-3-pro-image', size: '2K', aspect: '16:9' }],
  [IMAGE, 'nano-banana-pro poster', {}, { model: 'gemini-3-pro-image' }],
  [IMAGE, 'with nano banana 2, 512 square', {}, { model: 'gemini-3.1-flash-image', size: '512', aspect: '1:1' }],
  [IMAGE, 'nano banana 2.1, 4K', {}, { model: 'gemini-nano-banana-2.1', size: '4K' }],
  [IMAGE, 'use lite for a quick sketch', {}, { model: 'gemini-3.1-flash-lite-image' }],
  [IMAGE, 'nano banana lite', {}, { model: 'gemini-3.1-flash-lite-image' }],
  // "nano banana" alone fits several models equally: none is picked.
  [IMAGE, 'nano banana, a cat', {}, {}],
  // Only values the model offers: Pro has no 1:8, Lite has no 2K.
  [IMAGE, 'a 1:8 banner with nano banana pro', {}, { model: 'gemini-3-pro-image' }],
  [IMAGE, 'a 1:8 banner', { model: 'gemini-3.1-flash-image' }, { aspect: '1:8' }],
  [IMAGE, 'a 2k photo', { model: 'gemini-3.1-flash-lite-image' }, {}],
  [IMAGE, 'a vertical poster', {}, { aspect: '9:16' }],
  [IMAGE, 'a professional headshot', {}, {}],
  [IMAGE, 'two dogs at 10:30', {}, {}],
  [VIDEO, '8s clip of waves, 9:16', {}, { aspect: '9:16', duration: '8' }],
  [VIDEO, 'a 6 second video in 1080p', {}, { duration: '6', resolution: '1080p' }],
  [VIDEO, 'a 4k drone shot', {}, { resolution: '4k' }],
  [VIDEO, 'with veo, 6-second clip', {}, { model: 'veo-3.1', duration: '6' }],
  [VIDEO, 'veo fast', {}, { model: 'veo-3.1-fast' }],
  [VIDEO, 'omni, 10 seconds', { model: 'veo-3.1' }, { model: 'gemini-omni-1.2-flash', duration: '10' }],
  [VIDEO, 'a 30 second video', {}, {}],
  [MUSIC, 'four tracks of lo-fi with lyria 2', {}, { model: 'lyria-002', count: '4' }],
  [MUSIC, '3 songs', { model: 'lyria-3-pro-preview' }, {}],
  [MUSIC, 'lyria 3 clip, upbeat', {}, { model: 'lyria-3-clip-preview' }],
  [IMAGE, '', {}, {}],
];

for (const [fields, text, current, want] of SETTINGS) {
  test(`settings ${JSON.stringify(text)} -> ${JSON.stringify(want)}`, () => {
    assert.deepEqual(detectSettings(text, fields, current), want);
  });
}
