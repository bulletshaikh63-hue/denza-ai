(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.DenzaClipRanker = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  function rankTranscriptWindows(words, minSeconds, maxSeconds, targetTerms) {
    if (!Array.isArray(words)) throw new TypeError('Transcript must be an array.');
    if (words.length > 5000) throw new RangeError('Transcript exceeds the 5000-word processing limit.');
    const wordCount = words.reduce(function (total, word) {
      const text = String(word && word.text || '').trim();
      return total + (text ? text.split(/\\s+/).length : 0);
    }, 0);
    if (wordCount > 5000) throw new RangeError('Transcript exceeds the 5000-word processing limit.');
    if (!Number.isFinite(minSeconds) || !Number.isFinite(maxSeconds) || minSeconds <= 0 || maxSeconds < minSeconds) {
      throw new RangeError('Invalid clip duration bounds.');
    }
    const clean = words.map(function (w) {
      return { text: String(w && w.text || '').trim(), start: Number(w && w.start), end: Number(w && w.end) };
    }).filter(function (w) {
      return w.text && Number.isFinite(w.start) && Number.isFinite(w.end) && w.start >= 0 && w.end > w.start;
    }).sort(function (a, b) { return a.start - b.start; });
    const groups = []; let group = [];
    clean.forEach(function (w) {
      group.push(w);
      if (/[.!?]["')\]]*$/.test(w.text)) { groups.push(group); group = []; }
    });
    if (group.length) groups.push(group);
    const terms = (Array.isArray(targetTerms) ? targetTerms : []).map(function (t) { return String(t).trim().toLowerCase(); }).filter(Boolean);
    const candidates = [];
    for (let left = 0; left < groups.length; left++) {
      let selected = [];
      for (let right = left; right < groups.length; right++) {
        groups[right].forEach(function (word) { selected.push(word); });
        const start = selected[0].start, end = selected[selected.length - 1].end;
        const duration = end - start;
        if (duration > maxSeconds) break;
        if (duration < minSeconds) continue;
        const transcript = selected.map(function (w) { return w.text; }).join(' ');
        const lower = transcript.toLowerCase();
        let score = 45; const reasons = [];
        if (/\b(why|how|mistake|secret|stop|because|kaise|kyun)\b/.test(lower)) { score += 12; reasons.push('Hook cue'); }
        if (transcript.slice(0, 120).includes('?')) { score += 6; reasons.push('Question opener'); }
        if (terms.some(function (t) { return lower.includes(t); })) { score += 10; reasons.push('Topic match'); }
        if (/\b(so|therefore|isliye|matlab|because|result)\b/.test(lower)) { score += 7; reasons.push('Explanation transition'); }
        if (/[.!?]["')\]]*$/.test(transcript)) { score += 7; reasons.push('Sentence boundary'); }
        if (duration >= 20 && duration <= 55) { score += 8; reasons.push('Preferred duration'); }
        const density = transcript.split(/\s+/).length / Math.max(duration, 1);
        if (density >= 1.5 && density <= 4) { score += 5; reasons.push('Speech density'); }
        candidates.push({ start: start, end: end, duration: duration, transcript: transcript, score: Math.min(100, score), reasons: reasons, scoringMode: 'heuristic' });
      }
    }
    candidates.sort(function (a, b) { return b.score - a.score || b.duration - a.duration; });
    const seen = new Set();
    return candidates.filter(function (c) {
      const key = Math.round(c.start * 10) + ':' + Math.round(c.end * 10);
      if (seen.has(key)) return false;
      seen.add(key); return true;
    }).slice(0, 10);
  }

  return { rankTranscriptWindows: rankTranscriptWindows };
});
