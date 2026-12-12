"""Tests for lib/plain.py: the plain-sentence warnings narrative-format gives an English narrative
(shared-guide.md, Plain sentences): long sentences, filler phrases and trailing participle clauses."""

import unittest

import helpers  # noqa: F401 (puts the package on the path)
from sllmwiki.lib import plain

LONG = ' '.join(['word'] * 31) + '.'
CASES = (  # (line, the codes it gets)
    (LONG, ['SENTENCE_LONG']),
    (' '.join(['word'] * 30) + '.', []),  # 30 words: at the limit
    (' '.join(['word'] * 20) + '. ' + ' '.join(['word'] * 20) + '.', []),  # two sentences
    (' '.join(['word'] * 20) + '; ' + ' '.join(['word'] * 20) + '.', []),  # a semicolon ends a clause too
    ('- ' + LONG, ['SENTENCE_LONG']),  # a list item is prose
    ('It is important to note that retries wait.', ['SENTENCE_REFERENCE', 'SENTENCE_FILLER']),
    ('Clients back off in order to spread the load.', ['SENTENCE_FILLER']),
    ('When it comes to retries, clients wait.', ['SENTENCE_FILLER']),
    ('Clients wait longer each time, allowing the server to recover.', ['SENTENCE_TRAILING']),
    ('The wait doubles, thereby spreading the load.', ['SENTENCE_TRAILING']),
    ('The wait doubles, resulting in fewer collisions.', ['SENTENCE_TRAILING']),
    ('The wait doubles. The longer wait lets the server recover.', []),
    ('Clients ordered the retries, allowed by the server.', []),  # no trailing participle
    ('See [a long link text that ' + ' '.join(['w'] * 30) + '](../x.md).', ['SENTENCE_LONG']),  # a link's text counts
    ('Waits grow [\\[1\\]](../sources/alpha-doc.md#details).', []),  # a citation doesn't
    ('`' + ' '.join(['code'] * 40) + '`', []),  # a code span is masked
    ('| ' + LONG + ' |', []),  # a table row
    ('> ' + LONG, []),  # a block quote: often a source's words
    ('$$', []),
    ('It balances keys, not traffic.', ['SENTENCE_REFERENCE']),  # "it" with nothing before it
    ('- They combine: a wiki adds search.', ['SENTENCE_REFERENCE']),
    ('- **Modulo hashing is out.** It balances keys.', []),  # the bold lead-in is what "it" names
    ('Itself a ring, the table balances keys.', []),
    ('The ring balances keys. This means hot keys still land on one server.', ['SENTENCE_REFERENCE']),
    ('These are the two knobs.', ['SENTENCE_REFERENCE']),
    ('This ring balances keys.', []),  # "this" with its noun
    ('The state is the only thing stored.', ['SENTENCE_VAGUE']),
    ('Arcs have very different sizes.', ['SENTENCE_VAGUE']),
    ('Retries add a lot of load.', ['SENTENCE_VAGUE']),
    ('The owner makes a decision on each source.', ['SENTENCE_VAGUE']),
    ('The owner decides on each source. Everything else waits.', []),  # "everything" isn't "thing"
    ('Retries wait due to the fact that the server is busy.', ['SENTENCE_FILLER']),
    ('Each and every client waits.', ['SENTENCE_FILLER']),
    ('We think the wait helps.', ['SENTENCE_FILLER']),
    ('This section explains the wait.', ['SENTENCE_FILLER']),
    ('The wait cuts load significantly.', ['SENTENCE_VAGUE']),
    ('The ring was recently redesigned.', ['SENTENCE_VAGUE']),
    ('Experts agree that the wait helps.', ['SENTENCE_UNSOURCED']),
    ('It is widely believed that retries help.', ['SENTENCE_REFERENCE', 'SENTENCE_UNSOURCED']),
    ('Studies show the wait helps.', ['SENTENCE_UNSOURCED']),
    ('The wait cuts load from 120 ms to 80 ms.', []),
    ('The two methods are compared fairly, with respect to x.', []),  # "fairly" and "with respect to" are exact here
    ('Each kind of narrative has a guide.', []),  # "kind of" naming a kind
    # a comparison or frequency with no number
    ('Retries often fail.', ['SENTENCE_VAGUE']),
    ('The cache is generally warm.', ['SENTENCE_VAGUE']),
    ('The fix ships soon.', ['SENTENCE_VAGUE']),
    ('The new ring is faster.', ['SENTENCE_VAGUE']),
    ('Backoff gives better results.', ['SENTENCE_VAGUE']),
    ('Retries fail 3 times in 10, more often than reads.', []),  # the number is there
    ('The new ring is faster: 80 ms instead of 120 ms.', []),
    ('Retries add load when many clients fail at once.', []),  # "many" describes the scene
    ('Each step says how often it runs.', []),  # a question, not a claim
    # a modifier the word implies, a point announced
    ('The end result is a full queue.', ['SENTENCE_FILLER']),
    ('Backoff completely eliminates the spike.', ['SENTENCE_FILLER']),
    ('I want to point out that the queue fills.', ['SENTENCE_FILLER']),
    ('We would like to stress that retries wait.', ['SENTENCE_FILLER']),
    ('Needless to say, the queue fills.', ['SENTENCE_FILLER']),
    ('The result is a full queue.', []),
)


