/**
 * Copyright 2026 Google LLC
 *
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

/**
 * detectKind(text): what the Home box is being asked to make, read live while
 * the person types. Returns { kind, word } or null (plain chat).
 *
 * Rules, in order:
 * 1. Questions about the app ("how does the film feature work?") stay chat,
 *    unless they ask for something ("can you make a video of...").
 * 2. Each media word scores for its type. A word right after a making verb
 *    ("make a song", "generate a photo") counts double, and the first media
 *    word in the text wins a tie ("a video of a photo shoot" is a video).
 * 3. "no music", "without voice", "not a video" don't count.
 * 4. A bare description with no media word ("a red bicycle in the rain")
 *    stays chat: the chat picks for itself.
 *
 * English and Arabic. Pure function, no DOM: test/js/detect_kind.test.mjs.
 *
 * detectSettings(text, fields, current), below, reads the settings the same
 * way: a model name, a shape, a size, a length or a count in the text.
 */

const WORDS = {
  image: [
    'image', 'images', 'photo', 'photos', 'picture', 'pictures', 'pic', 'poster', 'posters', 'logo', 'logos',
    'illustration', 'drawing', 'painting', 'portrait', 'render', 'thumbnail', 'banner', 'wallpaper', 'headshot',
    'product shot', 'still', 'photograph', 'artwork', 'icon', 'sticker', 'mockup', 'flyer',
    'صورة', 'صور', 'رسمة', 'شعار', 'ملصق', 'لوحة',
  ],
  video: [
    'video', 'videos', 'clip', 'clips', 'footage', 'animation', 'animate', 'animated', 'b-roll', 'reel', 'reels',
    'drone shot', 'dolly', 'timelapse', 'time-lapse', 'slow motion', 'slow-mo', 'cinemagraph',
    'فيديو', 'مقطع', 'تحريك', 'لقطة',
  ],
  music: [
    'music', 'song', 'songs', 'beat', 'beats', 'track', 'tracks', 'jingle', 'soundtrack', 'melody', 'tune',
    'instrumental', 'lo-fi', 'lofi', 'score', 'theme music', 'background music', 'bpm', 'loop',
    'موسيقى', 'أغنية', 'لحن', 'نغمة',
  ],
  voice: [
    'voice', 'voiceover', 'voice-over', 'voice over', 'narrate', 'narration', 'narrator', 'read aloud', 'read this',
    'say', 'speak', 'speech', 'tts', 'text to speech', 'announcement', 'podcast intro', 'audio message',
    'صوت', 'تعليق صوتي', 'اقرأ', 'قل',
  ],
  film: [
    'film', 'short film', 'movie', 'ad', 'advert', 'commercial', 'trailer', 'story', 'storyboard', 'scenario',
    'short story', 'teaser', 'promo film', 'brand film', 'mini series',
    'فيلم', 'إعلان', 'قصة', 'دعاية',
  ],
};

const VERBS = [
  'make', 'create', 'generate', 'produce', 'draw', 'paint', 'design', 'render', 'shoot', 'film', 'animate',
  'compose', 'write', 'record', 'give me', 'build', 'turn', 'convert', 'i want', 'i need', "let's make", 'show me',
  'اصنع', 'أنشئ', 'انشئ', 'ارسم', 'صمم', 'أريد', 'اريد', 'حول', 'اعمل', 'سو',
];

const NEGATIONS = ['no', 'not', 'without', "don't", 'dont', 'never', 'بدون', 'لا', 'ليس', 'غير'];

// Starts of questions about the app rather than requests.
const QUESTION = /^(how|what|why|when|where|who|which|is|are|does|do|did|explain|tell me about)\b|^(كيف|ماذا|ما|لماذا|متى|هل|اشرح)(\s|$)/i;
const ASKS_FOR = /\b(can|could|would|will) you (please )?(make|create|generate|draw|design|animate|compose|write|turn|give)\b/i;

