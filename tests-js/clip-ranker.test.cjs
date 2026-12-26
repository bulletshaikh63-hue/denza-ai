const test = require('node:test');
const assert = require('node:assert/strict');
const { rankTranscriptWindows } = require('../docs/clip-ranker.js');

test('ranks a valid transcript window and labels it heuristic', () => {
  const words = [
    { text: 'Why', start: 0, end: 1 },
    { text: 'does', start: 1, end: 2 },
    { text: 'AI', start: 2, end: 3 },
    { text: 'matter?', start: 3, end: 4 },
    { text: 'Because', start: 4, end: 5 },
    { text: 'clear', start: 5, end: 6 },
    { text: 'examples', start: 6, end: 7 },
    { text: 'help', start: 7, end: 8 },
    { text: 'people', start: 8, end: 9 },
    { text: 'learn', start: 9, end: 10 },
    { text: 'faster.', start: 10, end: 16 }
  ];
  const ranked = rankTranscriptWindows(words, 15, 30, ['AI']);
  assert.equal(ranked.length, 1);
  assert.equal(ranked[0].scoringMode, 'heuristic');
  assert.ok(ranked[0].reasons.includes('Hook cue'));
  assert.ok(ranked[0].reasons.includes('Topic match'));
});

test('rejects invalid duration bounds', () => {
  assert.throws(() => rankTranscriptWindows([], 0, 20, []), /duration bounds/);
});

test('ignores malformed transcript rows and returns no candidates', () => {
  assert.deepEqual(rankTranscriptWindows([{ text: '', start: 0, end: 2 }], 1, 10, []), []);
});

test('does not duplicate identical windows', () => {
  const words = [{ text: 'Useful', start: 0, end: 8 }, { text: 'lesson.', start: 8, end: 16 }];
  const ranked = rankTranscriptWindows(words, 15, 20, []);
  assert.equal(new Set(ranked.map(x => x.start + ':' + x.end)).size, ranked.length);
});


test('filters negative, reversed, and non-finite word timestamps', () => {
  const ranked = rankTranscriptWindows([
    { text: 'negative', start: -2, end: 1 },
    { text: 'reversed', start: 5, end: 4 },
    { text: 'not finite', start: NaN, end: 8 },
    { text: 'valid', start: 0, end: 16 }
  ], 10, 20, []);
  assert.equal(ranked.length, 1);
  assert.equal(ranked[0].transcript, 'valid');
});

test('returns at most ten ranked clip candidates', () => {
  const words = [];
  for (let i = 0; i < 24; i++) {
    words.push({ text: 'Sentence', start: i * 16, end: i * 16 + 7 });
    words.push({ text: 'ends.', start: i * 16 + 7, end: i * 16 + 16 });
  }
  const ranked = rankTranscriptWindows(words, 15, 45, []);
  assert.ok(ranked.length <= 10);
});


test('rejects oversized transcript inputs before ranking', () => {
  const words = Array.from({ length: 5001 }, (_, i) => ({ text: 'word', start: i, end: i + 1 }));
  assert.throws(() => rankTranscriptWindows(words, 10, 30, []), /5000-word processing limit/);
});


test('rejects transcript rows containing more than 5000 total words', () => {
  const oversizedText = Array.from({ length: 5001 }, () => 'token').join(' ');
  assert.throws(
    () => rankTranscriptWindows([{ text: oversizedText, start: 0, end: 20 }], 10, 30, []),
    /5000-word processing limit/
  );
});


test('rejects non-array transcript input with a clear type error', () => {
  assert.throws(() => rankTranscriptWindows('not words', 10, 30, []), /Transcript must be an array/);
});

test('matches target terms case-insensitively after trimming', () => {
  const ranked = rankTranscriptWindows([
    { text: 'AI', start: 0, end: 5 },
    { text: 'changes', start: 5, end: 10 },
    { text: 'everything.', start: 10, end: 16 }
  ], 15, 20, ['  ai  ']);
  assert.equal(ranked.length, 1);
  assert.ok(ranked[0].reasons.includes('Topic match'));
});


test('does not mutate the caller transcript or topic list', () => {
  const words = [
    { text: 'Why', start: 0, end: 5 },
    { text: 'now?', start: 5, end: 16 }
  ];
  const terms = ['AI'];
  const beforeWords = JSON.stringify(words);
  const beforeTerms = JSON.stringify(terms);
  rankTranscriptWindows(words, 15, 20, terms);
  assert.equal(JSON.stringify(words), beforeWords);
  assert.equal(JSON.stringify(terms), beforeTerms);
});

test('accepts clip durations exactly on configured minimum and maximum bounds', () => {
  const words = [
    { text: 'Exact', start: 0, end: 5 },
    { text: 'minimum.', start: 5, end: 15 }
  ];
  assert.equal(rankTranscriptWindows(words, 15, 15, []).length, 1);
});


test('returns clip candidates in descending score order', () => {
  const words = [
    { text: 'Plain statement.', start: 0, end: 16 },
    { text: 'Why does this matter?', start: 20, end: 36 },
    { text: 'Because examples help.', start: 40, end: 56 }
  ];
  const ranked = rankTranscriptWindows(words, 15, 20, []);
  assert.ok(ranked.length > 1);
  for (let i = 1; i < ranked.length; i++) {
    assert.ok(ranked[i - 1].score >= ranked[i].score);
  }
});