class Plain(unittest.TestCase):
    def codes(self, text, tag='en'):
        return [code for _, code, _, _ in plain.check(text, tag)]

    def test_cases(self):
        for line, codes in CASES:
            with self.subTest(line=line[:50]):
                self.assertEqual(self.codes(f'# Q\n\n{line}\n'), codes)

    def test_where_it_looks(self):
        self.assertEqual(plain.check(f'# Q\n\nShort.\n\n{LONG}\n', 'en')[0][2], 5)  # the line number
        self.assertEqual(self.codes(f'# Q\n\n## 1. Intro\n\n{LONG}\n'), ['SENTENCE_LONG'])
        for section in ('References', 'SMEs', 'Metadata'):
            self.assertEqual(self.codes(f'# Q\n\n## {section}\n\n{LONG}\n'), [], section)
        self.assertEqual(self.codes(f'# Q\n\n## Metadata\n\n{LONG}\n\n## 2. Back\n\n{LONG}\n'), ['SENTENCE_LONG'])
        self.assertEqual(self.codes(f'# Q\n\n```text\n{LONG}\n```\n'), [])  # code
        self.assertEqual(self.codes(f'# {LONG}\n'), [])  # a heading
        self.assertEqual(self.codes(f'# Q\n\n{LONG}\n', 'en-US'), ['SENTENCE_LONG'])
        self.assertEqual(self.codes(f'# Q\n\n{LONG}\n', 'zh-Hans'), [])  # English only

    def test_abbreviations(self):
        cases = (  # (text after the title, the abbreviations reported)
            ('The RTT grows.', ['RTT']),
            ('The round-trip time (RTT) grows. The RTT shrinks.', []),  # spelled out at its first use
            ('The RTT (round-trip time) grows.', []),
            ('The **RTT** (round-trip time) grows.', []),
            ('The RTT grows. The round-trip time (RTT) shrinks.', ['RTT']),  # spelled out too late
            ('The RTTs grow.', ['RTT']),  # a plural
            ('The CPU, the GPU and the HTTP API.', []),  # general computing
            ('Part II and part IV.', []),  # roman numerals
            ('The H100 and NVLink and IPv4.', []),  # names, not abbreviations
            ('Use `RTT` here.', []),  # code
            ('| RTT | the time |', []),  # a table
            ('## Terminology\n\n- **RTT:** the round-trip time.\n\n## 2. Body\n\nThe RTT grows.', ['RTT']),  # Terminology doesn't count
        )
        for body, words in cases:
            with self.subTest(body=body[:40]):
                found = [m.split('"')[1] for _, code, _, m in plain.check(f'# Q\n\n{body}\n', 'en') if code == 'ABBREV_UNDEFINED']
                self.assertEqual(found, words)
        title = '# What is a round-trip time (RTT)?\n\nThe RTT grows.\n'
        self.assertEqual(self.codes(title), [])  # the title spelled it out
        self.assertEqual(self.codes('# What is an RTT?\n\nThe RTT grows.\n'), ['ABBREV_UNDEFINED'])

    def test_generated_lines_are_skipped(self):
        # they repeat other narratives' titles (issue #226, mengjia-sllmwiki#110): the Read first line and the
        # reading-order region, but not the writer's own next reads after it
        text = ('# How does XLA compile?\n\n*About 9 min read. Read first: [What is a TPU?](what-is-a-tpu.md) '
                '([Before you read](#81-before-you-read)).*\n\n## 1. Answer\n\nAccelerated Linear Algebra (XLA) compiles.\n\n'
                '## 8. Appendix\n\n<!-- sllmwiki:reading-order: x -->\n\n### 8.1 Before you read\n\n'
                '- [What is an HBM?](what-is-an-hbm.md) (about 6 min): the memory.\n\n<!-- /sllmwiki:reading-order -->\n\n'
                '- [Why is an SRAM fast?](x.md): next.\n')
        found = [(line, m.split('"')[1]) for _, code, line, m in plain.check(text, 'en') if code == 'ABBREV_UNDEFINED']
        self.assertEqual(found, [(text.split('\n').index('- [Why is an SRAM fast?](x.md): next.') + 1, 'SRAM')])

    def test_long_form_after_its_abbreviation(self):
        cases = (  # (text after the title, the long forms reported)
            ('The round-trip time (RTT) grows. The round-trip time shrinks.', []),  # the same line: written once more there
            ('The round-trip time (RTT) grows.\n\nThe round-trip time shrinks.', ['round-trip time']),
            ('The RTT (round-trip time) grows.\n\nThe Round-Trip Time shrinks.', ['Round-Trip Time']),
            ('The round-trip time (RTT) grows.\n\nThe RTT shrinks.', []),
            ('The round-trip time (RTT) grows.\n\nA round-trip time (RTT) again.', []),  # spelled out with it again
            ('Customer agents (CSA) answer.\n\nThe customer agents wait.', []),  # the initials don't make CSA
            ('Customer service associates (CSA) answer.\n\nThe customer service associates wait.', ['customer service associates']),
            ('The time (RTT) grows.\n\nThe time shrinks.', []),  # one word isn't a long form
            ('The round-trip time (RTT) grows.\n\n`round-trip time` in code.', []),
            ('The round-trip time (RTT) grows.\n\n| round-trip time | 3 |', []),  # a table
        )
        for body, forms in cases:
            with self.subTest(body=body[:50]):
                found = [m.split('"')[1] for _, code, _, m in plain.check(f'# Q\n\n{body}\n', 'en') if code == 'ABBREV_LONG_FORM']
                self.assertEqual(found, forms)
        found = plain.check('# Q\n\nThe round-trip time (RTT) grows.\n\nThe round-trip time shrinks.\n', 'en')
        self.assertEqual([(f[1], f[2]) for f in found], [('ABBREV_LONG_FORM', 5)])
        self.assertIn('write RTT', found[0][3])

    def test_passive_share(self):
        active, passive = 'The server sends the reply.', 'The reply is sent by the server.'
        self.assertEqual(self.codes('# Q\n\n' + '\n\n'.join([active] * 17 + [passive] * 3) + '\n'), [])  # 15%: at the limit
        found = plain.check('# Q\n\n' + '\n\n'.join([active] * 16 + [passive] * 4) + '\n', 'en')
        self.assertEqual([f[1] for f in found], ['PASSIVE_SHARE'])
        self.assertEqual(found[0][2], 35)  # the first passive sentence
        self.assertIn('4 of 20 sentences (20%)', found[0][3])
        self.assertEqual(self.codes('# Q\n\n' + '\n\n'.join([passive] * 19) + '\n'), [])  # too few to judge
        for line in ('The keys were chosen at random.', 'The tables are built once.', 'It was not written down.'):
            self.assertTrue(plain.PASSIVE.search(line), line)
        for line in ('The server is ready.', 'The reply is late.', 'They were in the queue.'):
            self.assertFalse(plain.PASSIVE.search(line), line)