function escape(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

// One regex per word: whole words in Latin script; Arabic may carry a prefix
// (ال, و, ب) so it only needs a boundary on the right.
function pattern(word) {
  const arabic = /[؀-ۿ]/.test(word);
  const body = escape(word).replace(/ /g, '[\\s-]+');
  return arabic ? new RegExp(`${body}(?![\\u0600-\\u06ff])`, 'g') : new RegExp(`(?<![\\w-])${body}(?![\\w-])`, 'gi');
}

const MATCHERS = Object.fromEntries(Object.entries(WORDS).map(([k, list]) => [k, list.map((w) => [w, pattern(w)])]));
const VERB_RE = new RegExp(`(?<![\\w])(${VERBS.map(escape).join('|')})(?![\\w])`, 'gi');

function negated(text, index) {
  const before = text.slice(Math.max(0, index - 14), index).toLowerCase().trim().split(/\s+/);
  const last = before.slice(-2);
  return last.some((w) => NEGATIONS.includes(w.replace(/[^\w؀-ۿ']/g, '')));
}

/** { kind, word } for the type the text asks for, or null. */
export function detectKind(raw) {
  const text = String(raw || '').trim();
  if (text.length < 3) return null;
  const lower = text.toLowerCase();
  const question = (QUESTION.test(lower) || /\?\s*$/.test(lower)) && !ASKS_FOR.test(lower);
  if (question) return null;

  const verbs = [];
  for (const m of lower.matchAll(VERB_RE)) verbs.push(m.index + m[0].length);

  const scores = {};
  const first = {};
  const found = {};
  for (const [kind, list] of Object.entries(MATCHERS)) {
    for (const [word, re] of list) {
      re.lastIndex = 0;
      for (const m of text.matchAll(re)) {
        if (negated(text, m.index)) continue;
        // "say" and "story" are common words: they only count after a verb.
        const weak = ['say', 'speak', 'story', 'ad', 'still', 'score', 'loop', 'icon', 'قل', 'قصة'].includes(word);
        const afterVerb = verbs.some((end) => m.index >= end && m.index - end <= 12);
        const sized = word === 'ad' && /(second|sec|minute|min|tv|video|radio|an|our)[\s-]+$/i.test(text.slice(0, m.index));
        if (weak && !afterVerb && !sized && m.index > 0) continue;
        const points = (afterVerb ? 2 : 1) + (word.includes(' ') ? 0.5 : 0);
        scores[kind] = (scores[kind] || 0) + points;
        if (first[kind] === undefined || m.index < first[kind]) { first[kind] = m.index; found[kind] = m[0]; }
      }
    }
  }
  // Animating something is always a video, whatever it animates.
  if (/(?<![w])animat(e|ed|ing)(?![w])|تحريك|حرك/i.test(text)) scores.video = (scores.video || 0) + 3;
  // "film" is also a verb ("film a dog surfing" is a video).
  if (scores.film && /^\s*film\s+(a|an|the|my|our|some)\b/i.test(text)) {
    scores.video = (scores.video || 0) + scores.film;
    first.video = Math.min(first.video ?? Infinity, 0);
    found.video = found.video || 'film';
    delete scores.film;
  }
  const kinds = Object.keys(scores);
  if (!kinds.length) return null;
  kinds.sort((a, b) => (scores[b] - scores[a]) || (first[a] - first[b]));
  return { kind: kinds[0], word: found[kinds[0]] };
}

// ------------------------------------------------------------ settings

// Words in a model's name that grade it (optional when matching) rather than
// name it ("nano banana" names it, "pro" grades it).
const TIER_WORDS = new Set(['pro', 'lite', 'fast', 'flash', 'clip', 'max', 'mini', 'ultra', 'preview', 'standard', 'hd']);
// Grades that also pick a model on their own ("make it with lite").
const ALONE_WORDS = new Set(['lite']);
// Words in a name that say nothing about which model it is.
const FILLER = new Set(['gemini', 'image', 'model', 'google', 'by', 'the']);
const NUMBER_WORDS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
const COUNT_NOUNS = 'images|pictures|photos|pics|versions|variations|options|videos|clips|tracks|songs|takes';

/** Lower case, hyphens and underscores as spaces ("nano-banana-pro"). */
function plain(s) {
  return String(s || '').toLowerCase().replace(/[-_]+/g, ' ');
}

/** Does `word` appear as a whole word ("2" is not part of "2.1" or "2k"). */
function hasWord(text, word) {
  const re = new RegExp(`(?<![\\w.])${escape(word)}(?![\\w]|\\.\\d)`, 'i');
  return re.test(text);
}

/** A model option's name as words: the nickname part of "Nano Banana Pro · Gemini 3 Pro Image". */
function nameWords(label) {
  const nick = String(label || '').split('·')[0];
  return plain(nick).replace(/[()]/g, ' ').split(/\s+/).filter((w) => w && !FILLER.has(w));
}

/**
 * The model the text names, from the model field's options, or ''.
 * Every naming word must be there ("nano banana", "veo", "omni"); grades and
 * versions ("pro", "2.1") add points. The most points wins, then the name
 * with the fewest words left unsaid ("veo" is Veo 3.1, not Veo 3.1 Fast).
 * Two names that fit equally well ("nano banana") pick nothing.
 */
function pickModel(text, options) {
  let best = null;
  let tied = false;
  options.forEach((o) => {
    const words = nameWords(o.label);
    const naming = words.filter((w) => !TIER_WORDS.has(w) && !/^[\d.]+[a-z]?$/.test(w));
    if (!naming.length || !naming.every((w) => hasWord(text, w))) return;
    const score = words.filter((w) => hasWord(text, w)).length;
    const left = words.length - score;
    if (!best || score > best.score || (score === best.score && left < best.left)) {
      best = { value: o.value, score, left };
      tied = false;
    } else if (score === best.score && left === best.left) {
      tied = true;
    }
  });
  if (best && !tied) return best.value;
  // A grade said on its own, when only one model has it ("lite").
  for (const w of ALONE_WORDS) {
    if (!hasWord(text, w)) continue;
    const hits = options.filter((o) => nameWords(o.label).includes(w));
    if (hits.length === 1) return hits[0].value;
  }
  return '';
}

/** The option of a field whose value matches one of the candidates (any case). */
function offered(options, candidates) {
  const low = candidates.map((c) => String(c).toLowerCase());
  const hit = options.find((o) => low.includes(String(o.value).toLowerCase()));
  return hit ? hit.value : undefined;
}

/**
 * detectSettings(text, fields, current): the settings the text asks for, as
 * { name: value }, read live like detectKind. `fields` are one type's fields
 * (services/studio_options.py: options, by_model); `current` the values in
 * use now. The model comes first, because the shapes, sizes and lengths on
 * offer depend on it; a value is only returned when that model offers it.
 * Reads: model names ("nano banana pro", "veo", "omni", "lite"), shapes
 * ("16:9", "square", "vertical"), sizes ("2k", "512"), resolutions
 * ("1080p"), lengths ("8s", "8 seconds") and counts ("4 images").
 */
export function detectSettings(raw, fields, current = {}) {
  const text = plain(raw);
  const out = {};
  if (!text.trim() || !Array.isArray(fields)) return out;
  const byName = Object.fromEntries(fields.map((f) => [f.name, f]));
  const modelField = byName.model;
  let model = current.model ?? (modelField && modelField.default);
  if (modelField) {
    const picked = pickModel(text, modelField.options || []);
    if (picked) { out.model = picked; model = picked; }
  }
  const choices = (name) => {
    const f = byName[name];
    if (!f) return [];
    return ((f.by_model && f.by_model[model]) || f).options || [];
  };
  // Shape: "16:9", or a word for one.
  const ratio = /(?<![\d:])(\d{1,2})\s*:\s*(\d{1,2})(?![\d:])/.exec(text);
  const shapeWords = [
    [/\bsquare\b/, ['1:1']],
    [/\b(vertical|portrait mode|for (stories|reels|tiktok)|phone screen)\b/, ['9:16']],
    [/\b(widescreen|horizontal|landscape mode|youtube)\b/, ['16:9']],
  ];
  const shape = ratio ? [`${ratio[1]}:${ratio[2]}`] : (shapeWords.find(([re]) => re.test(text)) || [null, null])[1];
  if (shape) {
    const v = offered(choices('aspect'), shape);
    if (v !== undefined) out.aspect = v;
  }
  // Size (images): 512, 1K, 2K, 4K.
  const size = /(?<![\w.])(512|[124]\s?k)(?![\w])/.exec(text);
  if (size) {
    const v = offered(choices('size'), [size[1].replace(/\s/g, '')]);
    if (v !== undefined) out.size = v;
  }
  // Resolution (video): 720p, 1080p, 4K.
  const res = /(?<![\w.])(\d{3,4}p|4\s?k)(?![\w])/.exec(text);
  if (res) {
    const v = offered(choices('resolution'), [res[1].replace(/\s/g, '')]);
    if (v !== undefined) out.resolution = v;
  }
  // Length: "8s", "8 sec", "8-second", "8 seconds".
  const secs = /(?<![\w.])(\d{1,3})\s*(s|secs?|seconds?)(?![\w])/.exec(text);
  if (secs) {
    const v = offered(choices('duration'), [secs[1]]);
    if (v !== undefined) out.duration = v;
  }
  // How many: "4 images", "two versions".
  const count = new RegExp(`(?<![\\w.])(\\d{1,2}|${Object.keys(NUMBER_WORDS).join('|')})\\s+(${COUNT_NOUNS})\\b`).exec(text);
  if (count) {
    const n = NUMBER_WORDS[count[1]] || Number(count[1]);
    const v = offered(choices('count'), [String(n)]);
    if (v !== undefined) out.count = v;
  }
  return out;
}

export default detectKind;
