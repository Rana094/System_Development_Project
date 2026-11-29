from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_required_memory_and_current_handoff_limit(self):
        for path in ['AGENTS.md', 'README.md', 'docs/PROJECT_CONTEXT.md', 'docs/ARCHITECTURE.md',
                     'docs/STATUS.md', 'docs/ROADMAP.md', 'docs/DECISIONS.md', 'docs/API_CONTRACT.md',
                     'docs/METRICS_CATALOG.md', 'docs/HANDOFF.md', 'docs/INTEGRATION_GUIDE.md', 'docs/DEPLOYMENT.md', 'docs/TEST_RESULTS.md', 'docs/LIMITATIONS.md', 'docs/handovers/phase-06.md']:
            self.assertTrue((ROOT / path).is_file(), path)
        self.assertLessEqual(len((ROOT / 'docs/HANDOFF.md').read_text().splitlines()), 150)

    def test_local_document_links_and_api_examples(self):
        import json
        paths = [ROOT / 'AGENTS.md', ROOT / 'README.md', *(ROOT / 'docs').rglob('*.md')]
        for path in paths:
            text = re.sub(r'```.*?```', '', path.read_text(), flags=re.S)
            for target in re.findall(r'\[[^\]]+\]\(([^)]+)\)', text):
                if '://' not in target and not target.startswith('#'):
                    self.assertTrue((path.parent / target.split('#')[0]).resolve().exists(), (path, target))
        for example in re.findall(r'```json\n(.*?)\n```', (ROOT / 'docs/API_CONTRACT.md').read_text(), re.S):
            json.loads(example)

    def test_current_handover_contains_required_fields_and_phase_scope(self):
        text = (ROOT / 'docs/handovers/phase-06.md').read_text()
        for heading in ['Phase objective', 'Completion status', 'Features implemented',
                        'Files created/modified', 'API changes', 'Database changes',
                        'Tested commands and outcomes', 'Known issues', 'Unverified assumptions',
                        'Remaining tasks', 'Exact next step', 'Whether original project files changed']:
            self.assertRegex(text, r'(?m)^## ' + re.escape(heading) + '$')
        roadmap = (ROOT / 'docs/ROADMAP.md').read_text()
        states = re.findall(r'^## Phase (\d+) .* — (\w+)$', roadmap, re.M)
        self.assertEqual(len(states), 11)
        self.assertEqual(dict(states)['6'], 'COMPLETE_VERIFIED')
        allowed = {'NOT_STARTED', 'IN_PROGRESS', 'BLOCKED', 'COMPLETE_VERIFIED'}
        self.assertTrue(all(value in allowed for _, value in states))
        self.assertIn(dict(states)['10'], ('IN_PROGRESS','COMPLETE_VERIFIED'))


if __name__ == '__main__':
    unittest.main()