class AbbreviationRows(unittest.TestCase):
    # finish-narrative lists each abbreviation the prose spells out in Terminology (issue #238)
    DOC = ('# What is the Model Context Protocol (MCP)?\n\n## 1. Abstract\n\nA client and a server talk.\n\n'
           '## 2. Terminology\n\n| Term | Definition |\n|---|---|\n| **Retry budget (RB)** | A cap. |\n\n'
           'Here a large language model (LLM) is only named.\n\n'
           '## 3. Background\n\nA Model Serving Gateway (MSG) runs it, and continuous integration (CI) tests it. '
           'CI runs often; RB (retry budget) caps retries. An API is general. A TLA stays undefined.\n\n'
           '```\nA code example (ACE) is code.\n```\n\n## 4. References\n\nA reference list (RL) is skipped.\n')

    def test_spelled_out(self):
        self.assertEqual(plain.spelled_out(self.DOC, 'en'), [('MSG', 'Model Serving Gateway'), ('CI', 'continuous integration'),
                                                             ('RB', 'retry budget')])  # in order, as written; not the title's,
        self.assertEqual(plain.spelled_out(self.DOC, 'zh-Hans'), [])                 # Terminology's, code's or References'

    def test_rows_added_once(self):
        text, n = plain.add_rows(self.DOC, 'en')
        self.assertEqual(n, 2)  # RB is listed already
        self.assertIn('| **Retry budget (RB)** | A cap. |\n| **MSG** | Model Serving Gateway. |\n| **CI** | Continuous integration. |\n', text)
        self.assertEqual(plain.add_rows(text, 'en'), (text, 0))  # a second run adds nothing
        text, n = plain.add_rows(self.DOC, 'en', defined={'msg'})  # a tag overview's Glossary gives MSG its term
        self.assertEqual(n, 1)
        self.assertNotIn('| **MSG** |', text)

    def test_a_terminology_without_a_table_and_none(self):
        doc = '# Q\n\n## 2. Terminology\n\nNone yet.\n\n## 3. Background\n\nA network interface card (NIC) sends it.\n'
        text, n = plain.add_rows(doc, 'en')
        self.assertEqual(n, 1)
        self.assertIn('## 2. Terminology\n\n| Term | Definition |\n|---|---|\n| **NIC** | Network interface card. |\n', text)
        doc = '# Q\n\n## 3. Background\n\nA network interface card (NIC) sends it.\n'
        self.assertEqual(plain.add_rows(doc, 'en'), (doc, 0))


class FinishAddsThem(helpers.WikiTestCase):
    def test_finish_narrative_writes_the_rows(self):
        rel = 'sllmwiki/narratives/what-is-alpha.md'
        self.write(rel, helpers.read(self.root, rel).replace('Requests fail, and alpha systems send them again.',
                                                             'Requests fail, and a retry policy (RP) sends them again.'))
        r = helpers.run('finish-narrative.py', ['what-is-alpha', '--root', self.root])
        self.assertIn('defined 1 abbreviation(s) in Terminology', r.out)
        self.assertIn('| **RP** | Retry policy. |', helpers.read(self.root, rel))


if __name__ == '__main__':
    unittest.main()
