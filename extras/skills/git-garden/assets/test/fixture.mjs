// A made-up history with the shapes the checks need: a clearance halfway (so two plates), beds felled
// outright, stumps inside living beds, fixes, reverts and one long path. No real people or repository.
const AUTHORS = ['Merian', 'Hooker'];
const KINDS = ['feat', 'fix', 'other', 'other', 'feat', 'docs', 'other', 'revert', 'other'];
const EXTS = ['py', 'md', 'js', 'json', 'css', 'go', 'txt', 'yml'];
const COMMITS = 320, CLEARANCE = 230;

export function fixture() {
  const commits = Array.from({ length: COMMITS }, (_, i) => {
    const kind = KINDS[i % KINDS.length];
    return { sha: (0x1000000000 + i * 7919).toString(16).slice(-10), date: 1_700_000_000 + i * 14_000,
      author: i % 4 === 3 ? 1 : 0, subject: `${kind}: change ${i}`, kind };
  });
  const files = [];
  const add = (path, born, lines, gone = null) => {
    const changes = [[born, lines, 0]];
    for (let i = born + 7 + (files.length % 23); i < (gone ?? COMMITS) && changes.length < 1 + (files.length % 9); i += 11 + (files.length % 17)) {
      changes.push([i, 1 + (files.length % 5), 1]);
    }
    if (gone !== null) changes.push([gone, 0, lines, 1]);
    files.push({ path, born: path, created: born, deleted: gone, changes });
  };
  const many = (bed, count, born, gone = () => null) => {
    for (let i = 0; i < count; i++) {
      const name = i % 11 === 5 ? `tests/test_${i}.py` : `m${i}.${EXTS[i % EXTS.length]}`;
      add(`${bed}/${name}`, born + (i % 40), 3 + ((i * 37) % 300), gone(i));
    }
  };
  add('README.md', 0, 360);
  add('LICENSE', 0, 404);
  add('NOTES.md', 2, 190);
  add('setup/install.sh', 4, 30, 90);
  many('archive', 90, 1, () => CLEARANCE);
  many('plugins', 130, 20, () => CLEARANCE);
  many('docs', 4, 30, () => CLEARANCE);
  many('hooks', 16, 60);
  many('rules', 8, 100);
  add('.claude-plugin/plugin.json', 120, 9);
  add('skills/security-audit/diff-review/gate.test.cjs', 150, 1277);
  many('skills', 140, 140, i => (i % 3 === 0 ? 240 + (i % 60) : null));
  files.sort((a, b) => (a.path < b.path ? -1 : 1));
  return { version: 1, repo: 'sample-estate', authors: AUTHORS, commits, files, truncated: { commits: false, files: 0 } };
}
