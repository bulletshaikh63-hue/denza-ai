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
