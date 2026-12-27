import unittest

from hark.text import Agreement, clean, edit


def typed(passes, tail_words=3):
    """Replay passes the way the daemon does; return what each update shows and the edits."""
    agreement, shown, steps = Agreement(tail_words=tail_words), "", []
    for text in passes:
        target = agreement.update(text.split())
        steps.append(edit(shown, target))
        shown = target
    return agreement, shown, steps


class AgreementTest(unittest.TestCase):
    def test_committed_text_is_never_backspaced(self):
        # A late comma or a re-capitalised word in committed text must not
        # rewrite what is already in the app.
        passes = [
            "so i was",
            "So I was thinking",
            "So I was thinking we should",
            "So, I was thinking we should go to the",
            "So, I was thinking, we should go to the store.",
        ]
        agreement, _, steps = typed(passes, tail_words=0)
        # Committed as the committing pass spelled them; later passes' "So,"
        # and "thinking," do not rewrite them.
        self.assertEqual(agreement.committed[:4], ["So", "I", "was", "thinking"])

    def test_last_agreed_word_waits_for_its_successor(self):
        agreement, _, _ = typed(["hello world", "hello world"], tail_words=0)
        self.assertEqual(agreement.committed, ["hello"])

    def test_tail_changes_cost_only_the_tail(self):
        _, shown, steps = typed(["we could", "we should go", "we should go to the store"], tail_words=3)
        self.assertEqual(shown, "we should go to the")
        self.assertLessEqual(max(backspaces for backspaces, _ in steps), len("could"))

    def test_disagreement_commits_nothing(self):
        agreement, _, _ = typed(["the cat sat", "a dog ran"])
        self.assertEqual(agreement.committed, [])


class EditTest(unittest.TestCase):
    def test_edit_keeps_common_prefix(self):
        self.assertEqual(edit("go to the stor", "go to the store later"), (0, "e later"))
        self.assertEqual(edit("we could", "we should"), (5, "should"))
        self.assertEqual(edit("", "hi"), (0, "hi"))
        self.assertEqual(edit("hi", ""), (2, ""))

    def test_edit_counts_characters_not_bytes(self):
        self.assertEqual(edit("ok \u2014 fine", "ok \u2014 good"), (4, "good"))


class CleanTest(unittest.TestCase):
    def test_drops_non_speech_markers(self):
        self.assertEqual(clean(" [BLANK_AUDIO] "), "")
        self.assertEqual(clean("Hello [Music] there *laughs*  ok"), "Hello there ok")

    def test_keeps_parentheses(self):
        self.assertEqual(clean(" about $12.50 (approx)."), "about $12.50 (approx).")


if __name__ == "__main__":
    unittest.main()
